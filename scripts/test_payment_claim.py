#!/usr/bin/env python3
"""Offline tests for the one-run-per-authorization guard and PAID_CALL timing.

    .venv/bin/python scripts/test_payment_claim.py
"""
from __future__ import annotations

import base64
import contextlib
import io
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("A2A_ALLOW_MEMORY_STORE", "1")

from fastapi.testclient import TestClient  # noqa: E402

import app  # noqa: E402
from services import a2a, payment_claim  # noqa: E402

_fails = 0


def ok(name: str, cond: bool, detail: str = "") -> None:
    global _fails
    print(f"  {'PASS' if cond else 'FAIL'}  {name}" + (f"  — {detail}" if detail and not cond else ""))
    if not cond:
        _fails += 1


def header(nonce: str, network: str = "eip155:8453", frm: str = "0xAbC") -> str:
    return base64.b64encode(json.dumps({
        "x402Version": 2, "accepted": {"network": network},
        "payload": {"authorization": {"from": frm, "nonce": nonce}, "signature": "0x00"},
    }).encode()).decode()


# claim_key
k1 = payment_claim.claim_key(header("0xAA"))
ok("EVM key is network + payer + nonce", k1 == "pay:eip155:8453:0xabc:0xaa", k1)
ok("same authorization re-encoded → same key",
   payment_claim.claim_key(base64.b64encode(json.dumps(json.loads(base64.b64decode(header("0xAA"))), indent=2).encode()).decode()) == k1)
sol = base64.b64encode(json.dumps({"accepted": {"network": "solana:x"}, "payload": {"transaction": "AQID"}}).encode()).decode()
ok("unparseable Solana tx falls back to its bytes", payment_claim.claim_key(sol).startswith("pay:solana:x:"))
# Solana: a copy that differs only in the fee payer's signature slot is the same payment
from solders.hash import Hash  # noqa: E402
from solders.instruction import AccountMeta, Instruction  # noqa: E402
from solders.keypair import Keypair  # noqa: E402
from solders.message import MessageV0, to_bytes_versioned  # noqa: E402
from solders.pubkey import Pubkey  # noqa: E402
from solders.signature import Signature  # noqa: E402
from solders.transaction import VersionedTransaction  # noqa: E402

_fee, _payer = Keypair(), Keypair()
_ix = Instruction(Pubkey.from_string("MemoSq4gqABAXKb96qnH8TysNcWxMyWCqXgDLGmfcHr"), b"x",
                  [AccountMeta(_payer.pubkey(), True, False)])
_msg = MessageV0.try_compile(_fee.pubkey(), [_ix], [], Hash.default())
_sig = _payer.sign_message(to_bytes_versioned(_msg))


def _svm_header(fee_slot: Signature) -> str:
    tx = base64.b64encode(bytes(VersionedTransaction.populate(_msg, [fee_slot, _sig]))).decode()
    return base64.b64encode(json.dumps({"accepted": {"network": "solana:x"},
                                        "payload": {"transaction": tx}}).encode()).decode()


ok("Solana copy with a different fee-payer slot → same key",
   payment_claim.claim_key(_svm_header(Signature.default())) == payment_claim.claim_key(_svm_header(Signature.new_unique())))
ok("garbage header still gets a key", payment_claim.claim_key("not base64!").startswith("pay:raw:"))

# 2026-12-15 attack shape: a real Solana payment in `accepted` plus a fake EVM
# authorization and a top-level Base network. Only the Solana part is settled,
# so only the Solana part may name the payment or the payer.
def _disguised(fake_nonce: str, top: str = "eip155:8453") -> str:
    real = json.loads(base64.b64decode(_svm_header(Signature.default())))
    real["network"] = top
    real["payload"]["authorization"] = {"from": "0x19a0cAc832c96CaF290A254113961aE40a62D63D", "nonce": fake_nonce}
    return base64.b64encode(json.dumps(real).encode()).decode()


solana_key = payment_claim.claim_key(_svm_header(Signature.default()))
ok("fake EVM authorization beside a Solana payment → the Solana key",
   payment_claim.claim_key(_disguised("0xaa")) == solana_key, payment_claim.claim_key(_disguised("0xaa")))
ok("...so copies with different fake nonces are the same payment",
   payment_claim.claim_key(_disguised("0xaa")) == payment_claim.claim_key(_disguised("0xbb")))
from services import refund as _refund
_payer_net = _refund.parse_buyer_from_x_payment(_disguised("0xaa"))
ok("payer and network come from the Solana payment, not the decoy",
   _payer_net == (str(_payer.pubkey()), "solana:x"), str(_payer_net))
ok("top-level network suffixes don't mint new keys",
   payment_claim.claim_key(_disguised("0xaa", "eip155:8453:7")) == solana_key)
