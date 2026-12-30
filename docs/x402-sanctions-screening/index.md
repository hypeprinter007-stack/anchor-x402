---
layout: page
title: "x402 sanctions screening for AI agents"
description: "Screen x402 payment recipients against OFAC sanctions and address reputation before an agent pays. $0.005, fail-closed verdicts, request and response shape, errors, limits."
permalink: /x402-sanctions-screening/
---

# x402 sanctions screening for AI agents

> **The question:** "Before my agent pays this merchant, is the recipient sanctioned?"

An autonomous agent should not be able to drain a wallet into a sanctioned address
just because the invoice was well-formed. `/v1/screen` adds an OFAC-focused
pre-flight to that moment: one $0.005 check, one verdict, before the signature
is created.

> **What you need:** a wallet with a little USDC on Base (this call costs half a
> cent) and its private key available to your code as `BASE_PRIVATE_KEY`. The API
> uses x402, a standard for paying per request: your first request gets a `402
> Payment Required` reply with the price, and the x402 client library signs the
> USDC payment and retries for you. [How x402 payments work](/guides/pay-x402-api-node/).

## Use this when

- Your agent pays unknown x402 merchants or refund addresses.
- You want a machine-readable decision in the payment path, not a manual review.
- You need to distinguish a hard sanctions match from a soft risk signal.

## What the screen covers

- OFAC sanctions matching for the address (the US Treasury's SDN list), for
  both EVM and Solana addresses.
- For EVM (`0x…`) addresses only: reputation signals from GoPlus, checked on
  Ethereum and Base, such as drainer, phishing, mixer and money-laundering links.
- A risk level, numeric score, and per-signal evidence with sources.
- Whether the result was partial, meaning only the sanctions check ran. Solana
  addresses are always partial, because there is no reputation data for them.

It is a pre-flight, not a legal compliance opinion. It does not see indirect
exposure, nested services, or addresses that never touched the labels it knows.
For a defensible compliance process, pair it with your policy, monitoring, and
counsel.

## The call

`GET /v1/screen?wallet=<address>` or `POST /v1/screen` with `{"wallet": "..."}`.
**$0.005 USDC** on Base, Solana, or Arc, or ¥1 in JPYC on Polygon.

The only input is the address; the chain is inferred from its shape. Resolve
`.eth`/`.sol` names to addresses first. Screen the exact destination you
will pay, not the buyer or a derived address. If the destination changes, discard
the verdict and re-screen.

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
            "https://api.anchor-x402.com/v1/screen",
            params={"wallet": "0xRecipientAddress"},
        )
        r.raise_for_status()
        verdict = r.json()
    print(verdict["recommendation"], verdict["risk_score"])

asyncio.run(main())
```

### TypeScript

```js
import { createWalletClient, http } from "viem";
import { privateKeyToAccount } from "viem/accounts";
import { base } from "viem/chains";
import { wrapFetchWithPaymentFromConfig } from "@x402/fetch";
import { ExactEvmScheme } from "@x402/evm";

const account = privateKeyToAccount(process.env.PRIVATE_KEY);
const walletClient = createWalletClient({ account, chain: base, transport: http() });
const paidFetch = wrapFetchWithPaymentFromConfig(fetch, {
  schemes: [{
    network: "eip155:8453",
    client: new ExactEvmScheme({
      address: account.address,
      signTypedData: (msg) => walletClient.signTypedData({ account, ...msg }),
    }),
  }],
});

const res = await paidFetch(
  "https://api.anchor-x402.com/v1/screen?wallet=0xRecipientAddress",
);
const verdict = await res.json();
console.log(verdict.recommendation, verdict.risk_score);
```

## Example response

A sanctioned address (the Lazarus Group, on the OFAC SDN list):

```json
{
  "wallet": "0x098b716b8aaf21512996dc57eb0615e2383e2f96",
  "chain_inferred": "ethereum",
  "sanctions_match": true,
  "sanctioned_lists": ["OFAC SDN", "LAZARUS GROUP", "DPRK3"],
  "risk_level": "critical",
  "notes": "Address is on the OFAC SDN list as LAZARUS GROUP (program DPRK3). DO NOT transact without a regulatory-approved exception.",
  "address_type": "eoa",
  "recommendation": "block",
  "risk_score": 100,
  "signals": [
    {"code": "ofac_sdn", "severity": "critical", "source": "treasury.gov", "detail": "OFAC SDN, LAZARUS GROUP, DPRK3"},
    {"code": "sanctioned", "severity": "critical", "source": "goplus", "detail": "On a sanctions list"},
    {"code": "stealing_attack", "severity": "critical", "source": "goplus", "detail": "Linked to token-stealing attacks"}
  ],
  "labels": [],
  "corpus_version": "ofac-sdn-2026-11-02",
  "partial": false,
  "checked_at": 1798545600
}
```

`sanctions_match` is true when the address is on the OFAC list (a signal with
source `treasury.gov`, and the list entry in `sanctioned_lists`) or when GoPlus
flags it as sanctioned (source `goplus`, and `sanctioned_lists` may be empty).
Either way, treat it as a stop, not a warning to proceed with review. A clean
address has `recommendation: "allow"`, an empty `signals` list and
`risk_score: 0`. `checked_at` is a Unix timestamp.

## Decision rule

```text
block  -> do not pay; explain the match
review -> hold for a human; do not describe as safe
allow  -> no flagged match; still confirm the destination
partial on an EVM address -> hold (reputation lookup failed)
partial on a Solana address -> sanctions-only; allow is provisional
missing/unknown chain/error -> hold
```

Fail closed. A screen error is not an approval.

## Errors

- `402` — payment not settled.
- `422` — the `wallet` field is missing.
- A malformed address returns `200` with `chain_inferred: "unknown"` and
  `recommendation: "review"`. Don't pay it.
- Upstream failure — no verdict; treat as blocked and retry later.

## Limits

- Address-poisoning look-alikes are not detected.
- Partial coverage is not a clean bill of health. Solana addresses only get the
  sanctions check.
- Sanctions lists and labels can change; re-screen before material payments.
- This is not a full AML/KYT program and not legal advice.

## Install as an agent skill

```bash
npx skills add hypeprinter007-stack/anchor-agent-skills --skill screen-before-pay
```

## Markdown version

[Raw markdown for this page](https://raw.githubusercontent.com/hypeprinter007-stack/anchor-x402/main/docs/x402-sanctions-screening/index.md)

---

[All task pages](/tasks/) · [llms.txt](/llms.txt) · [API docs](https://api.anchor-x402.com/docs)
