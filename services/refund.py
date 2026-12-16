"""Refund a paid /v1/investigate job whose status terminated FAILED.

Sends the investigation fare ($1.77 USDC) from the treasury wallet back to
the buyer's wallet on Base, idempotent against DDB's refund_tx column.
Only Base USDC (eip155:8453) is auto-refunded in v1 — Solana / Polygon
JPYC payers get a `refund_pending=manual` flag and a human follow-up.
"""
from __future__ import annotations

import base64
import json
import logging
import os
import time
from typing import Any

import boto3

from services import screen as screen_svc
from services import secrets

log = logging.getLogger("anchor.refund")

BASE_RPC_URL = os.environ.get("BASE_RPC_URL", "https://mainnet.base.org")
USDC_BASE = "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913"
USDC_DECIMALS = 6
# $1.77 USDC in 6-decimal atomic units. Mirrors the /v1/investigate price.
# Fallback only: jobs that carry price_atomic (e.g. $0.35 ledger reports)
# refund their own amount instead.
REFUND_AMOUNT_ATOMIC = 1_770_000

# Payers refused at the payment gate and never refunded. 0x19a0… drained the
# treasury twice through the refund path (2026-12-11..15); the other two swapped
# funds with it and bought the same reports. Lowercase.
BLOCKED_PAYERS = frozenset({
    "0x19a0cac832c96caf290a254113961ae40a62d63d",
    "0xf8183f6ab0bd4b720b7c0b5545ea1c58373812cc",
    "0xa41ff0f2af857f7bac6a7b9a9ec2336346d9c879",
})

_ERC20_TRANSFER_ABI = [
    {
        "constant": False,
        "inputs": [
            {"name": "_to", "type": "address"},
            {"name": "_value", "type": "uint256"},
        ],
        "name": "transfer",
        "outputs": [{"name": "", "type": "bool"}],
        "type": "function",
    }
]


_DDB = None


def _ddb_table():
    global _DDB
    if _DDB is None:
        _DDB = boto3.resource("dynamodb").Table(
            os.environ.get("INVESTIGATOR_JOBS_TABLE", "risk-investigator-jobs")
        )
    return _DDB


def _svm_payer_from_tx(tx_b64: str) -> str | None:
    """Buyer pubkey out of an x402 `exact` SVM payment.

    The SVM payload carries a serialized, partially-signed VersionedTransaction
    instead of the EVM shape's flat authorization object, so there is no `from`
    field to read — the buyer exists only inside the transaction, and reading it
    is the difference between knowing who to refund and not.

    The x402 SVM client convention is signer 0 = facilitator fee payer, signer 1
    = buyer (see x402/mechanisms/svm/exact/client.py, which builds
    `signatures = [Signature.default(), client_signature]`). But not every client
    pins that order, and trusting index 1 blindly logged our OWN Solana recipient
    as the "payer" on some settlements. So rather than return signer 1 outright,
    pick the required signer that is neither the fee payer (signer 0) nor our own
    recipient wallet; return None if it's ambiguous, so an undeterminable buyer
    reads as "unknown" instead of a confidently wrong address (which a refund
    could otherwise be sent to).
    """
    from solders.transaction import VersionedTransaction

    tx = VersionedTransaction.from_bytes(base64.b64decode(tx_b64))
    message = tx.message
    n = message.header.num_required_signatures
    if n < 2:
        return None
    signers = [str(k) for k in list(message.account_keys)[:n]]
    if len(signers) < 2:
        return None
    excluded = {signers[0], os.getenv("SOLANA_TREASURY_ADDRESS", "")}
    for key in signers[1:]:
        if key not in excluded:
            return key
    return None