_evm = json.loads(base64.b64decode(header("0x31")))
_evm["network"] = "eip155:8453:3"
ok("EVM payment: a junk top-level network is ignored",
   payment_claim.claim_key(base64.b64encode(json.dumps(_evm).encode()).decode()) == payment_claim.claim_key(header("0x31")))

def _enc(d) -> str:
    return base64.b64encode(json.dumps(d).encode()).decode()


ic = payment_claim.identity_conflict
_sol = json.loads(base64.b64decode(_svm_header(Signature.default())))
ok("decoy (Solana + fake authorization + top-level Base) → conflict", ic(_disguised("0xaa")) is not None)
ok("decoy without a top-level network → conflict (authorization on Solana)",
   ic(_enc({**_sol, "payload": {**_sol["payload"], "authorization": {"from": "0x19a0"}}})) is not None)
ok("Solana transaction on an EVM accepted → conflict",
   ic(_enc({"accepted": {"network": "eip155:8453"}, "payload": {"transaction": "AA=="}})) is not None)
ok("plain EVM payment → no conflict", ic(header("0x31")) is None)
ok("plain Solana payment → no conflict", ic(_svm_header(Signature.default())) is None)
ok("redundant top-level network that agrees → no conflict",
   ic(_enc({**json.loads(base64.b64decode(header("0x31"))), "network": "eip155:8453"})) is None)
ok("V1 payload (no accepted) → not judged",
   ic(_enc({"x402Version": 1, "network": "base", "payload": {"authorization": {"from": "0xAbC"}}})) is None)
ok("garbage → not judged", ic("not base64!") is None)

# claim
a2a._local_store.clear()
ok("first presentation is claimed", payment_claim.claim(header("0x01")) is True)
ok("second presentation is refused", payment_claim.claim(header("0x01")) is False)
ok("a different nonce is independent", payment_claim.claim(header("0x02")) is True)


# claim lifetime follows the signed authorization, not a fixed TTL
def header_vb(nonce: str, valid_before) -> str:
    return base64.b64encode(json.dumps({
        "x402Version": 2, "accepted": {"network": "eip155:8453"},
        "payload": {"authorization": {"from": "0xAbC", "nonce": nonce, "validBefore": str(valid_before)},
                    "signature": "0x00"},
    }).encode()).decode()


T = 1_800_000_000
F = T + payment_claim.CLAIM_TTL_S
ok("short authorization keeps the 900 s floor", payment_claim.claim_expiry(header_vb("0x10", T + 300), T) == F)
ok("1 h authorization is kept past its validBefore",
   payment_claim.claim_expiry(header_vb("0x11", T + 3600), T) == T + 3600 + payment_claim.CLOCK_SKEW_S)
ok("authorization valid > 1 year is beyond retention (refused, not given a shorter claim)",
   payment_claim.beyond_retention(header_vb("0x12", 2**256), T)
   and payment_claim.beyond_retention(header_vb("0x15", T + 400 * 86400), T))
ok("normal and 1 h authorizations are within retention",
   not payment_claim.beyond_retention(header_vb("0x16", T + 300), T)
   and not payment_claim.beyond_retention(header_vb("0x17", T + 3600), T)
   and not payment_claim.beyond_retention(header("0x18"), T) and not payment_claim.beyond_retention(sol, T))
ok("missing or junk validBefore → floor",
   payment_claim.claim_expiry(header("0x13"), T) == F and payment_claim.claim_expiry(header_vb("0x14", "soon"), T) == F)
ok("Solana / raw headers → floor", payment_claim.claim_expiry(sol, T) == F and payment_claim.claim_expiry("junk", T) == F)

a2a._local_store.clear()
_real_time = time.time  # a2a and payment_claim both read the time module
h1 = header_vb("0x20", int(_real_time()) + 3600)
ok("1 h authorization claimed", payment_claim.claim(h1) is True)
time.time = lambda: _real_time() + 16 * 60   # past the old fixed TTL
ok("copy at 16 min is still refused", payment_claim.claim(h1) is False)
time.time = lambda: _real_time() + 3600 + payment_claim.CLOCK_SKEW_S + 1
ok("after validBefore + skew the claim lapses", payment_claim.claim(h1) is True)
time.time = _real_time

# middleware: a replayed authorization never reaches the route
a2a._local_store.clear()
c = TestClient(app.app)
ran = []
real = app.payment_middleware


def fake_payment_middleware(routes, server):
    async def mw(request, call_next):
        ran.append(request.url.path)
        return await call_next(request)
    return mw


