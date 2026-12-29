---
layout: page
title: "Wallet risk API: balances, activity, identity, sanctions"
description: "Bundled wallet intelligence for a Base address: balances, activity, identity, and sanctions signals. $0.005. Advisory labels, not a full compliance decision."
permalink: /wallet-risk-api/
---

# Wallet risk API: balances, activity, identity, sanctions

> **The question:** "Give me a bundled picture of this wallet before I interact with it."

`/v1/intel/wallet` returns a bundled intelligence view for a wallet: balances,
activity, identity signals, and sanctions data where available. It is a broader
snapshot than a single screen, not a substitute for a payment-specific verdict.

## Use this when

- You want balances and activity alongside risk in one call.
- You are triaging a wallet before a larger relationship, not just one payment.
- You need identity/labels to build a review queue.

## What it does not answer

- It is not a payment verdict. For a specific send, screen the exact payTo with
  `/v1/screen` and apply your policy.
- It does not prove the wallet is clean, nor detect address-poisoning look-alikes.
- It does not replace transaction simulation or compliance review.
- Labels and classifications are advisory; they can be wrong or incomplete.

## The call

`POST /v1/intel/wallet`

```json
{ "wallet": "0xBaseWallet" }
```

**$0.005 USDC** on Base, Solana, or Arc; JPYC on Polygon.

### Python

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
    r = await http.post(
        "https://api.anchor-x402.com/v1/intel/wallet",
        json={"wallet": "0xBaseWallet"},
    )
    r.raise_for_status()
    print(r.json())
```

### TypeScript

```js
const res = await paidFetch("https://api.anchor-x402.com/v1/intel/wallet", {
  method: "POST",
  headers: { "content-type": "application/json" },
  body: JSON.stringify({ wallet: "0xBaseWallet" }),
});
console.log(await res.json());
```

## Example response (abridged)

Field names can vary by endpoint version; treat this as a shape, not a contract.

```json
{
  "wallet": "0xBaseWallet",
  "chain_inferred": "eip155:8453",
  "balances": [],
  "activity": [],
  "identity": {},
  "sanctions": { "match": false, "lists": [] },
  "risk_level": "low",
  "risk_score": 5,
  "recommendation": "allow",
  "notes": [],
  "partial": false
}
```

Read `recommendation` and `partial` the same way as a screen: allow only when
coverage is complete and no signal is flagged; hold otherwise.

## Errors

- `402` — payment not settled.
- `400` — malformed address or unsupported chain.
- Upstream failure — some components may be unavailable; treat partial results as incomplete.

## Limits

- Bundled and cached views may lag the live chain; confirm material balances or
  activity elsewhere.
- Non-x402 activity and labels are not spend accounting.
- A public address is public, but do not combine it with private data you should
  not disclose.
- For a payment decision, use the exact recipient and a fresh screen.

## Install as an agent skill

```bash
npx skills add hypeprinter007-stack/anchor-agent-skills --skill screen-before-pay
```

## Markdown version

[Raw markdown for this page](https://raw.githubusercontent.com/hypeprinter007-stack/anchor-x402/main/docs/wallet-risk-api/index.md)

---

[All task pages](/tasks/) · [llms.txt](/llms.txt) · [API docs](https://api.anchor-x402.com/docs)
