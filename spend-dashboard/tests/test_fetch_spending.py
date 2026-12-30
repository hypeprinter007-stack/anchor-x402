#!/usr/bin/env python3
"""Offline test for fetch-spending.py's control flow (no network, no payment)."""
import asyncio
import importlib.util
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("fp", ROOT / "spend-dashboard/fetch-spending.py")
fp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fp)


class Resp:
    def __init__(self, status_code, payload):
        self.status_code = status_code
        self._payload = payload
        self.text = json.dumps(payload)

    def json(self):
        return self._payload


class Http:
    def __init__(self, summary, job, statuses, summary_status=200):
        self.summary = summary
        self.job = job
        self.statuses = list(statuses)
        self.summary_status = summary_status
        self.posts = []

    async def post(self, url, json=None):
        self.posts.append((url, json))
        if url.endswith("/v1/ledger/summary"):
            return Resp(self.summary_status, self.summary)
        if url.endswith("/v1/ledger/report"):
            return Resp(200, self.job)
        raise AssertionError(url)


class Ctx:
    def __init__(self, http):
        self.http = http

    async def __aenter__(self):
        return self.http

    async def __aexit__(self, *exc):
        return False


def run(tmp, statuses, summary=None, job=None, summary_status=200):
    summary = summary or {
        "wallet": "0xabc", "chain": "base",
        "range": {"from": "2026-11-01T00:00:00Z", "to": "2026-12-01T00:00:00Z"},
        "direction": "outbound",
        "totals": {"usdc": "1.234567", "tx_count": 2, "unique_recipients": 1, "identified_pct": 100.0},
        "groups": [{"label": "svc", "usdc": "1.234567", "tx_count": 2}],
        "daily": [{"date": "2026-11-01", "usdc": "1.234567", "tx_count": 2}],
        "granularity": "day",
    }
    job = job or {"job_id": "job1", "status_url": "https://api.example/status", "eta_seconds": 1}
    deliverable = {
        "report_csv_url": "https://api.example/report.csv",
        "report_markdown_url": "https://api.example/report.md",
        "report_sha256": "abc",
        "signature": {"signer": "0xsig"},
        "anchor": {"base_tx": "0xbase", "solana_tx": "xsol"},
    }
    statuses = list(statuses) or [{"status": "DELIVERED", "deliverable": deliverable}]

    http = Http(summary, job, statuses, summary_status)
    fp.paid_client = lambda: object()
    fp.x402HttpxClient = lambda client: Ctx(http)
    fp.httpx = type("H", (), {"get": staticmethod(lambda url, timeout=30: Resp(200, statuses.pop(0)))})
    downloads = []
    fp.download = lambda url, path: (path.write_text("csv"), downloads.append(url))
    sleeps = []
    fp.time.sleep = lambda s: sleeps.append(s)

    old = sys.argv
    sys.argv = ["fetch-spending.py", "--wallet", "0xabc", "--outdir", tmp, "--report"]
    try:
        code = asyncio.run(fp.main())
    finally:
        sys.argv = old
    return code, downloads, sleeps


def main():
    failures = []

    def check(label, cond, detail=""):
        print(("ok   " if cond else "FAIL ") + label, "" if cond else detail)
        if not cond:
            failures.append(label)

    with tempfile.TemporaryDirectory() as tmp:
        code, downloads, sleeps = run(tmp, [
            {"status": "UNKNOWN"},
            {"status": "IN_PROGRESS"},
            {"status": "DELIVERED", "deliverable": {
                "report_csv_url": "https://api.example/report.csv",
                "report_sha256": "abc",
                "signature": {"signer": "0xsig"},
                "anchor": {"base_tx": "0xbase", "solana_tx": "xsol"},
            }},
        ])
        check("UNKNOWN then DELIVERED exits 0", code == 0, code)
        check("summary.json written", (Path(tmp) / "summary.json").exists())
        check("report-status.json written", (Path(tmp) / "report-status.json").exists())
        check("report.csv downloaded", any(d.endswith("report.csv") for d in downloads))
        check("retried after UNKNOWN instead of stopping", len(sleeps) >= 2)

    with tempfile.TemporaryDirectory() as tmp:
        code, _, _ = run(tmp, [{"status": "FAILED", "error": "range_too_active", "refund_tx": "0xrefund"}])
        check("FAILED exits 2", code == 2, code)

    with tempfile.TemporaryDirectory() as tmp:
        code, _, _ = run(tmp, [], summary_status=422)
        check("422 summary exits 1", code == 1, code)
        check("no summary.json on 422", not (Path(tmp) / "summary.json").exists())

    print()
    if failures:
        print(f"{len(failures)} failure(s): {failures}")
        return 1
    print("all fetch-spending control-flow checks OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