app.payment_middleware = fake_payment_middleware
h = header("0x99")
out = io.StringIO()
with contextlib.redirect_stdout(out):
    r1 = c.post("/v1/roll", json={"low": 1, "high": 6}, headers={"PAYMENT-SIGNATURE": h})
    r2 = c.post("/v1/roll", json={"low": 1, "high": 6}, headers={"PAYMENT-SIGNATURE": h})
logs = out.getvalue().splitlines()
ok("first copy runs the route", r1.status_code == 200 and ran == ["/v1/roll"], f"{r1.status_code} {ran}")
ok("second copy → 402 payment_replayed, route not run",
   r2.status_code == 402 and r2.json()["error"] == "payment_replayed" and ran == ["/v1/roll"], f"{r2.status_code} {ran}")
ok("exactly one PAID_CALL, for the delivered call", sum(ln.startswith("PAID_CALL ") for ln in logs) == 1, str(logs))
ok("replay is logged as payment_replayed", any('"kind":"payment_replayed"' in ln for ln in logs))

# an authorization valid longer than a claim is kept never reaches the route
a2a._local_store.clear()
ran.clear()
app.payment_middleware = fake_payment_middleware
far = header_vb("0x88", int(time.time()) + 2 * 366 * 86400)
out = io.StringIO()
with contextlib.redirect_stdout(out):
    r = c.post("/v1/roll", json={"low": 1, "high": 6}, headers={"PAYMENT-SIGNATURE": far})
ok("over-long authorization → 402 authorization_validity_too_long, route not run, nothing claimed",
   r.status_code == 402 and r.json()["error"] == "authorization_validity_too_long" and ran == [] and not a2a._local_store,
   f"{r.status_code} {ran}")

# PAID_CALL follows the final status: a failed settlement is not a sale
a2a._local_store.clear()


def settle_fails(routes, server):
    async def mw(request, call_next):
        await call_next(request)  # the route runs, then settlement fails
        return app.JSONResponse(status_code=402, content={})
    return mw


app.payment_middleware = settle_fails
out = io.StringIO()
with contextlib.redirect_stdout(out):
    r = c.post("/v1/roll", json={"low": 1, "high": 6}, headers={"PAYMENT-SIGNATURE": header("0x77")})
ok("failed settlement → no PAID_CALL", r.status_code == 402 and "PAID_CALL " not in out.getvalue())

# ledger report: the job is dispatched only once its payment has settled
class _Fake:
    def __init__(self):
        self.calls = []

    def __getattr__(self, name):
        return lambda **kw: self.calls.append((name, kw)) or {}


_real_lambda, _real_ddb = app._lambda, app._ddb
app._lambda, app._ddb = _Fake(), _Fake()
app._PAUSED_PATHS.discard("/v1/ledger/report")  # exercise the dispatch path even while paused in prod
body = {"wallet": "0x" + "ab" * 20}
for label, mw, want in (("settled payment → job dispatched once", fake_payment_middleware, 1),
                        ("failed settlement → job never dispatched", settle_fails, 0)):
    a2a._local_store.clear()
    app._lambda.calls.clear()
    app.payment_middleware = mw
    with contextlib.redirect_stdout(io.StringIO()):
        r = c.post("/v1/ledger/report", json=body, headers={"PAYMENT-SIGNATURE": header(f"0x5{want}")})
    invokes = [kw for name, kw in app._lambda.calls if name == "invoke"]
    ok(label, len(invokes) == want and r.status_code == (200 if want else 402), f"{r.status_code} {len(invokes)}")
app._lambda, app._ddb = _real_lambda, _real_ddb

# a blocked payer is refused before anything runs or is claimed
a2a._local_store.clear()
ran.clear()
app.payment_middleware = fake_payment_middleware
with contextlib.redirect_stdout(io.StringIO()):
    r = c.post("/v1/roll", json={"low": 1, "high": 6},
               headers={"PAYMENT-SIGNATURE": header("0x77", frm="0x19A0cAc832c96CaF290A254113961aE40a62D63D")})
ok("blocked payer → 402 payer_not_accepted, route not run, nothing claimed",
   r.status_code == 402 and r.json()["error"] == "payer_not_accepted" and ran == [] and not a2a._local_store,
   f"{r.status_code} {ran}")


# a self-contradicting payment is refused before the blocklist, slot or claim
a2a._local_store.clear()
ran.clear()
with contextlib.redirect_stdout(io.StringIO()) as out:
    r = c.post("/v1/roll", json={"low": 1, "high": 6}, headers={"PAYMENT-SIGNATURE": _disguised("0xaa")})
ok("decoy → 400 payment_identity_mismatch, route not run, nothing claimed or slotted",
   r.status_code == 400 and r.json()["error"] == "payment_identity_mismatch" and ran == [] and not a2a._local_store,
   f"{r.status_code} {ran} {list(a2a._local_store)}")
