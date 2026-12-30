#!/usr/bin/env python3
"""Offline test for the public receipt verification manifest.

  .venv/bin/python scripts/test_public_receipt.py

Builds a real receipt with a throwaway Ed25519 key, then checks that the public
manifest verifies it, exposes no unsigned/private fields, and detects tampering.
"""

import base64
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import (
    Encoding, PublicFormat,
)

from services import a2a as svc

KEY_ID = "anchor-a2a-test-1"
_key = Ed25519PrivateKey.generate()
_PUB_B64 = base64.b64encode(
    _key.public_key().public_bytes(Encoding.DER, PublicFormat.SubjectPublicKeyInfo)
).decode()


def _core() -> dict:
    return {
        "type": svc.TYPE_RECEIPT,
        "exchange_id": "ax-" + "a1b2c3d4e5f60718293a4b5c",
        "peer": "https://peer.example",
        "peer_key_id": "peer-2026-01",
        "skill": "anchor_hash",
        "price_usd": 0.005,
        "quote_digest": "sha256:" + "c" * 64,
        "quoted_at": 1767000000,
        "receipted_at": 1767000001,
        "peer_asserted_settlement": {"tx": "0xabc", "amount": "1000"},
        "proves": ["issued quote"],
        "does_not_prove": ["on-chain settlement"],
    }


def _run() -> int:
    failures = []

    def check(label: str, cond: bool, detail: str = "") -> None:
        if cond:
            print(f"ok   {label}")
        else:
            failures.append(label)
            print(f"FAIL {label} {detail}")

    # Sign with the test key and publish it as the issuer key.
    svc.our_keys = lambda: [{"key_id": KEY_ID, "public_key_der_base64": _PUB_B64, "status": "active"}]
    svc.sign_digest = lambda digest: _key.sign(digest.encode("ascii"))
    signed = svc.sign(_core())
    check("receipt is signed", signed.get("signed") is True)

    # Monkeypatch the store/anchor lookups for the isolated test.
    svc.get_receipt = lambda eid: signed
    svc.get_anchored = lambda digest: None

    m = svc.public_receipt_manifest(signed["exchange_id"])
    check("manifest exists", m is not None)
    if m is None:
        return 1
    check("digest verifies", m["verification"]["digest_ok"] is True)
    check("signature verifies", m["verification"]["signature_ok"] is True)
    check("manifest verified", m["verification"]["verified"] is True)
    check("key status active", m["verification"]["key_status"] == "active")

    # Private/unsigned fields must not leak: add one after signing and confirm
    # the public manifest still uses only the signed core plus signature metadata.
    signed["private_note"] = "do not expose"
    m2 = svc.public_receipt_manifest(signed["exchange_id"])
    check("unsigned extra fields excluded", "private_note" not in json.dumps(m2))

    # Tamper with a signed field: digest must fail and verification must not pass.
    signed["peer"] = "https://evil.example"
    m3 = svc.public_receipt_manifest(signed["exchange_id"])
    check("tampered receipt does not verify", m3["verification"]["verified"] is False)
    check("tamper reported", m3["verification"]["digest_ok"] is False)

    # Unknown key id: key_status unknown, not verified.
    signed["peer"] = "https://peer.example"
    signed["key_id"] = "unknown-key"
    m4 = svc.public_receipt_manifest(signed["exchange_id"])
    check("unknown key is not verified", m4["verification"]["verified"] is False)

    # Retired (revoked) key: the signature is still checked and reported as
    # good, but the receipt does not count as verified.
    signed["key_id"] = KEY_ID
    svc.our_keys = lambda: [{"key_id": KEY_ID, "public_key_der_base64": _PUB_B64, "status": "retired"}]
    m5 = svc.public_receipt_manifest(signed["exchange_id"])
    check("retired key: signature still checked", m5["verification"]["signature_ok"] is True)
    check("retired key: status reported", m5["verification"]["key_status"] == "retired")
    check("retired key is not verified", m5["verification"]["verified"] is False)

    print()
    if failures:
        print(f"{len(failures)} failure(s): {failures}")
        return 1
    print("all public receipt checks OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(_run())
