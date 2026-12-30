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

> **What you need:** a wallet with a little USDC on Base and its private key
> available to your code as `BASE_PRIVATE_KEY`. x402 is a standard for paying
> per request: a paid API answers your first request with `402 Payment Required`
> and a description of the payment it wants, and an x402 client library signs the
> USDC payment and retries. [How x402 payments work](/guides/pay-x402-api-node/).

## 1. Discover the exact payment

Start from the x402 payment requirements (the `402` reply), not the merchant
name:

- The `payTo` address: the wallet the money will actually go to (or a name you
  must resolve first).
- The chain and token (USDC on Base/Solana/Arc, or JPYC on Polygon).
- The amount and any fee/escrow instructions.
- The invoice ID or reference, for logging.

If the merchant gives a `.eth`/`.sol` name, resolve it before screening. A name
can point to different addresses over time; screen the address you will actually
pay.

## 2. Resolve and normalize

- ENS `.eth` or SNS `.sol` to chain-specific addresses.
- Keep the original string for the audit trail.
- Confirm the chain you are paying on. A `0x` address is the same on every EVM
  chain, so check that the payment's network is the one you expect. The screen
  itself takes only the address: it checks the OFAC list, and for `0x`
  addresses checks reputation on Ethereum and Base.

## 3. Screen the exact destination

Use `/v1/screen` with the exact payTo address:

- `GET /v1/screen?wallet=<address>`
- `POST /v1/screen` with `{"wallet": "<address>"}`
- **$0.005 USDC** on Base, Solana, or Arc, or ¥1 in JPYC on Polygon.

Example:

```python
import asyncio, os
from eth_account import Account
from x402.client import x402Client
from x402.http.clients.httpx import x402HttpxClient
from x402.mechanisms.evm.exact.client import ExactEvmScheme
from x402.mechanisms.evm.signers import EthAccountSigner

client = x402Client()
client.register("eip155:8453", ExactEvmScheme(
    EthAccountSigner(Account.from_key(os.environ["BASE_PRIVATE_KEY"]))
))

async def screen(pay_to: str) -> dict:
    async with x402HttpxClient(client) as http:
        r = await http.get(
            "https://api.anchor-x402.com/v1/screen",
            params={"wallet": pay_to},
        )
        r.raise_for_status()
        return r.json()

verdict = asyncio.run(screen("0xMerchantPayTo"))
```

If your agent already has an x402 client, reuse it for the screen.

## 4. Interpret the verdict

The response includes `recommendation` (`allow`, `review`, `block`), `risk_score`,
`risk_level`, sanctions data, signals, and `partial`.

Apply a policy before the payment:

```text
block  -> stop; log the matching signal and source
review -> hold for a human; do not describe as safe
allow  -> proceed only after the exact destination is confirmed
partial on a 0x address -> hold; reputation lookup failed, retry later
partial on a Solana address -> sanctions-only; treat allow as provisional
error/missing/unknown chain -> stop or retry with fail-closed semantics
```

Do not convert `allow` into "nothing can go wrong". A clean screen means no
flagged match in the data available.

## 5. Fail closed and record

- On a timeout or 5xx, do not treat the screen as an approval. Retry with backoff;
  if it still fails, hold.
- On a partial result for a `0x` address, hold: the reputation lookup failed.
  Solana addresses are always partial (sanctions check only), so decide in your
  policy whether that is enough for the amount.
- Log: invoice id, merchant, payTo, chain, amount, screen verdict, score, signals,
  timestamp, and the receipt/anchors if available.
- Re-screen if the destination changes.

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
[ ] name resolved to an address
[ ] chain and token confirmed
[ ] /v1/screen called with the exact payTo
[ ] recommendation and partial read
[ ] policy applied before signing
[ ] audit log written
[ ] hold path known if the screen fails or times out
```

## Where this fits

For a reusable agent behavior, use the
[screen-before-pay skill](https://github.com/hypeprinter007-stack/anchor-agent-skills/tree/main/skills/screen-before-pay).
For a bundled wallet snapshot first, see [Wallet risk](/wallet-risk-api/).

## Markdown version

[Raw guide](https://raw.githubusercontent.com/hypeprinter007-stack/anchor-x402/main/docs/guides/screen-an-x402-merchant-before-paying/index.md)

---

[All task pages](/tasks/) · [llms.txt](/llms.txt)