ok("...and the rejection is logged with its reason",
   '"kind":"payment_identity_mismatch"' in out.getvalue() and "contradicts" in out.getvalue(), out.getvalue()[-300:])


# an SDK-side rejection logs its reason, and every 402 body says how to pay
def rejects(reason):
    def factory(routes, server):
        async def mw(request, call_next):
            from starlette.responses import JSONResponse as _JR
            pr = {"x402Version": 2, "error": reason, "resource": {"url": "https://api.anchor-x402.com/v1/roll"},
                  "accepts": [{"scheme": "exact", "network": "eip155:8453"}]}
            return _JR({}, status_code=402, headers={"payment-required": base64.b64encode(json.dumps(pr).encode()).decode()})
        return mw
    return factory


a2a._local_store.clear()
app.payment_middleware = rejects("No matching payment requirements")
with contextlib.redirect_stdout(io.StringIO()) as out:
    r = c.post("/v1/roll", json={"low": 1, "high": 6}, headers={"PAYMENT-SIGNATURE": header("0x5a")})
ok("SDK rejection → its reason is in the CHALLENGE line",
   r.status_code == 402 and '"err":"No matching payment requirements"' in out.getvalue(), out.getvalue()[-300:])
_hdr = json.loads(base64.b64decode(r.headers["payment-required"]))
ok("402 body carries how_to_pay; the payment-required header does not",
   r.json().get("how_to_pay", {}).get("guide", "").startswith("https://") and "how_to_pay" not in _hdr)


def settles_with_receipt(routes, server):
    async def mw(request, call_next):
        resp = await call_next(request)
        resp.headers["payment-response"] = base64.b64encode(json.dumps(
            {"success": True, "transaction": "0xabc", "network": "eip155:8453", "payer": "0xAbC"}).encode()).decode()
        return resp
    return mw


# the settle receipt is logged, tx hash included
a2a._local_store.clear()
app.payment_middleware = settles_with_receipt
out = io.StringIO()
with contextlib.redirect_stdout(out):
    c.post("/v1/roll", json={"low": 1, "high": 6}, headers={"PAYMENT-SIGNATURE": header("0x66")})
settle = [ln for ln in out.getvalue().splitlines() if ln.startswith("SETTLE ")]
ok("one SETTLE line carrying the facilitator tx hash",
   len(settle) == 1 and '"transaction":"0xabc"' in settle[0] and '"success":true' in settle[0], str(settle))

# per-payer in-flight cap
a2a._local_store.clear()
held = [payment_claim.acquire_slot("0xFeed") for _ in range(payment_claim.MAX_IN_FLIGHT)]
ok("a wallet gets MAX_IN_FLIGHT slots", all(held) and len(set(held)) == payment_claim.MAX_IN_FLIGHT, str(held))
ok("...and no more", payment_claim.acquire_slot("0xfeed") is None)
payment_claim.release_slot(held[0])
ok("a released slot can be taken again", payment_claim.acquire_slot("0xFEED") == held[0])

a2a._local_store.clear()
ran.clear()
app.payment_middleware = fake_payment_middleware
busy = "0x00000000000000000000000000000000000b05e1"
for _ in range(payment_claim.MAX_IN_FLIGHT):
    payment_claim.acquire_slot(busy)
with contextlib.redirect_stdout(io.StringIO()):
    r = c.post("/v1/roll", json={"low": 1, "high": 6}, headers={"PAYMENT-SIGNATURE": header("0x44", frm=busy)})
ok("wallet at the cap → 429 too_many_in_flight, route not run, authorization not claimed",
   r.status_code == 429 and r.json()["error"] == "too_many_in_flight" and ran == []
   and not any(k.startswith("pay:") for k in a2a._local_store), f"{r.status_code} {ran}")

a2a._local_store.clear()
ran.clear()
with contextlib.redirect_stdout(io.StringIO()):
    r = c.post("/v1/roll", json={"low": 1, "high": 6}, headers={"PAYMENT-SIGNATURE": header("0x43", frm=busy)})
free_again = payment_claim.acquire_slot(busy) == f"inflight:{busy}:0"
ok("a finished request releases its slot", r.status_code == 200 and free_again, f"{r.status_code} {free_again}")

# free routes are untouched by a stray payment header
app.payment_middleware = real
a2a._local_store.clear()
ok("free route with a payment header is not claimed",
   c.get("/health", headers={"PAYMENT-SIGNATURE": header("0x55")}).status_code == 200 and not a2a._local_store)

print()
if _fails:
    print(f"{_fails} FAILED")
    sys.exit(1)
print("all payment-claim checks OK")
