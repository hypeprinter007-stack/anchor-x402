---
layout: page
title: "How to screen an x402 merchant before paying"
description: "A practical pre-payment screen for x402 agents: extract the payTo, resolve names, call the screen, interpret the verdict, and fail closed."
permalink: /guides/screen-an-x402-merchant-before-paying/
---

# How to screen an x402 merchant before paying

An x402 invoice can look valid and still point somewhere you do not want to send
money. This guide is the pre-flight sequence an agent should run before it
signs a payment: find the exact destination, resolve it, screen it, interpret the
verdict, and only then authorize.

The screening call is `/v1/screen` at **$0.005**. The goal is a decision in code,
not a dashboard glance.

## 1. Discover the exact payment

Start from the x402 payment requirements, not the merchant name:

- The `payTo` address (or the name you must resolve first).
- The chain and token (USDC on Base/Solana/Arc, or JPYC on Polygon).
- The amount and any fee/escrow instructions.
- The invoice ID or reference, for logging.

If the merchant gives a `.eth`/`.sol` name, resolve it before screening. A name
can point to different addresses over time; screen the address you will actually
pay.

## 2. Resolve and normalize

- ENS `.eth` or SNS `.sol` to chain-specific addresses.
- Keep the original string for the audit trail.
- Confirm the chain. A 0x address may exist on multiple chains; the payment
  chain is part of the request.

## 3. Screen the exact destination

Use `/v1/screen` with the exact payTo and chain:

- `GET /v1/screen?wallet=<address>`
- `POST /v1/screen` with `{"wallet": "<address>"}`
- **$0.005 USDC** on Base, Solana, or Arc; JPYC on Polygon.

Example:

```python
import os
from eth_account import Account
from x402.client import x402Client
from x402.http.clients.httpx import x402HttpxClient
from x402.mechanisms.evm.exact.client import ExactEvmScheme
from x402.mechanisms.evm.signers import EthAccountSigner

client = x402Client()
client.register("eip155:8453", ExactEvmScheme(
    EthAccountSigner(Account.from_key(os.environ["BASE_PRIVATE_KEY"]))
))

async with x402HttpxClient(client) as http:
    r = await http.get(
        "https://api.anchor-x402.com/v1/screen",
        params={"wallet": pay_to},
    )
    r.raise_for_status()
    verdict = r.json()
```

If your agent already has an x402 client, reuse it so the fee is paid by the same
wallet and the request is reproducible. Do not screen with a different wallet than
the one that will pay unless that is intentional.

## 4. Interpret the verdict

The response includes `recommendation` (`allow`, `review`, `block`), `risk_score`,
`risk_level`, sanctions data, signals, and `partial`.

Apply a policy before the payment:

```text
block  -> stop; log the matching signal and source
review -> hold for a human; do not describe as safe
allow  -> proceed only after the exact destination is confirmed
error/missing/partial -> stop or retry with fail-closed semantics
```

Do not convert `allow` into "nothing can go wrong". A clean screen means no
flagged match in the data available.

## 5. Fail closed and record

- On a timeout or 5xx, do not treat the screen as an approval. Retry with backoff;
  if it still fails, hold.
- On a partial result, hold. Partial means coverage was incomplete, not clean.
- Log: invoice id, merchant, payTo, chain, amount, screen verdict, score, signals,
  timestamp, and the receipt/anchors if available.
- Re-screen if the destination, amount tier, or chain changes materially.

## 6. What not to do

- Do not screen a refund account and then pay the original merchant without
  checking the actual payTo.
- Do not assume a name resolution is the same as the address your agent was
  configured with.
- Do not treat a low score as proof that a payment is safe.
- Do not use the screen as a substitute for transaction simulation when the
  contract logic matters.

## Quick checklist

```text
[ ] exact payTo extracted
[ ] name resolved to a chain-specific address
[ ] chain and token confirmed
[ ] /v1/screen called with the exact payTo
[ ] recommendation and partial read
[ ] policy applied before signing
[ ] audit log written
[ ] retry/refund path known if the screen fails
```

## Where this fits

For a reusable agent behavior, use the
[screen-before-pay skill](https://skills.sh/hypeprinter007-stack/anchor-agent-skills/screen-before-pay).
For a bundled wallet snapshot first, see [Wallet risk](/wallet-risk-api/).

## Markdown version

[Raw guide](https://raw.githubusercontent.com/hypeprinter007-stack/anchor-x402/main/docs/guides/screen-an-x402-merchant-before-paying/index.md)

---

[All task pages](/tasks/) · [llms.txt](/llms.txt)
