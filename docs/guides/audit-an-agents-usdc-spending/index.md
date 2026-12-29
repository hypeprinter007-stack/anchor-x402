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

## 1. Define the scope

- Wallet: the agent's address (and chain, usually Base).
- Period: start and end in UTC. Be explicit about inclusive/exclusive bounds.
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
- `truncated`/partial flags: a partial result is a lower bound, not a total.

## 3. Get the signed report

`POST /v1/ledger/report` with the same scope plus `format` (`markdown`, `csv`, or
`both`) and `group_by`. It returns a job id and status URL. Poll the status URL;
on completion, retrieve the signed report and anchor metadata.

Practical tips:

- Save the job id and the exact request; reproducibility starts there.
- Poll with backoff; do not resubmit the paid request while a job is pending.
- If a job fails, check for refund/partial-payment fields and verify the wallet
  balance before assuming a refund.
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
- Treating `truncated` data as complete.
- Resubmitting a failed report job and paying twice.
- Using a report as proof of intent rather than evidence of movement.

## Where this fits

See [Track x402 spending](/track-x402-spending/) for the summary endpoint and
[Generate a signed expense report](/agent-expense-report/) for the report. The
[audit-agent-spending skill](https://skills.sh/hypeprinter007-stack/anchor-agent-skills/audit-agent-spending)
encodes the workflow.

## Markdown version

[Raw guide](https://raw.githubusercontent.com/hypeprinter007-stack/anchor-x402/main/docs/guides/audit-an-agents-usdc-spending/index.md)

---

[All task pages](/tasks/) · [llms.txt](/llms.txt)
