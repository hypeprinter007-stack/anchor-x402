---
layout: page
title: "Resolve ENS and Solana names to addresses"
description: "Resolve .eth and .sol names to chain-specific addresses for $0.001, with TTL hints and unsupported-TLD notices."
permalink: /ens-resolution-api/
---

# Resolve ENS and Solana names to addresses

> **The question:** "What address does this name actually control, and on which chain?"

`/v1/resolve/name` maps an ENS `.eth` name or a Bonfida/SNS `.sol` name to the
addresses it resolves to, with a TTL hint. Use it before screening or paying when
the agent was given a human-readable name rather than a public key.

> **What you need:** a wallet with a little USDC on Base (this call costs a tenth of a cent)
> and its private key available to your code as `BASE_PRIVATE_KEY`. The API uses
> x402, a standard for paying per request: your first request gets a `402 Payment
> Required` reply with the price, and the x402 client library signs the USDC
> payment and retries for you. [How x402 payments work](/guides/pay-x402-api-node/).

## Use this when

- An agent has `name.eth` or `name.sol` and needs a payout address.
- You are building an address book or onboarding flow.
- You need to know whether the name resolved and which registry answered.

## What it does not answer

- It does not decide whether the address is safe to pay. Resolve first, then
  screen the exact address.
- It supports `.eth` and `.sol`; other TLDs are unsupported, not guessed.
- It does not prove the name is the intended recipient. Look-alike spelling and
  ambiguity are your problem to catch.

## The call

`GET /v1/resolve/name?name=<name>` or `POST /v1/resolve/name` with
`{"name": "<name>"}`.

**$0.001 USDC** on Base, Solana, or Arc, or ¥0.1 in JPYC on Polygon.

Responses include the input name, resolved addresses with chain and
`ttl_hint_seconds`, `resolved_at`, `registry_used` (`ENS`, `SNS`, or null), and
`supported_tlds`. A name that does not resolve still returns HTTP 200 with an
empty address list and an explanatory `notes` field — treat that as failure, not
success.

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
        r = await http.get(
            "https://api.anchor-x402.com/v1/resolve/name",
            params={"name": "example.eth"},
        )
        r.raise_for_status()
        print(r.json())

asyncio.run(main())
```

### TypeScript

`paidFetch` is the x402-wrapped `fetch` from the
[Node.js client guide](/guides/pay-x402-api-node/).

```js
const res = await paidFetch(
  "https://api.anchor-x402.com/v1/resolve/name?name=example.eth",
);
console.log(await res.json());
```

## Example response (abridged)

```json
{
  "name": "example.eth",
  "addresses": [
    { "chain": "ethereum", "address": "0xRecipient", "ttl_hint_seconds": 3600 }
  ],
  "resolved_at": 1798545600,
  "registry_used": "ENS",
  "supported_tlds": [".eth", ".sol"],
  "notes": null
}
```

`chain` is `ethereum` for `.eth` names (the address from the name's Ethereum
mainnet record) and `solana` for `.sol` names. `notes` is `null` on success and
a sentence explaining the problem otherwise.

## Errors and edge cases

- `402` — payment not settled.
- Unsupported TLD — null `registry_used` and explanatory `notes`, not a guess.
- Empty `addresses` — the name did not resolve; do not fall back to a derived address.
- Ambiguous or look-alike names — resolve the exact string and confirm with the
  recipient before paying.

## Limits

- Only ENS and Bonfida/SNS are supported.
- A result can change; honor the TTL hint and re-resolve before material payments.
- Resolution does not imply the name is trustworthy or the address is safe.
- Ethereum and Base are different chains; do not silently map one to the other.

## Install as an agent skill

```bash
npx skills add hypeprinter007-stack/anchor-agent-skills --skill resolve-wallet-name
```

## Markdown version

[Raw markdown for this page](https://raw.githubusercontent.com/hypeprinter007-stack/anchor-x402/main/docs/ens-resolution-api/index.md)

---

[All task pages](/tasks/) · [llms.txt](/llms.txt) · [API docs](https://api.anchor-x402.com/docs)