def parse_buyer_from_x_payment(x_payment_header: str | None) -> tuple[str | None, str | None]:
    """Decode a base64 x402 payment header to extract (buyer_wallet, network).

    Accepts both the V2 `PAYMENT-SIGNATURE` and the legacy V1 `X-PAYMENT` payload
    shapes — V2 carries the network under `accepted.network`, V1 at the top level.
    On EVM the payer `from` sits under `payload.authorization`; on Solana there is
    no such field and the payer is recovered from the serialized transaction.

    Returns (None, None) on an absent or unparseable header — the caller should
    treat that as "buyer wallet unknown, no auto-refund possible." Internal-auth
    bypass calls and missing headers fall through this path silently. The network
    is returned even when the payer cannot be determined, because the refund path
    keys its manual-followup decision on it.
    """
    if not x_payment_header:
        return None, None
    try:
        payload = json.loads(base64.b64decode(x_payment_header))
    except Exception:
        return None, None

    from services.payment_claim import settled_network

    # Only the payload shape that belongs to the network the SDK settles on:
    # a fake EVM `authorization` next to a real Solana payment once steered
    # Base refunds to an address the payer chose (2026-12-15).
    network = settled_network(payload) or None
    inner = payload.get("payload") or {}
    buyer = None
    if network and network.startswith("eip155:"):
        buyer = (inner.get("authorization") or {}).get("from")
    elif network and network.startswith("solana:") and isinstance(inner.get("transaction"), str):
        # Isolated: a decode failure must not cost us the network too, since that
        # alone is enough to queue a manual refund.
        try:
            buyer = _svm_payer_from_tx(inner["transaction"])
        except Exception:
            buyer = None

    return buyer, network


def _send_usdc(to_address: str, amount_atomic: int) -> str:
    """ERC-20 transfer from treasury → buyer on Base. Returns 0x-prefixed tx hash."""
    from web3 import Web3

    key = secrets.get("treasury_evm_key", env_fallback="TREASURY_PRIVATE_KEY")
    if not key:
        raise RuntimeError("TREASURY_PRIVATE_KEY not set")

    w3 = Web3(Web3.HTTPProvider(BASE_RPC_URL))
    acct = w3.eth.account.from_key(key)
    usdc = w3.eth.contract(
        address=Web3.to_checksum_address(USDC_BASE),
        abi=_ERC20_TRANSFER_ABI,
    )
    to_addr = Web3.to_checksum_address(to_address)
    nonce = w3.eth.get_transaction_count(acct.address)
    gas_price = w3.eth.gas_price
    tx = usdc.functions.transfer(to_addr, amount_atomic).build_transaction({
        "from": acct.address,
        "nonce": nonce,
        "chainId": 8453,
        "maxFeePerGas": gas_price,
        "maxPriorityFeePerGas": w3.to_wei(0.001, "gwei"),
    })
    tx["gas"] = w3.eth.estimate_gas(tx)
    signed = w3.eth.account.sign_transaction(tx, key)
    tx_hash = w3.eth.send_raw_transaction(signed.raw_transaction)
    return "0x" + tx_hash.hex()


_AUTHORIZATION_USED = "0x98de503528ee59b575ef0c0a2576a82497bfc029a5685b209e9ec333479b10a5"
_TRANSFER = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
SETTLE_WINDOW_S = (120, 900)  # settlement lands within the request; generous margin


