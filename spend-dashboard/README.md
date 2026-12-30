# spend.anchor-x402 — open-source agent spending dashboard

See what your AI agent is spending money on: a public Base wallet's x402 activity,
grouped by merchant/service, recurring services, daily totals, and exportable
records.

This repository contains:

    index.html              static dashboard (sample + local export loader)
    fetch-spending.py       local paid API client: summary and signed report
    sample/                 synthetic sample dashboard data
    requirements.txt        Python dependencies for fetch-spending.py

The hosted sample is spend.anchor-x402.com when deployed. The open-source local
version is the supported, auditable way to read your own wallet: it runs on your
machine, uses your own x402 wallet, and does not send your data to Anchor beyond
the public wallet and period you request.

## Quick start (sample)

    open index.html

The dashboard loads a synthetic sample. It is labeled SAMPLE and is not a live
wallet.

## Local live version

The ledger calls are pay-per-call:

    $0.01  POST /v1/ledger/summary   categorized totals, grouped by service,
                                     recipient, or day
    $0.35  POST /v1/ledger/report    async signed, anchored Markdown/CSV report

You need a Base wallet/key that can make x402 payments. The script does not ask
for a key in the browser and does not store one:

    python3 -m venv .venv
    . .venv/bin/activate
    pip install -r requirements.txt
    export BASE_PRIVATE_KEY=0xyour_private_key
    python fetch-spending.py --wallet 0xYourBaseWallet --outdir out
    python fetch-spending.py --wallet 0xYourBaseWallet --report

Then open `index.html` and load `out/summary.json`, or `out/report.csv` for
transaction-level rows. `fetch-spending.py --report` polls the job, downloads the
Markdown/CSV, and prints the SHA-256, signer, and anchor links.

## What it does

- Enter a public Base wallet and a period (default last 30 days).
- See spending by merchant/service or recipient.
- Identify recurring services from transaction rows.
- Track daily spending.
- Export summary JSON or category CSV.
- Generate a signed, anchored expense report through the paid report job.

## Privacy and safety

- Only a public wallet address and date range are sent for a ledger read.
- The dashboard is static; no keys, wallet connection, or account are required
  to view the sample or load a local export.
- Live calls are paid and use your own key in your local environment. Keep the
  key in a secret manager; do not commit it.
- Merchant labels are estimates. Verify a disputed charge against the underlying
  transfer.
- x402 spend is not all wallet spending; use `include_unfiltered` only when you
  want non-x402 transfers labeled `other_transfer`.
- The report URL is unguessable but not private; anyone with the link can open
  it. Reports are retained for 12 months.

## Limits

- Summary is reconstructed from chain data at request time; it may be partial or
  truncated. Treat truncated output as a lower bound.
- Sync summary caps at 90 days; longer ranges need the async report.
- Reports fail above ~25,000 transfers in the range; failed jobs may be refunded
  automatically (Base) or require manual refund (Solana/Arc).
- This is not accounting, tax, or legal advice.

## License

MIT. See ../LICENSE.
