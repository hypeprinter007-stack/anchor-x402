---
layout: page
title: "Agent spending dashboard"
description: "See what your AI agent is spending on: a free sample dashboard, an open-source local version with a paid summary and signed report, and the audit-my-spending skill."
permalink: /spend-dashboard/
---

# Agent spending dashboard

> **The question an owner actually has:** "Where is my agent's money going?"

`spend.anchor-x402.com` is a dashboard for AI agent x402 spending. It turns a
public Base wallet's reconstructed ledger into categorized totals, merchant and
service breakdowns, recurring services, daily trends, and exportable accounting
records.

The hosted sample is the free way to see the product. The open-source local
version is the supported way to read your own wallet, because the ledger calls
are paid and should run with your own key and your own approval.

## What you get

- Enter a public Base wallet and a period (default last 30 days).
- Spending by merchant/service or recipient address.
- Recurring services inferred from transaction rows.
- Daily spending totals.
- Export summary JSON or category CSV.
- Generate a signed, anchored expense report with the paid report job.

## Sample

The dashboard ships with a clearly labeled synthetic sample: no live wallet, no
private data, no keys. Open `spend-dashboard/index.html` in this repo, or use the
hosted sample when available. The sample demonstrates the layout and the
interpretation, not a real balance.

## Open-source local version

    spend-dashboard/
      index.html           static dashboard + export loader
      fetch-spending.py    local paid API client
      sample/              sample summary and transactions
      requirements.txt     dependencies for the local client

Run it with your own Base wallet:

    python3 -m venv .venv
    . .venv/bin/activate
    pip install -r spend-dashboard/requirements.txt
    export BASE_PRIVATE_KEY=0xyour_private_key
    python spend-dashboard/fetch-spending.py --wallet 0xYourBaseWallet --outdir out
    python spend-dashboard/fetch-spending.py --wallet 0xYourBaseWallet --report

Then load `out/summary.json` (and `out/report.csv`) in the dashboard. The script
does not store keys; keep the key in a secret manager. The dashboard itself is
static and needs no backend or wallet connection.

## Pricing and the loop

    $0.01  POST /v1/ledger/summary   categorized totals, grouped by service,
                                     recipient, or day
    $0.35  POST /v1/ledger/report    async signed, anchored Markdown/CSV

The summary is a fast read. The report is the accounting artifact: it includes a
SHA-256, an EIP-191 signature, and Base/Solana anchor transactions. Verify the
hash and signer before relying on it. Report URLs are unguessable but public to
anyone with the link, retained about 12 months.

## Agent skill

`audit-my-spending` encodes the workflow: confirm the wallet/period, call the
summary, interpret totals and recurring services, and offer the signed report
only when the owner wants one. It does not order a report automatically.

    npx skills add hypeprinter007-stack/anchor-agent-skills --skill audit-my-spending

## Privacy and limits

- Only a public wallet and date range are sent for a ledger read.
- Merchant labels are estimates; verify a disputed charge against the transfer.
- x402 spend is not all wallet spending; `include_unfiltered` adds non-x402
  transfers as `other_transfer` when requested.
- Summary is reconstructed at request time and can be partial/truncated; treat it
  as a lower bound. Sync is capped at 90 days; longer ranges use the async job.
- Report jobs above ~25,000 transfers fail; failed jobs may be refunded
  automatically on Base or require manual refund on Solana/Arc.
- This is not accounting, tax, or legal advice.

## Hosted domain

The open-source files are ready for `spend.anchor-x402.com`; that hostname needs
DNS/hosting before it resolves. Until then, use the local version and the pages
in this repo. The dashboard's paid path is the same API used by the docs, so no
separate metering logic is required.

## Markdown version

[Raw guide](https://raw.githubusercontent.com/hypeprinter007-stack/anchor-x402/main/docs/spend-dashboard/index.md)

---

[All task pages](/tasks/) · [llms.txt](/llms.txt)
