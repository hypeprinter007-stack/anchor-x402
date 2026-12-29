---
layout: page
title: "Track x402 spending for a Base wallet"
description: "Reconstruct and total a Base wallet's x402 spend by service, recipient, or day. $0.01, no stored state, filters for period and direction."
permalink: /track-x402-spending/
---

# Track x402 spending for a Base wallet

> **The question:** "Where did my agent's money go, and what did it add up to?"

`/v1/ledger/summary` reconstructs a Base wallet's x402 activity from on-chain
USDC transfers at request time and returns totals plus a breakdown. It is a fast
answer, not a stored ledger and not a full accounting export.

## Use this when

- You want a quick total or trend for a known wallet and period.
- You are debugging an unexpected charge and need a breakdown by service or recipient.
- You want to decide whether a full signed report is worth $0.35.

## What it answers

- Outbound x402 spend (or inbound revenue, if you ask for it) for a period.
- Totals and a breakdown grouped by service, recipient, or day.
- Filters for date range, minimum amount, and whether to include non-x402 transfers.

## What it does not answer

- It is not a full wallet ledger. Non-x402 transfers are excluded by default and
  are only included when you ask for unfiltered results, labeled as other.
- Merchant labels are reconstructions. Verify a disputed charge against the
  underlying transfer.
- It is not an accounting report. For a signed artifact, use the expense report.

## The call

`POST /v1/ledger/summary`

```json
{
  "wallet": "0xBaseWallet",
  "from": "2026-11-01T00:00:00Z",
  "to": "2026-12-01T00:00:00Z",
  "direction": "outbound",
  "group_by": "service"
}
```

Defaults: the last 30 days when no end is supplied; outbound spend when not
specified; grouping by `service`. `min_amount` filters transfers below a threshold
in USDC atomic units. `include_unfiltered: true` adds non-x402 transfers as
`other_transfer`.

**$0.01 USDC** on Base, Solana, or Arc; JPYC on Polygon.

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

payload = {"wallet": "0xBaseWallet", "direction": "outbound", "group_by": "service"}
async with x402HttpxClient(client) as http:
    r = await http.post("https://api.anchor-x402.com/v1/ledger/summary", json=payload)
    r.raise_for_status()
    print(r.json())
```

### TypeScript

```js
const res = await paidFetch("https://api.anchor-x402.com/v1/ledger/summary", {
  method: "POST",
  headers: { "content-type": "application/json" },
  body: JSON.stringify({ wallet: "0xBaseWallet", direction: "outbound", group_by: "service" }),
});
console.log(await res.json());
```

## Example response (abridged)

The exact keys can vary by endpoint version; this shows the shape.

```json
{
  "wallet": "0xBaseWallet",
  "from": "2026-11-01T00:00:00Z",
  "to": "2026-12-01T00:00:00Z",
  "direction": "outbound",
  "group_by": "service",
  "total_usdc": "12.345",
  "count": 42,
  "by_service": [
    { "service": "screen", "total_usdc": "0.11", "count": 11 },
    { "service": "anchor", "total_usdc": "0.20", "count": 2 }
  ],
  "truncated": false
}
```

Treat a `truncated` or partial result as a lower bound, not a complete total.

## Errors

- `402` — payment not settled.
- `400` — malformed wallet or period.
- Upstream or indexing failure — retry; if it persists, the result may be incomplete.

## Limits

- Reconstructed from chain data at request time, so very large periods may be slow
  or partial.
- Only x402 transfers are attributed by default; other transfers are not spend.
- A clean summary does not prove a charge was legitimate. Inspect the transaction
  for disputes.
- Base is the reconstruction target; confirm which chain/wallet you are querying.

## Install as an agent skill

```bash
npx skills add hypeprinter007-stack/anchor-agent-skills --skill audit-agent-spending
```

## Markdown version

[Raw markdown for this page](https://raw.githubusercontent.com/hypeprinter007-stack/anchor-x402/main/docs/track-x402-spending/index.md)

---

[All task pages](/tasks/) · [llms.txt](/llms.txt) · [API docs](https://api.anchor-x402.com/docs)
