---
layout: page
title: "Wallet risk API: balances, activity, identity, sanctions"
description: "Bundled wallet intelligence for an EVM or Solana address: balances on Base, Ethereum and Solana, activity, ENS/SNS name, and a full sanctions screen. $0.005. Advisory, not a compliance decision."
permalink: /wallet-risk-api/
---

# Wallet risk API: balances, activity, identity, sanctions

> **The question:** "Give me a bundled picture of this wallet before I interact with it."

`/v1/intel/wallet` returns a bundled view of a wallet in one call: its ETH and
USDC balances on Base and Ethereum (or SOL and USDC on Solana), whether it has
any history, its ENS or SNS name, and a full [wallet screen](/screen-wallet/).
It is a broader snapshot than a single screen, not a substitute for a
payment-specific verdict.

> **What you need:** a wallet with a little USDC on Base (this call costs half a
> cent) and its private key available to your code as `BASE_PRIVATE_KEY`. The API
> uses x402, a standard for paying per request: your first request gets a `402
> Payment Required` reply with the price, and the x402 client library signs the
> USDC payment and retries for you. [How x402 payments work](/guides/pay-x402-api-node/).

## Use this when

- You want balances and activity alongside risk in one call.
- You are triaging a wallet before a larger relationship, not just one payment.
- You want the wallet's ENS or SNS name to show a human reviewer.

## What it does not answer

- It is not a payment verdict. For a specific send, screen the exact payTo with
  `/v1/screen` and apply your policy.
- It does not prove the wallet is clean, nor detect address-poisoning look-alikes.
- It does not replace transaction simulation or compliance review.
- Labels and classifications are advisory; they can be wrong or incomplete.

## The call

`POST /v1/intel/wallet` with `{"wallet": "..."}`, or
`GET /v1/intel/wallet?wallet=<address>`.

**$0.005 USDC** on Base, Solana, or Arc, or ¥1 in JPYC on Polygon.

The address can be EVM (`0x…`) or Solana; the chain is inferred from its shape.
Results are cached for 60 seconds.

### Python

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

async def main():
    async with x402HttpxClient(client) as http:
        r = await http.post(
            "https://api.anchor-x402.com/v1/intel/wallet",
            json={"wallet": "0xWalletAddress"},
        )
        r.raise_for_status()
        print(r.json())

asyncio.run(main())
```

### TypeScript

`paidFetch` is the x402-wrapped `fetch` from the
[Node.js client guide](/guides/pay-x402-api-node/).

```js
const res = await paidFetch("https://api.anchor-x402.com/v1/intel/wallet", {
  method: "POST",
  headers: { "content-type": "application/json" },
  body: JSON.stringify({ wallet: "0xWalletAddress" }),
});
console.log(await res.json());
```

## Example response

An EVM address (`sanctions` abridged; it is the full
[screen response](/screen-wallet/#example-response)):

```json
{
  "wallet": "0xWalletAddress",
  "chain_inferred": "ethereum",
  "balances": {
    "base_eth": "0.0042",
    "eth_eth": "0",
    "base_usdc": "12.5",
    "sol": null,
    "solana_usdc": null
  },
  "activity": { "base_tx_count": 37, "has_history": true },
  "identity": { "ens_name": "example.eth", "sns_name": null },
  "sanctions": {
    "chain_inferred": "ethereum",
    "sanctions_match": false,
    "recommendation": "allow",
    "risk_score": 0,
    "partial": false,
    "...": "..."
  },
  "errors": [],
  "fetched_at": 1798545600,
  "cache_age_seconds": 0
}
```

Balances are decimal strings in whole units (ETH, USDC, SOL). A Solana address
fills `sol`, `solana_usdc` and `sns_name` and leaves the EVM fields `null`.

For a risk decision, read `sanctions.recommendation` and `sanctions.partial`
the same way as a screen. Check `errors` too: each entry names a source that
failed (for example `base_usdc` or `ens_name`), and that field is left `null`.

## Errors

- `402` — payment not settled.
- `422` — the `wallet` field is missing.
- A malformed address returns `200` with `chain_inferred: "unknown"`, empty
  balances and a `review` screen.
- If one data source fails, the call still succeeds: that field is `null` and
  the failure is listed in `errors`.

## Limits

- Results are cached for 60 seconds and may lag the live chain; confirm
  material balances or activity elsewhere.
- `base_tx_count` and `has_history` cover Base only for EVM addresses.
- Non-x402 activity and labels are not spend accounting.
- A public address is public, but do not combine it with private data you should
  not disclose.
- For a payment decision, use the exact recipient and a fresh screen.

## Markdown version

[Raw markdown for this page](https://raw.githubusercontent.com/hypeprinter007-stack/anchor-x402/main/docs/wallet-risk-api/index.md)

---

[All task pages](/tasks/) · [llms.txt](/llms.txt) · [API docs](https://api.anchor-x402.com/docs)
