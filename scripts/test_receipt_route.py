#!/usr/bin/env python3
"""Smoke test for /r/{id} and /api/r/{id} using a stubbed manifest."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi.testclient import TestClient

import app as m
from services import a2a as svc

EID = "ax-" + "a" * 24
MANIFEST = {
    "type": "anchor-x402.receipt-verification.v1",
    "receipt": {"exchange_id": EID, "key_id": "k1", "signed": True, "digest": "sha256:" + "0" * 64},
    "verification": {"digest_ok": True, "signature_ok": True, "key_status": "active", "anchor_present": False, "verified": True},
    "issuer": {"name": "anchor-x402", "url": "https://anchor-x402.com", "api": "https://api.anchor-x402.com"},
    "anchor": None,
}


def main() -> int:
    svc.public_receipt_manifest = lambda eid: MANIFEST if eid == MANIFEST["receipt"]["exchange_id"] else None
    c = TestClient(m.app)
    r = c.get(f"/r/{EID}")
    assert r.status_code == 200, r.status_code
    assert "Receipt verification" in r.text
    assert "verified" in r.text
    assert "private_note" not in r.text
    r2 = c.get(f"/api/r/{EID}")
    assert r2.status_code == 200 and r2.json()["verification"]["verified"] is True
    r3 = c.get("/r/ax-" + "b" * 24)
    assert r3.status_code == 404
    print("ok   /r page 200 with verified state")
    print("ok   /api/r JSON 200")
    print("ok   unknown receipt 404")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
