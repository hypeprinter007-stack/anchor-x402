#!/usr/bin/env python3
"""Fetch a categorized summary and/or signed anchored report for a Base wallet.

Run this locally, on your own machine, with your own x402 wallet. It never
stores a private key and never uploads the report. The dashboard itself is
static; this script produces the export and, optionally, the paid signed report.

Examples:
  export BASE_PRIVATE_KEY=0x...
  python fetch-spending.py --wallet 0xYourBaseWallet --outdir out
  python fetch-spending.py --wallet 0xYourBaseWallet --report

Requires: pip install -r requirements.txt (x402, eth-account, httpx)
"""
import argparse
import json
import os
import pathlib
import sys
import time
import urllib.request

import httpx

try:
    from eth_account import Account
    from x402.client import x402Client
    from x402.http.clients.httpx import x402HttpxClient
    from x402.mechanisms.evm.exact.client import ExactEvmScheme
    from x402.mechanisms.evm.signers import EthAccountSigner
except ImportError as e:
    sys.exit(f"Missing dependency: {e}. Run: pip install -r requirements.txt")


API = "https://api.anchor-x402.com"


def paid_client():
    key = os.environ.get("BASE_PRIVATE_KEY") or os.environ.get("PRIVATE_KEY")
    if not key:
        sys.exit("Set BASE_PRIVATE_KEY (or PRIVATE_KEY) to your own Base wallet key.")
    client = x402Client()
    client.register("eip155:8453", ExactEvmScheme(
        EthAccountSigner(Account.from_key(key))
    ))
    return client


def payload(args):
    p = {"wallet": args.wallet, "direction": args.direction, "group_by": args.group_by}
    if args.from_:
        p["from"] = args.from_
    if args.to:
        p["to"] = args.to
    if args.min_amount:
        p["min_amount"] = args.min_amount
    if args.include_unfiltered:
        p["include_unfiltered"] = True
    return p


def save_json(path: pathlib.Path, obj) -> None:
    path.write_text(json.dumps(obj, indent=2, sort_keys=True) + "\n")
    print(f"wrote {path}")


def download(url: str, path: pathlib.Path) -> None:
    with urllib.request.urlopen(url, timeout=30) as r:
        path.write_bytes(r.read())
    print(f"wrote {path}")


async def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--wallet", required=True, help="Base EVM address to audit")
    ap.add_argument("--from", dest="from_", help="ISO start (default: 30 days)")
    ap.add_argument("--to", help="ISO end (default: now)")
    ap.add_argument("--direction", choices=["outbound", "inbound", "both"], default="outbound")
    ap.add_argument("--group-by", dest="group_by", choices=["service", "recipient", "day"], default="service")
    ap.add_argument("--min-amount", dest="min_amount", help="Minimum USDC per transfer")
    ap.add_argument("--include-unfiltered", action="store_true", help="Include non-x402 transfers")
    ap.add_argument("--outdir", default="spending-export", help="Output directory (default: spending-export)")
    ap.add_argument("--report", action="store_true", help="Also request the signed, anchored report ($0.35)")
    ap.add_argument("--format", choices=["markdown", "csv", "both"], default="both")
    args = ap.parse_args()

    out = pathlib.Path(args.outdir)
    out.mkdir(parents=True, exist_ok=True)
    p = payload(args)

    client = paid_client()

    async with x402HttpxClient(client) as http:
        r = await http.post(f"{API}/v1/ledger/summary", json=p)
        if r.status_code >= 400:
            print(f"summary failed ({r.status_code}): {r.text[:500]}")
            print("422 range_too_active: too many transfers in the window; narrow the dates. 422 range_too_long: the summary covers up to 31 days; use --report for up to 90.")
            return 1
        summary = r.json()
    save_json(out / "summary.json", summary)

    if args.report:
        if args.format == "csv":
            print("note: CSV-only is data. Request --format both (or markdown) when you need the hash/signature/anchor you can verify.")

        async with x402HttpxClient(client) as http:
            r = await http.post(f"{API}/v1/ledger/report", json={**p, "format": args.format})
            if r.status_code >= 400:
                print(f"report request failed ({r.status_code}): {r.text[:500]}")
                return 1
            job = r.json()

        print(f"report job {job['job_id']} accepted; eta {job.get('eta_seconds', 120)}s")
        status = {}
        deadline = time.time() + 300
        unknown_streak = 0
        while time.time() < deadline:
            st = httpx.get(job["status_url"], timeout=30).json()
            status = st
            state = st.get("status")
            if state in ("DELIVERED", "FAILED"):
                break
            unknown_streak = unknown_streak + 1 if state == "UNKNOWN" else 0
            if unknown_streak >= 10:
                print("report status stayed UNKNOWN; refusing to guess. Preserve the job id and check manually.")
                break
            time.sleep(2)

        if status.get("status") != "DELIVERED":
            print(f"report not delivered: {status.get('status')} {status.get('error') or ''}")
            if status.get("refund_tx"):
                print(f"refund_tx: {status['refund_tx']}")
            if status.get("refund_pending"):
                print(f"refund_pending: {status['refund_pending']} (verify; do not assume)")
            return 2

        d = status.get("deliverable") or {}
        save_json(out / "report-status.json", status)
        if d.get("report_csv_url"):
            download(d["report_csv_url"], out / "report.csv")
        if d.get("report_markdown_url"):
            download(d["report_markdown_url"], out / "report.md")
        if d.get("report_sha256"):
            print(f"report sha256: {d['report_sha256']}")
        print(f"signature signer: {(d.get('signature') or {}).get('signer')}")
        print(f"anchor: base={(d.get('anchor') or {}).get('base_tx')} solana={(d.get('anchor') or {}).get('solana_tx')}")

    print(f"\nExport written to {out.resolve()}. Load summary.json / report.csv in the dashboard.")
    return 0


if __name__ == "__main__":
    raise SystemExit(__import__("asyncio").run(main()))
