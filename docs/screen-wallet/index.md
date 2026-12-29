---
layout: page
title: "Screen a wallet before paying USDC"
description: "Pay-per-call wallet screening for x402 agents: OFAC sanctions plus drainer, phishing and mixer reputation. $0.005 on Base, Solana or Arc. Request, example response, errors and limits."
permalink: /screen-wallet/
---

# Screen a wallet before sending USDC

> **The question an agent is actually asking:** "Is this address safe to pay?"

Use `/v1/screen` when your agent is about to send USDC, pay an x402 invoice,
refund a customer, or transfer to a wallet it did not create. The call returns
one verdict to branch on: `allow`, `review`, or `block`, with a 0-100 risk score
and the evidence behind it.

## What it answers

- Whether the address matches an OFAC-sanctioned entry.
- Whether reputation signals suggest a drainer, phishing, mixer, or money-laundering pattern.
- How confident the result is, and whether coverage was partial.

## What it does not answer

- It does not detect address-poisoning look-alikes. A visually similar but
  different address is a separate check: confirm the full destination
  independently.
- It is not a transaction simulation. It does not see what the payment will do
  on-chain after it leaves the wallet.
- It is not a guarantee. A fresh address with no history can be clean-looking.

## The call

`GET /v1/screen?wallet=<address>` or `POST /v1/screen` with `{"wallet": "..."}`.
**$0.005 USDC** on Base, Solana, or Arc; the Polygon rail accepts JPYC.

Both EVM (`0x` + 40 hex) and Solana base58 addresses are accepted. Resolve a
name to an address first if the agent was given `.eth` or `.sol`.

### Python

```python
import os, httpx
from eth_account import Account
from x402.client import x402Client
from x402.http.clients.httpx import x402HttpxClient
from x402.mechanisms.evm.exact.client import ExactEvmScheme
from x402.mechanisms.evm.signers import EthAccountSigner

client = x402Client()
client.register("eip155:8453", ExactEvmScheme(
    EthAccountSigner(Account.from_key(os.environ["BASE_PRIVATE_KEY"]))
))

wallet = "0xRecipientAddress"
async with x402HttpxClient(client) as http:
    r = await http.get("https://api.anchor-x402.com/v1/screen", params={"wallet": wallet})
    r.raise_for_status()
    print(r.json())
```

A plain `httpx` call without an x402 transport will receive a `402` challenge,
not a verdict. The x402 client settles the $0.005 and retries.

### TypeScript

```js
import { createWalletClient, http } from "viem";
import { privateKeyToAccount } from "viem/accounts";
import { base } from "viem/chains";
import { wrapFetchWithPaymentFromConfig } from "@x402/fetch";
import { ExactEvmScheme } from "@x402/evm";

const account = privateKeyToAccount(process.env.PRIVATE_KEY);
const walletClient = createWalletClient({ account, chain: base, transport: http() });
const signer = {
  address: account.address,
  signTypedData: (msg) => walletClient.signTypedData({ account, ...msg }),
};
const paidFetch = wrapFetchWithPaymentFromConfig(fetch, {
  schemes: [{ network: "eip155:8453", client: new ExactEvmScheme(signer) }],
});

const wallet = "0xRecipientAddress";
const res = await paidFetch(
  `https://api.anchor-x402.com/v1/screen?wallet=${encodeURIComponent(wallet)}`,
);
console.log(res.status, await res.json());
```

See the full [Node.js client](/guides/pay-x402-api-node/) for challenge parsing
and troubleshooting.

## Example response

Shape; values depend on the address.

```json
{
  "wallet": "0xRecipientAddress",
  "chain_inferred": "eip155:8453",
  "sanctions_match": false,
  "sanctioned_lists": [],
  "risk_level": "low",
  "risk_score": 3,
  "address_type": "eoa",
  "recommendation": "allow",
  "signals": [],
  "notes": [],
  "checked_at": "2026-12-29T12:00:00Z",
  "partial": false
}
```

Branch on `recommendation`, not only `risk_score`:

- `allow` — no flagged match. Still confirm the full destination.
- `review` — hold for human review; do not treat as cleared.
- `block` — stop; quote the matching signal.
- missing fields or `partial: true` — treat as held, not clean.

## Errors

- `402` — payment not settled; the challenge is in the body.
- `400` — missing or malformed address, or an unsupported chain.
- Upstream failure — the screen could not complete; fail closed and retry later.

## Limits

- Address-poisoning look-alikes are not detected.
- A `partial: true` result means the reputation layer was unavailable; only the
  sanctions floor ran.
- Fresh addresses can have no history. A clean verdict is not proof.
- One screen is one check. Re-screen if the destination or chain changes.

## Do it from an agent

```bash
npx skills add hypeprinter007-stack/anchor-agent-skills --skill screen-before-pay
```

The skill enforces the fail-closed rules and keeps the actual payment out of the
screening path.

## Markdown version

[Raw markdown for this page](https://raw.githubusercontent.com/hypeprinter007-stack/anchor-x402/main/docs/screen-wallet/index.md)

---

[All task pages](/tasks/) · [llms.txt](/llms.txt) · [API docs](https://api.anchor-x402.com/docs)
