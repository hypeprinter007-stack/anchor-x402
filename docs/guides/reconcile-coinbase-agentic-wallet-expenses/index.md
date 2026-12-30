---
layout: page
title: "How to reconcile Coinbase Agentic Wallet expenses"
description: "Reconcile an Agentic Wallet's Base USDC expenses with Anchor's ledger: summary, signed report, transaction matching, and accounting notes."
permalink: /guides/reconcile-coinbase-agentic-wallet-expenses/
---

# How to reconcile Coinbase Agentic Wallet expenses

An Agentic Wallet gives you a balance and a transaction history. Accounting
needs a period, a classification, and evidence for every material line. This
guide reconciles the wallet's Base USDC expenses with Anchor's reconstructed
ledger.

Scope: a Base Agentic Wallet, USDC, and x402 spend. Anchor's ledger covers Base
only. Both calls are paid per request with x402, so you need a wallet with a
little USDC on Base and its private key in your code.
[How x402 payments work](/guides/pay-x402-api-node/).

How payments are recognised: the recipient matches anchor's registry of known
x402 services, or the transaction calls USDC's `transferWithAuthorization` (the
method x402 payments settle with) directly. Payments sent through a smart-account
wallet that wraps that call may be missed, so compare against the wallet's own
history. This matters here: if the Agentic Wallet is a smart
account, check how its payments appear on-chain before relying on the totals.

## 1. Export the wallet side

Use the wallet provider's statement/export for the period. Capture:

- Account address and chain (Base).
- Starting and ending balances, or a full transaction export.
- Dates/times in a consistent timezone (UTC preferred).
- Fees, if shown separately from amounts.
- Any external references: invoice IDs, merchant emails, order numbers.

If the export is unavailable, reconstruct from the chain and label what is missing.

## 2. Pull the Anchor ledger

Fast view: `POST /v1/ledger/summary` with wallet, period (up to 31 days),
direction outbound, and `group_by` (service or recipient). **$0.01**.

Evidence: `POST /v1/ledger/report` with `group_by` and `format: "both"` (the
default). **$0.35**, async job, poll the status URL. The Markdown report's
fingerprint is signed and anchored to Base and Solana; the CSV is not, so keep
the Markdown file as the evidence copy.

Record the exact request, job id, and delivery time. Do not resubmit a pending
job to force a faster result.

## 3. Build a reconciliation key

Match on the strongest available key, in order:

1. Transaction hash or signature (best).
2. Amount + recipient + timestamp window (if hashes are missing).
3. Merchant/label + invoice reference (weakest; use only to narrow).

Keep a status per line: matched, unmatched, duplicate, refund/transfer in, fee,
or unknown. A blank match is an exception, not a rounding error.

## 4. Reconcile amounts

- Compare gross spend before fees to the wallet export; include gas/fees separately
  if the export shows them.
- Handle refunds, batch transfers, and payments that span multiple lines.
- Do not assume one x402 payment equals one ledger line; group or split as the
  data requires.
- Treat USDC as the token; native ETH value and other tokens are separate.
- Round consistently and state the units. The JSON summary rounds USDC to 4
  decimal places; the CSV in the report carries exact 6-decimal amounts.

## 5. Investigate exceptions

Common causes:

- Merchant label changed or is missing.
- The transfer was a test, sweep, or internal transfer, not x402 spend.
- A refund or incoming transfer offset an outbound charge.
- The period boundary cut a transfer in half (use a wider window and split).
- A payment went through a smart-account wrapper and wasn't recognised as x402.
- A duplicate job or double charge; check job ids before assuming double spend.

Escalate material differences to a human with the evidence, not just a total.

## 6. Produce the accounting output

Provide:

- Period, wallet, chain, and currency.
- Total x402 spend, transaction count, and exceptions.
- A breakdown by service/recipient with method (matched/unmatched).
- The signed report and anchor links for verification.
- A short methodology note: reconstructed from chain data at request time; labels
  are estimates; non-x402 transfers are separate unless included.

If a report is needed for auditors, give them the signed Markdown report and the
job metadata, not a spreadsheet exported from the API. The signature proves the
report came from Anchor unchanged; it does not prove the figures are complete
or the accounting treatment is correct.

## 7. Recurring cadence

- Run summary daily or on a schedule for high-activity wallets.
- Generate signed reports monthly or at period close.
- Re-run after incidents or chain reorgs; compare deltas rather than assuming the
  old report is still complete.
- Monitor new recipients and large amounts; screen future payments with the
  [screening guide](/guides/screen-an-x402-merchant-before-paying/).

## Limits

- Ledger data is reconstructed from chain data at request time, not stored
  merchant records.
- Merchant labels are estimates; a disputed label is an investigation, not a fact.
- x402 spend is not all wallet spending. Non-x402 transfers are excluded unless
  explicitly included and labeled `Other transfer`.
- The signed report is evidence of the reconstructed activity and anchor, not a
  guarantee that the business classification is correct.
- Coinbase-specific statement formats change; map fields explicitly and do not
  assume a fixed schema.

## Where this fits

See [Track x402 spending](/track-x402-spending/) and
[Generate a signed expense report](/agent-expense-report/). The
[generate-expense-report skill](https://github.com/hypeprinter007-stack/anchor-agent-skills/tree/main/skills/generate-expense-report)
encodes the report workflow.

## Markdown version

[Raw guide](https://raw.githubusercontent.com/hypeprinter007-stack/anchor-x402/main/docs/guides/reconcile-coinbase-agentic-wallet-expenses/index.md)

---

[All task pages](/tasks/) · [llms.txt](/llms.txt)
