---
layout: page
title: "Track x402 spending for a Base wallet"
description: "Reconstruct and total a Base wallet's x402 spend by service, recipient, or day. $0.01, no stored state, filters for period and direction."
permalink: /track-x402-spending/
---

# Track x402 spending for a Base wallet

> **The question:** "Where did my agent's money go, and what did it add up to?"

`/v1/ledger/summary` looks up a Base wallet's USDC transfers on the public
blockchain at the moment you call it, picks out the ones that were x402 payments,
and returns totals plus a breakdown. It is a fast answer, not a stored ledger and
not a full accounting export.

> **What you need:** a wallet with a little USDC on Base (this call costs one
> cent) and its private key available to your code as `BASE_PRIVATE_KEY`. The API
> uses x402, a standard for paying per request: your first request gets a `402
> Payment Required` reply with the price, and the x402 client library signs the
> USDC payment and retries for you. [How x402 payments work](/guides/pay-x402-api-node/).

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
  are only included when you ask for unfiltered results, labeled
  `Other transfer`.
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

Defaults: `to` is now and `from` is 30 days before `to`; `direction` is
`outbound`; `group_by` is `service` (or `recipient`, `day`). Dates can be
`YYYY-MM-DD` or full ISO timestamps. `min_amount` drops transfers below a
threshold, in decimal USDC (for example `0.001`). `include_unfiltered: true` adds
non-x402 transfers as `Other transfer`. The wallet must be a `0x` address.

**$0.01 USDC** on Base, Solana, or Arc, or ¥2 in JPYC on Polygon.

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
    payload = {"wallet": "0xBaseWallet", "direction": "outbound", "group_by": "service"}
    async with x402HttpxClient(client) as http:
        r = await http.post("https://api.anchor-x402.com/v1/ledger/summary", json=payload)
        r.raise_for_status()
        print(r.json())

asyncio.run(main())
```

### TypeScript

`paidFetch` is the x402-wrapped `fetch` from the
[Node.js client guide](/guides/pay-x402-api-node/).

```js
const res = await paidFetch("https://api.anchor-x402.com/v1/ledger/summary", {
  method: "POST",
  headers: { "content-type": "application/json" },
  body: JSON.stringify({ wallet: "0xBaseWallet", direction: "outbound", group_by: "service" }),
});
console.log(await res.json());
```

## Example response (abridged)

```json
{
  "wallet": "0xbasewallet",
  "chain": "base",
  "range": { "from": "2026-11-01T00:00:00Z", "to": "2026-12-01T23:59:59Z" },
  "direction": "outbound",
  "totals": {
    "usdc": "0.3100",
    "tx_count": 13,
    "unique_recipients": 2,
    "identified_pct": 100.0
  },
  "groups": [
    {
      "label": "anchor-x402",
      "recipient": "0x127462e296fac1a7f5cf33ba57bb2f0fff5cd0b6",
      "service_id": "anchor-x402.com",
      "usdc": "0.2550",
      "tx_count": 12,
      "avg_call_price": "0.0212",
      "first_tx": "2026-11-03T09:12:44Z",
      "last_tx": "2026-11-29T17:40:02Z"
    }
  ],
  "daily": [{ "date": "2026-11-03", "usdc": "0.0100", "tx_count": 1 }],
  "granularity": "day",
  "registry_version": "2026-07-15",
  "spec_version": "1.0",
  "generated_at": "2026-12-02T08:00:00Z"
}
```

Amounts are USDC as decimal strings, rounded to 4 places. `identified_pct` is
the share of the total matched to a known service; payments it couldn't match
are grouped as `Unknown recipient`. With `direction: "both"`, `totals` also
carries `usdc_outbound` and `usdc_inbound`.

The result is either complete or an error. If the range has too much activity,
the call fails with `422 range_too_active` rather than returning a partial
total: narrow the dates and try again.

## Errors

- `402` — payment not settled.
- `400 invalid_wallet` — not a `0x` address.
- `400 invalid_range` — a date couldn't be parsed, or `from` is after `to`.
- `422 range_too_long` — more than 31 days. Use the
  [expense report](/agent-expense-report/) for up to 90 days.
- `422 range_too_active` — more than 25,000 transfers, or more than 1,000
  unmatched transfers to inspect, in the range. Narrow the dates.
- Upstream failure — retry later.

## Limits

- Up to 31 days per call, built from chain data at request time.
- How payments are recognised: the recipient matches anchor's registry of known
  x402 services, or the transaction calls USDC's `transferWithAuthorization`
  (the method x402 payments settle with) directly. Payments sent through a
  smart-account wallet that wraps that call may be missed.
- Only x402 transfers are attributed by default; other transfers are not spend.
- A clean summary does not prove a charge was legitimate. Inspect the transaction
  for disputes.
- Base only. Spend on Solana or other chains is not included.

## Install as an agent skill

```bash
npx skills add hypeprinter007-stack/anchor-agent-skills --skill audit-agent-spending
```

## Markdown version

[Raw markdown for this page](https://raw.githubusercontent.com/hypeprinter007-stack/anchor-x402/main/docs/track-x402-spending/index.md)

---

[All task pages](/tasks/) · [llms.txt](/llms.txt) · [API docs](https://api.anchor-x402.com/docs)
