---
layout: page
title: "Agent spending dashboard guide"
description: "Real ledger summary and CSV formats, the 31-day sync cap, range_too_active, Other transfer, signed-report caveats, and the open-source local workflow."
permalink: /spend-dashboard-guide/
---

# Agent spending dashboard guide

> **The question an owner actually has:** "Where is my agent's money going?"

The dashboard is a static page at `/spend-dashboard/` (served from GitHub Pages
under `anchor-x402.com`). The paid reads run locally with your own key via
`spend-dashboard/fetch-spending.py`; the dashboard never holds a key.

This guide documents the real output shapes and limits. If a number or field
disagrees with this page, trust the API response and tell us.

## Real summary format

`POST /v1/ledger/summary` returns:

```json
{
  "wallet": "0xBaseWallet",
  "chain": "base",
  "range": { "from": "2026-11-01T00:00:00Z", "to": "2026-12-01T00:00:00Z" },
  "direction": "outbound",
  "totals": {
    "usdc": "128.420000",
    "tx_count": 87,
    "unique_recipients": 23,
    "identified_pct": 82.4
  },
  "groups": [
    {
      "label": "model inference",
      "recipient": "0xRecipient",
      "service_id": "inference",
      "usdc": "58.750000",
      "tx_count": 22,
      "avg_call_price": "2.670455",
      "first_tx": "2026-11-07T00:00:00Z",
      "last_tx": "2026-11-24T00:00:00Z"
    }
  ],
  "daily": [
    { "date": "2026-11-12", "usdc": "22.750000", "tx_count": 9 }
  ],
  "granularity": "day",
  "registry_version": "2026-12-01",
  "spec_version": "1.0"
}
```

Key points:

- Totals live under `totals.usdc` and `totals.tx_count`; there is no top-level
  `total_usdc`, `count`, or `truncated`.
- Categories are `groups[]` with `label`, `usdc`, `tx_count`, and optional
  `recipient`/`service_id`.
- Daily is `daily[]` with `date`, `usdc`, `tx_count`.
- `granularity` is `day`, or `week` when the range exceeds 90 days and the daily
  series is rolled up to Mondays. That is a display rollup, not a range limit.

## Real report CSV format

The signed report CSV has this header:

```
timestamp,tx_hash,recipient,service_id,service_name,category,amount_usdc,direction
```

Rows are individual transfers. `service_name` is the registry label; when it is
empty and `category` is `x402`, the dashboard labels the group `Unknown
recipient`; otherwise `Other transfer` (with that capitalization). `amount_usdc`
is a decimal string; `timestamp` is an ISO timestamp, not a `date` column.

## Limits and failure modes

- **Summary sync cap: 31 days.** A longer range returns `422
  range_too_long`/`range_too_active`; use the async report for larger ranges.
  (The internal daily rollup can use 90 days for display, but the sync endpoint
  is capped at 31.)
- **No partial/lower-bound summary.** A successful summary is the reconstructed
  result for the scanned transfers. A busy range fails with `422
  range_too_active`; it does not return a truncated result. Do not describe a
  failure as a lower bound.
- **Labels are estimates.** Merchant/service names come from the registry; an
  unmatched x402 transfer is `Unknown recipient`, and non-x402 USDC is `Other
  transfer`. Verify a disputed charge against the transaction.
- **x402 spend is not all wallet spending.** By default the query is x402 only.
  `include_unfiltered: true` adds non-x402 transfers labeled `Other transfer`.
- **Report formats.** Use `--format both` or `markdown` when you need the
  report's SHA-256/signature/anchor for verification. A CSV-only report is data;
  it does not give you the same checkable report artifact.
- Report jobs can fail above roughly 25,000 transfers in the range. Failed jobs
  paid on Base may be refunded automatically; Solana/Arc may show
  `refund_pending: "manual"` and need a manual refund. Verify the refund rather
  than assume.

## Open-source local workflow

    cd spend-dashboard
    python3 -m venv .venv
    . .venv/bin/activate
    pip install -r requirements.txt
    export BASE_PRIVATE_KEY=0xyour_private_key
    python fetch-spending.py --wallet 0xYourBaseWallet --outdir out
    python fetch-spending.py --wallet 0xYourBaseWallet --report

The dashboard is static. Serve it over HTTP (for example `python3 -m http.server`
in `docs/spend-dashboard`) and open `/spend-dashboard/`; `file://` blocks the
sample fetch. Load `out/summary.json` or `out/report.csv` in the file picker.

The script uses your key locally, prints the payload/errors, and never uploads
the report. The dashboard's export buttons only export data you have loaded.

## Skill

`audit-my-spending` follows the same rules: confirm wallet/period, call the
summary, interpret `totals`/`groups`/`daily`, treat `422 range_too_active` as a
failure rather than a partial result, and offer the signed report only when
wanted.

## Markdown version

[Raw guide](https://raw.githubusercontent.com/hypeprinter007-stack/anchor-x402/main/docs/spend-dashboard-guide.md)

---

[Dashboard](/spend-dashboard/) · [All task pages](/tasks/) · [llms.txt](/llms.txt)
