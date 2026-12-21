"""One route run per payment authorization.

The x402 middleware verifies a payment, runs the route, then settles. Verify
does not consume the authorization, so the same signed payment sent N times at
once passes verify N times and runs the route N times; only one settles. On
/v1/investigate that is N agent runs for one $1.77 payment (reproduced
2026-10-12 with three concurrent copies of one /v1/roll payment: three runs,
one settlement).

claim() records the authorization before the route runs, with a conditional
write in the A2A table, so a second copy is refused without running anything.
"""
from __future__ import annotations

import base64
import hashlib
import json
import logging
import time

from services import a2a

# Minimum claim lifetime: covers the longest payment window anchor quotes
# (maxTimeoutSeconds 300) with margin. EVM claims last longer when the signed
# authorization does; see claim_expiry.
CLAIM_TTL_S = 900
CLOCK_SKEW_S = 60
# Longest authorization we will guard. The signer can pick any validBefore, up
# to 2**256; a claim that lapsed before the authorization did would reopen its
# replay window, so longer authorizations are refused (beyond_retention) rather
# than given a shorter claim. A year is far past any real payment, and keeps the
# expiry inside DynamoDB's 38-digit numbers.
MAX_CLAIM_S = 366 * 24 * 3600

log = logging.getLogger("payment_claim")


def settled_network(payload: dict) -> str:
    """The network the SDK actually matches and settles on.

    V2 payloads are matched to requirements on `accepted.network`; a top-level
    `network` there is ignored by the SDK, so it is attacker-controlled noise.
    On 2026-12-15 a payer sent real Solana payments in `accepted` alongside a
    fake EVM `authorization` and a top-level "eip155:8453": reading those
    booked Solana payments as Base payments from an address of its choosing
    (refunded on Base) and gave each copy of one Solana payment a fresh replay
    key. V1 payloads (no `accepted`) carry the network at the top level.
    """
    accepted = payload.get("accepted")
    if isinstance(accepted, dict):
        return str(accepted.get("network") or "")
    return str(payload.get("network") or "")


def identity_conflict(header: str) -> str | None:
    """Why a V2 payment names two different payments, or None.

    The SDK settles `accepted` and ignores everything else, so a payload whose
    other fields disagree with it (a top-level network, an EVM authorization on
    a Solana payment, a Solana transaction on an EVM one) is only useful to a
    reader that looks at the wrong field: the 2026-12-15 decoy shape. Refused
    outright rather than parsed around. V1 and undecodable payloads return None
    (V1 has no `accepted`; the SDK rejects garbage itself).
    """
    try:
        payload = json.loads(base64.b64decode(header))
    except Exception:
        return None
    if not isinstance(payload, dict) or not isinstance(payload.get("accepted"), dict):
        return None
    network = str(payload["accepted"].get("network") or "")
    top = payload.get("network")
    if top is not None and top != network:
        return f"network {str(top)[:40]!r} contradicts accepted.network {network!r}"
    inner = payload.get("payload")
    if not isinstance(inner, dict):
        return None
    evm = network.startswith("eip155:")
    if "authorization" in inner and not evm:
        return f"EVM authorization on accepted.network {network!r}"
    if "transaction" in inner and evm:
        return f"Solana transaction on accepted.network {network!r}"
    return None


def claim_key(header: str) -> str:
    """Stable id for the authorization a payment header carries.

    EVM (Base, Arc, Polygon): the EIP-3009 nonce, which the signer chose and
    the token contract consumes exactly once. Solana: the message the payer
    signed. Not the whole transaction: the fee payer's signature slot is
    outside the payer's signature, so a copy with different bytes there is
    the same payment. Only the shape that belongs to the settled network is
    read (see settled_network). Anything else: the header bytes.
    """
    try:
        payload = json.loads(base64.b64decode(header))
        network = settled_network(payload)
        inner = payload.get("payload") or {}
        if network.startswith("eip155:"):
            auth = inner.get("authorization") or {}
            if auth.get("nonce") and auth.get("from"):
                return f"pay:{network}:{str(auth['from']).lower()}:{str(auth['nonce']).lower()}"
        elif network.startswith("solana:") and isinstance(inner.get("transaction"), str):
            return f"pay:{network}:{_svm_message_digest(inner['transaction'])}"
    except Exception:
        pass
    return "pay:raw:" + hashlib.sha256(header.encode()).hexdigest()