def _payment_landed(payment_key: str, created_at: int, min_atomic: int, treasury: str) -> bool:
    """True if the Base payment behind payment_key (pay:eip155:8453:<from>:<nonce>)
    actually moved at least min_atomic USDC from the payer to the treasury.

    authorizationState() alone is not enough: cancelAuthorization() marks a nonce
    used without moving any money. So find the AuthorizationUsed event (emitted
    only by a transfer) near the job's creation and require the Transfer it
    emits right after it.
    """
    from web3 import Web3

    parts = payment_key.split(":")
    if len(parts) != 5 or parts[:3] != ["pay", "eip155", "8453"] or not created_at:
        return False
    authorizer, nonce = parts[3].lower(), parts[4].lower()
    pad = lambda a: "0x" + a.removeprefix("0x").rjust(64, "0")  # noqa: E731
    w3 = Web3(Web3.HTTPProvider(BASE_RPC_URL, request_kwargs={"timeout": 25}))
    head = w3.eth.get_block("latest")
    # Base makes 5 blocks/s (200ms) since 2026-11-05; older jobs are past any
    # refund window anyway. Anchor on the latest block's own timestamp.
    def block_at(ts: int) -> int:
        return max(0, min(head["number"], head["number"] - (head["timestamp"] - ts) * 5))
    used_logs = w3.eth.get_logs({
        "address": Web3.to_checksum_address(USDC_BASE),
        "fromBlock": block_at(created_at - SETTLE_WINDOW_S[0]),
        "toBlock": block_at(created_at + SETTLE_WINDOW_S[1]),
        "topics": [_AUTHORIZATION_USED, pad(authorizer), pad(nonce)],
    })
    for used in used_logs:
        receipt = w3.eth.get_transaction_receipt(used["transactionHash"])
        if receipt["status"] != 1:
            continue
        # transferWithAuthorization emits AuthorizationUsed, then its own
        # Transfer: require that very next log, so a batched tx that spends the
        # authorization elsewhere and separately pays us does not count.
        for lg in (x for x in receipt["logs"] if x["logIndex"] == used["logIndex"] + 1):
            t = [x.hex() if isinstance(x, bytes) else str(x) for x in lg["topics"]]
            t = ["0x" + x.removeprefix("0x") for x in t]
            if (lg["address"].lower() == USDC_BASE.lower() and len(t) == 3
                    and t[0].lower() == _TRANSFER
                    and t[1].lower() == pad(authorizer)
                    and t[2].lower() == pad(treasury.lower())
                    and int.from_bytes(bytes(lg["data"]), "big") >= min_atomic):
                return True
    return False


def _treasury_address() -> str:
    from eth_account import Account
    key = secrets.get("treasury_evm_key", env_fallback="TREASURY_PRIVATE_KEY")
    if not key:
        raise RuntimeError("TREASURY_PRIVATE_KEY not set")
    return Account.from_key(key).address


