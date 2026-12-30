# spend.anchor-x402 — agent spending dashboard

See what your AI agent is spending money on: a public Base wallet's x402 activity,
grouped by merchant/service, recurring services, daily totals, and exportable
records.

## Layout

    docs/spend-dashboard/              static dashboard: index.html, app.js,
                                      styles.css, sample/summary.json,
                                      sample/transactions.csv
    spend-dashboard/fetch-spending.py  local paid API client
    spend-dashboard/requirements.txt   dependencies for the client

The dashboard is static and served from GitHub Pages at `/spend-dashboard/` under
anchor-x402.com. It never holds a key. Live reads run locally with your own key.

## Local workflow

    python3 -m venv .venv
    . .venv/bin/activate
    pip install -r spend-dashboard/requirements.txt
    export BASE_PRIVATE_KEY=0xyour_private_key
    python spend-dashboard/fetch-spending.py --wallet 0xYourBaseWallet --outdir out
    python spend-dashboard/fetch-spending.py --wallet 0xYourBaseWallet --report

Then load `out/summary.json` (or `out/report.csv`) in the dashboard. Serve the
dashboard over HTTP for the sample to load:

    cd docs/spend-dashboard
    python3 -m http.server 8080

## Real output shapes

Summary (`/v1/ledger/summary`, $0.01):

    totals: { usdc, tx_count, unique_recipients, identified_pct, ... }
    groups: [{ label, recipient, service_id, usdc, tx_count, avg_call_price,
               first_tx, last_tx }]
    daily:  [{ date, usdc, tx_count }]
    range:  { from, to }
    direction, granularity, registry_version, spec_version

There is no top-level `total_usdc`, `count`, or `truncated`.

Report CSV (`/v1/ledger/report` deliverable):

    timestamp,tx_hash,recipient,service_id,service_name,category,amount_usdc,direction

`timestamp` is ISO; there is no `date` column. `service_name` is the registry
label. When it is empty, the dashboard labels x402 rows `Unknown recipient` and
everything else `Other transfer` (capitalized).

## Limits and failure modes

- Summary sync is capped at **31 days**. A longer range returns 422
  (`range_too_long`/`range_too_active`); use the async report.
- A busy range returns `422 range_too_active`. It does not return a partial or
  truncated summary. Treat a 422 as a failure, not a lower bound.
- Labels are estimates. Verify a disputed charge against the transaction.
- x402 spend is not all wallet spending. `include_unfiltered: true` adds
  non-x402 transfers labeled `Other transfer`.
- Use `--format both` or `markdown` for a report with SHA-256/signature/anchor.
  CSV-only is data; it does not give the same checkable report artifact.
- Report jobs can fail above roughly 25,000 transfers. Failed Base jobs may be
  refunded automatically; Solana/Arc may show `refund_pending: "manual"` and need
  a manual refund. Verify the refund.

## Privacy

Only a public wallet and period are sent for a ledger read. The dashboard is
static; no keys or accounts. The script uses your key locally and does not store
it. Report URLs are unguessable but public to anyone with the link, retained
about 12 months.

## License

MIT. See ../LICENSE.