def _svm_message_digest(tx_b64: str) -> str:
    try:
        from solders.message import to_bytes_versioned
        from solders.transaction import VersionedTransaction

        message = VersionedTransaction.from_bytes(base64.b64decode(tx_b64)).message
        return "msg:" + hashlib.sha256(to_bytes_versioned(message)).hexdigest()
    except Exception:
        # Unparseable: fall back to the raw bytes, which still catches exact copies.
        return hashlib.sha256(tx_b64.encode()).hexdigest()


def _valid_before(header: str) -> int | None:
    try:
        payload = json.loads(base64.b64decode(header))
        return int(((payload.get("payload") or {}).get("authorization") or {})["validBefore"])
    except Exception:
        return None


def beyond_retention(header: str, now: int) -> bool:
    """True if the authorization stays valid longer than a claim can be kept.

    Refuse these before claiming: shortening the claim would let a copy run the
    route again once it lapsed, while the authorization could still settle.
    (Raised in review of affaan-m/ECC#3658.)
    """
    valid_before = _valid_before(header)
    return valid_before is not None and valid_before + CLOCK_SKEW_S > now + MAX_CLAIM_S


def claim_expiry(header: str, now: int) -> int:
    """When a claim may be dropped: not before the authorization itself expires.

    The signer picks EIP-3009 validBefore, and verification does not cap it at
    maxTimeoutSeconds. With a fixed TTL, a copy of a still-valid authorization
    whose settlement failed without consuming it could run the route again once
    the claim lapsed. (Found in review of x402-foundation/x402#3865.)
    """
    floor = now + CLAIM_TTL_S
    valid_before = _valid_before(header)
    if valid_before is None:
        return floor
    # Callers refuse beyond_retention() first, so this is never past MAX_CLAIM_S.
    return max(floor, valid_before + CLOCK_SKEW_S)


SETTLED_TTL_S = 400 * 24 * 3600  # matches the jobs table's JOB_RETENTION_S


def mark_settled(header: str) -> None:
    """Record that this authorization settled. Job routes create their job before
    settlement, and a payment that then fails to settle (an underfunded burst of
    fresh authorizations) still leaves a job behind; the refund path refunds only
    jobs whose payment carries this mark (2026-12-13: ~47 unpaid jobs refunded)."""
    a2a._put("settled:" + claim_key(header), int(time.time()) + SETTLED_TTL_S, {"settled": True})


def was_settled(key: str) -> bool:
    return a2a._get("settled:" + key) is not None


def claim(header: str) -> bool:
    """True if this authorization has not been presented before.

    Fails open: if the store is unreachable the facilitator still prevents a
    second settlement, so a store outage must not block paying buyers.
    """
    try:
        now = int(time.time())
        return a2a._put_once(claim_key(header), claim_expiry(header, now))
    except Exception:
        log.exception("payment claim store unavailable; allowing")
        return True


# Per-payer in-flight cap. The route runs before settlement, so every verified
# authorization buys one route run even if it can never settle: on 2026-12-14 a
# wallet sent 584 attempts at the LLM routes, ran ~98 model calls for 5
# payments, and its burst rate-limited Bedrock for everyone. A wallet may hold
# at most MAX_IN_FLIGHT unsettled requests at once; honest agents rarely need
# more. A slot left by a crashed request frees itself after SLOT_TTL_S.
MAX_IN_FLIGHT = 3
SLOT_TTL_S = 330  # API function timeout (300s) plus margin


def acquire_slot(payer: str) -> str | None:
    """Take one of the payer's in-flight slots; returns its key, or None if all
    are taken. Fails open (returns "") if the store is unreachable."""
    try:
        exp = int(time.time()) + SLOT_TTL_S
        for i in range(MAX_IN_FLIGHT):
            key = f"inflight:{payer.lower()}:{i}"
            if a2a._put_once(key, exp):
                return key
        return None
    except Exception:
        log.exception("in-flight store unavailable; allowing")
        return ""


def release_slot(key: str) -> None:
    """Free a slot: rewrite it as already expired, which _put_once treats as free."""
    if not key:
        return
    try:
        a2a._put(key, int(time.time()) - 1, {"released": True})
    except Exception:
        log.exception("in-flight slot release failed key=%s (frees at TTL)", key)