def refund_failed_job(job_id: str) -> dict[str, Any]:
    """Refund a single FAILED job. Idempotent — checks DDB for an existing
    refund_tx before sending. Returns the refund result for caller logging."""
    table = _ddb_table()
    item = table.get_item(Key={"job_id": job_id}).get("Item")
    if not item:
        return {"skipped": "job not found", "job_id": job_id}
    if item.get("status") != "FAILED":
        return {"skipped": f"status={item.get('status')}", "job_id": job_id}
    if item.get("refund_tx"):
        return {"skipped": "already refunded", "refund_tx": item["refund_tx"]}

    # Refund only what was paid. A job exists once the route runs, which is
    # before settlement, so a failed settlement still leaves a FAILED job with a
    # buyer_wallet. Without this check, bursts of fresh authorizations from an
    # underfunded wallet (one settles, the rest revert) were each refunded
    # $0.35: ~47 unpaid refunds drained the treasury 2026-12-11..13.
    from services import payment_claim
    payment_key = item.get("payment_key")
    if not payment_key:
        # Jobs from before settlement tracking: no way to tell paid from unpaid
        # here, so a human reconciles them against on-chain receipts.
        table.update_item(
            Key={"job_id": job_id},
            UpdateExpression="SET refund_pending = :p",
            ExpressionAttributeValues={":p": "unverified_payment"},
        )
        return {"skipped": "no payment_key; payment unverifiable", "job_id": job_id,
                "refund_pending": "unverified_payment"}
    if not payment_claim.was_settled(payment_key):
        # Unpaid, or the settled mark has not landed yet (a fast failure polled
        # right after dispatch). Not flagged, so a later poll or the cron retries.
        return {"skipped": "payment not settled", "job_id": job_id}

    buyer_wallet = item.get("buyer_wallet")
    buyer_network = item.get("buyer_network")
    # Network is checked before the wallet, deliberately. A non-Base payment must
    # reach the manual-followup flag even when the payer could not be parsed —
    # checking the wallet first meant every Solana-paid job fell out silently at
    # the guard below, because the payer is not in the EVM-shaped field and we
    # never consulted the network we had already recorded. The refund was then
    # neither sent nor queued for a human. Base behaviour is unchanged.
    if buyer_network and buyer_network != "eip155:8453":
        # Flag for manual followup; v1 only auto-refunds Base USDC (_send_usdc is
        # web3-only, so there is no Solana send path to fall back on).
        table.update_item(
            Key={"job_id": job_id},
            UpdateExpression="SET refund_pending = :p",
            ExpressionAttributeValues={":p": "manual"},
        )
        return {"skipped": f"non-Base network {buyer_network}", "refund_pending": "manual",
                "buyer_wallet": buyer_wallet, "job_id": job_id}
    if not buyer_wallet:
        return {"skipped": "no buyer_wallet captured", "job_id": job_id}
    if buyer_wallet.lower() in BLOCKED_PAYERS:
        return {"skipped": "payer blocked", "job_id": job_id}

    # The settled mark is not proof of payment: on 2026-12-15, 50 refunds went
    # out for marked jobs whose authorization never landed on-chain. The USDC
    # contract is the source of truth, so ask it before paying anything back.
    try:
        used = _payment_landed(payment_key, int(item.get("created_at") or 0),
                               int(item.get("price_atomic") or REFUND_AMOUNT_ATOMIC),
                               _treasury_address())
    except Exception:
        log.exception("refund on-chain payment check failed job=%s", job_id)
        return {"skipped": "on-chain payment check unavailable", "job_id": job_id}
    if not used:
        table.update_item(
            Key={"job_id": job_id},
            UpdateExpression="SET refund_pending = :p",
            ExpressionAttributeValues={":p": "not_settled_onchain"},
        )
        return {"skipped": "payment never settled on-chain", "job_id": job_id,
                "refund_pending": "not_settled_onchain"}

    # Screen the payout recipient before sending — we dogfood our own /v1/screen
    # at the one place anchor sends USDC to an outside wallet. A refund does not
    # exempt us from OFAC: paying a wallet that's been sanctioned since it bought
    # is still a violation. Hard-block ONLY (sanctions match / `block` verdict) —
    # a mere `review` must not strand a legitimate refund — and fail OPEN on a
    # screen error, because the recipient is a proven prior payer and a screen
    # hiccup shouldn't hold their money.
    try:
        verdict = screen_svc.screen(buyer_wallet)
        if verdict.get("sanctions_match") or verdict.get("recommendation") == "block":
            log.warning("refund HELD by sanctions screen job=%s to=%s lists=%s",
                        job_id, buyer_wallet, verdict.get("sanctioned_lists"))
            table.update_item(
                Key={"job_id": job_id},
                UpdateExpression="SET refund_pending = :p",
                ExpressionAttributeValues={":p": "sanctions_hold"},
            )
            return {"skipped": "recipient failed sanctions screen",
                    "refund_pending": "sanctions_hold", "buyer_wallet": buyer_wallet,
                    "job_id": job_id, "sanctioned_lists": verdict.get("sanctioned_lists")}
    except Exception:
        log.exception("refund screen failed (fail-open, proceeding) job=%s", job_id)

    amount_atomic = int(item.get("price_atomic") or REFUND_AMOUNT_ATOMIC)
    # Claim the send first: concurrent polls (or a poll racing the cron) each
    # passed the refund_tx check above and could each send. A crash after the
    # claim leaves refund_sending set with no refund_tx: reconcile by hand
    # rather than risk a second payout.
    from botocore.exceptions import ClientError
    try:
        table.update_item(
            Key={"job_id": job_id},
            UpdateExpression="SET refund_sending = :ts",
            ConditionExpression="attribute_not_exists(refund_sending) AND attribute_not_exists(refund_tx)",
            ExpressionAttributeValues={":ts": int(time.time())},
        )
    except ClientError as e:
        if e.response.get("Error", {}).get("Code") == "ConditionalCheckFailedException":
            return {"skipped": "refund already in progress", "job_id": job_id}
        raise
    tx_hash = _send_usdc(buyer_wallet, amount_atomic)
    log.info("refunded job=%s amount=%d to=%s tx=%s", job_id, amount_atomic, buyer_wallet, tx_hash)

    table.update_item(
        Key={"job_id": job_id},
        UpdateExpression="SET refund_tx = :t, refund_amount_atomic = :a, refunded_at = :ts",
        ExpressionAttributeValues={
            ":t": tx_hash,
            ":a": amount_atomic,
            ":ts": int(time.time()),
        },
    )
    return {"refund_tx": tx_hash, "refund_amount_atomic": amount_atomic}
