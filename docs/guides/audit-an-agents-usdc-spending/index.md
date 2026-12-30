---
layout: page
title: "How to audit an autonomous agent's USDC spending"
description: "Reconstruct and audit an agent wallet's x402 spend with Anchor's ledger: summary for speed, signed report for evidence, and a reconciliation routine."
permalink: /guides/audit-an-agents-usdc-spending/
---

# How to audit an autonomous agent's USDC spending

An audit that starts with a dashboard is not an audit. Start from the wallet,
the period, and the transfers you can verify, then reconstruct spend, label it,
and reconcile the labels against the underlying transactions.

Anchor offers two levels:

- `/v1/ledger/summary` — fast totals and a breakdown, **$0.01**.
- `/v1/ledger/report` — signed Markdown/CSV artifacts anchored to Base and Solana,
  **$0.35**, as an async job.

Use summary for exploration; use the report when you need an artifact someone
else can verify.

Both read the wallet's USDC transfers on Base directly from the public
blockchain at request time, so nothing has to be set up in advance. Both are
paid per call with x402, so you need a wallet with a little USDC on Base and its
private key in your code. [How x402 payments work](/guides/pay-x402-api-node/).

How payments are recognised: the recipient matches anchor's registry of known
x402 services, or the transaction calls USDC's `transferWithAuthorization` (the
method x402 payments settle with) directly. Payments sent through a smart-account
wallet that wraps that call may be missed, so compare against the wallet's own
history.

## 1. Define the scope

- Wallet: the agent's `0x` address. Only Base is covered.
- Period: start and end in UTC, up to 31 days for a summary and 90 days for a
  report. A plain date like `2026-11-30` as `to` includes that whole day.
- Direction: outbound spend, inbound revenue, or both.
- Attribution: x402 only, or all transfers with `include_unfiltered`.
- Granularity: service, recipient, or day.

Write these down before spending money on data. Reconstructing a different scope
later costs another call and may not reproduce the same labels.

## 2. Get a fast picture

`POST /v1/ledger/summary` with the wallet, period, direction, and `group_by`.

Example:

```python
payload = {
    "wallet": "0xAgentWallet",
    "from": "2026-11-01T00:00:00Z",
    "to": "2026-12-01T00:00:00Z",
    "direction": "outbound",
    "group_by": "service",
}
```

Look for:

- Total spend and transaction count.
- Concentration: one service or recipient dominating.
- Odd timing: spikes at known off-hours or during incidents.
- `totals.identified_pct`: the share matched to a known service. A low number
  means many payments are grouped as `Unknown recipient`.

If the period has too much activity, the call fails with `422 range_too_active`
instead of returning a partial total. Split the period and add the results.

## 3. Get the signed report

`POST /v1/ledger/report` with the same scope plus `format` and `group_by`. Keep
`format` at `both` (the default): the signature and on-chain anchor cover the
Markdown file, so a CSV-only report can't be checked. It returns a job id and
status URL. Poll the status URL (free); on completion, retrieve the signed report
and anchor metadata. See [Generate a signed expense report](/agent-expense-report/).

Practical tips:

- Save the job id and the exact request; reproducibility starts there.
- Poll with backoff; do not resubmit the paid request while a job is pending.
- If a job fails and you paid in USDC on Base, it is refunded automatically and
  `refund_tx` shows the transaction. Solana or Arc payments show
  `refund_pending: "manual"`. Check the wallet before assuming a refund landed.
- Store the report bytes, the anchor transaction hashes, and the verification
  steps together.

## 4. Reconcile

For each material line:

1. Find the underlying transaction by hash or by amount/recipient/time.
2. Confirm the token and chain (USDC is not all spend; native value differs).
3. Check the merchant label against the invoice or merchant records.
4. Look for duplicate charges, test transactions, and refunds.
5. Record the evidence and any exception.

A label is a hint. If the label and the invoice disagree, the transaction wins
for the facts and the invoice wins for the description of intent.

## 5. Present it

- Summarize totals by service/recipient and note the period and chain.
- Separate x402 spend from other transfers.
- Flag unattributed or partial items explicitly.
- Include the signed report and anchor links for verification.
- State limitations: reconstructed from chain data at request time, labels are
  estimates, non-x402 transfers are not spend by default.

## 6. Prevent the next surprise

- Set spending caps and allowlists at the client, not only in a dashboard.
- Alert on new recipients and concentration.
- Re-run the ledger after incidents; do not rely on a stale snapshot.
- Pair the audit with per-payment screens for future sends.

## Common failure modes

- Querying the wrong chain or address.
- Inclusive/exclusive date boundaries double-counting or dropping a transfer.
- Missing payments made through a smart-account wrapper; compare totals with the
  wallet's own history.
- Resubmitting a failed report job and paying twice.
- Using a report as proof of intent rather than evidence of movement.

## Where this fits

See [Track x402 spending](/track-x402-spending/) for the summary endpoint and
[Generate a signed expense report](/agent-expense-report/) for the report. The
[audit-agent-spending skill](https://github.com/hypeprinter007-stack/anchor-agent-skills/tree/main/skills/audit-agent-spending)
encodes the workflow.

## Markdown version

[Raw guide](https://raw.githubusercontent.com/hypeprinter007-stack/anchor-x402/main/docs/guides/audit-an-agents-usdc-spending/index.md)

---

[All task pages](/tasks/) · [llms.txt](/llms.txt)
