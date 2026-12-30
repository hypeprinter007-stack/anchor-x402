---
layout: page
title: "Anchor task pages"
description: "Task-oriented pages for Anchor x402 services: screen wallets, audit spending, generate expense reports, anchor proofs, verify decisions, decode transactions, roll randomness, and resolve names."
permalink: /tasks/
---

# Anchor task pages

Pick the page that matches the question your agent is trying to answer. Each
page includes the exact endpoint and price, working examples, an example
response, errors, limits, and a link to the matching installable skill.

## Screen before paying

- [Screen a wallet before sending USDC](/screen-wallet/) — `/v1/screen`, $0.005.
- [x402 sanctions screening](/x402-sanctions-screening/) — OFAC-focused use of `/v1/screen`.
- [Wallet risk API](/wallet-risk-api/) — `/v1/intel/wallet`, $0.005.

## Money movement and spending

- [Track x402 spending](/track-x402-spending/) — `/v1/ledger/summary`, $0.01.
- [Generate a signed expense report](/agent-expense-report/) — `/v1/ledger/report`, $0.35, async.
- [Agent spending dashboard](/spend-dashboard/) — free sample + open-source local version, with `audit-my-spending`.
- [Dashboard guide](/spend-dashboard-guide/) — real summary/CSV formats, 31-day cap, range_too_active, report caveats.

## Proof and verification

- [Prove a file existed](/proof-of-existence-api/) — `/v1/anchor`, $0.005.
- [Verify an agent decision receipt](/verify-ai-agent-decisions/) — `/v1/attest/verify`, free.
- [Decode a transaction](/decode-evm-transaction/) — `/v1/decode/tx`, $0.001.

## Randomness and names

- [Verifiable randomness](/verifiable-randomness-api/) — `/v1/roll`, $0.001.
- [Resolve ENS/SNS names](/ens-resolution-api/) — `/v1/resolve/name`, $0.001.

## Guides

- [How to screen an x402 merchant before paying](/guides/screen-an-x402-merchant-before-paying/)
- [How to audit an agent's USDC spending](/guides/audit-an-agents-usdc-spending/)
- [How to prove an agent decision at a specific time](/guides/prove-an-agent-decision-at-a-specific-time/)
- [How to verify an AI-generated document independently](/guides/verify-an-ai-generated-document/)
- [How to reconcile Coinbase Agentic Wallet expenses](/guides/reconcile-coinbase-agentic-wallet-expenses/)

## More

- [All endpoints](https://api.anchor-x402.com/openapi.json) · [llms.txt](/llms.txt) · [Trust](/trust/)
