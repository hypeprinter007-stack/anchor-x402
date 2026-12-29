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

## Use this when

- Your agent pays unknown x402 merchants or refund addresses.
- You want a machine-readable decision in the payment path, not a manual review.
- You need to distinguish a hard sanctions match from a soft risk signal.

## What the screen covers

- OFAC sanctions matching for the address.
- Address reputation signals: drainer, phishing, mixer, and money-laundering
  patterns where available.
- A risk level, numeric score, and per-signal evidence with sources.
- Whether the result was partial, meaning the reputation layer did not fully
  answer and only the sanctions floor ran.

It is a pre-flight, not a legal compliance opinion. It does not see indirect
exposure, nested services, or addresses that never touched the labels it knows.
For a defensible compliance process, pair it with your policy, monitoring, and
counsel.

## The call

`GET /v1/screen?wallet=<address>` or `POST /v1/screen` with `{"wallet": "..."}`.
**$0.005 USDC** on Base, Solana, or Arc; JPYC on Polygon.

Resolve `.eth`/`.sol` names to addresses first. Screen the exact destination you
will pay, not the buyer or a derived address. If the destination changes, discard
the verdict and re-screen.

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
    r = await http.get(
        "https://api.anchor-x402.com/v1/screen",
        params={"wallet": "0xRecipientAddress"},
    )
    r.raise_for_status()
    verdict = r.json()
print(verdict["recommendation"], verdict["risk_score"])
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

```json
{
  "wallet": "0xRecipientAddress",
  "chain_inferred": "eip155:8453",
  "sanctions_match": false,
  "sanctioned_lists": [],
  "risk_level": "low",
  "risk_score": 3,
  "recommendation": "allow",
  "signals": [],
  "checked_at": "2026-12-29T12:00:00Z",
  "partial": false
}
```

If `sanctions_match` is true, expect a signal with a source such as `treasury.gov`
and a list name. Treat that as a stop, not a warning to proceed with review.

## Decision rule

```text
block  -> do not pay; explain the match
review -> hold for a human; do not describe as safe
allow  -> no flagged match; still confirm the destination
missing/partial/error -> hold
```

Fail closed. A screen error is not an approval.

## Errors

- `402` — payment not settled.
- `400` — malformed address or unsupported chain.
- Upstream failure — no verdict; treat as blocked and retry later.

## Limits

- Address-poisoning look-alikes are not detected.
- Partial coverage is not a clean bill of health.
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
