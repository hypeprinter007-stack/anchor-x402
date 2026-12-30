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

> **What you need:** a wallet with a little USDC on Base (this call costs half a
> cent) and its private key available to your code as `BASE_PRIVATE_KEY`. The API
> uses x402, a standard for paying per request: your first request gets a `402
> Payment Required` reply with the price, and the x402 client library signs the
> USDC payment and retries for you. [How x402 payments work](/guides/pay-x402-api-node/).

## What it answers

- Whether the address is on the US Treasury's OFAC sanctions list (SDN).
- For EVM (`0x…`) addresses: whether reputation data from GoPlus, checked on
  Ethereum and Base, links it to drainers, phishing, mixers, money laundering or
  similar abuse.
- Whether the result is partial, meaning only the sanctions check ran.

## What it does not answer

- It does not detect address-poisoning look-alikes. A visually similar but
  different address is a separate check: confirm the full destination
  independently.
- It is not a transaction simulation. It does not see what the payment will do
  on-chain after it leaves the wallet.
- It is not a guarantee. A fresh address with no history can be clean-looking.
- For Solana addresses it checks the sanctions list only. There is no reputation
  data for Solana, so every Solana result has `partial: true`.

## The call

`GET /v1/screen?wallet=<address>` or `POST /v1/screen` with `{"wallet": "..."}`.
**$0.005 USDC** on Base, Solana, or Arc, or ¥1 in JPYC on Polygon.

Both EVM (`0x` + 40 hex) and Solana base58 addresses are accepted. There is no
chain parameter: the chain is inferred from the address shape. Resolve a name to
an address first if the agent was given `.eth` or `.sol`.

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
    wallet = "0xRecipientAddress"
    async with x402HttpxClient(client) as http:
        r = await http.get("https://api.anchor-x402.com/v1/screen", params={"wallet": wallet})
        r.raise_for_status()
        print(r.json())

asyncio.run(main())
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

A clean EVM address. Values depend on the address.

```json
{
  "wallet": "0xrecipientaddress",
  "chain_inferred": "ethereum",
  "sanctions_match": false,
  "sanctioned_lists": [],
  "risk_level": "low",
  "notes": "No sanctions or address-reputation flags across the active corpus. Enrichment is public-source only; institutions should pair with proprietary AML data.",
  "address_type": "eoa",
  "recommendation": "allow",
  "risk_score": 0,
  "signals": [],
  "labels": [],
  "corpus_version": "ofac-sdn-2026-11-02",
  "partial": false,
  "checked_at": 1798545600
}
```

`chain_inferred` is `ethereum` for any `0x` address (it covers Base too),
`solana` for a Solana address, or `unknown` if the address shape wasn't
recognised. `checked_at` is a Unix timestamp. A sanctioned address comes back
with `recommendation: "block"`, `risk_score: 100` and an `ofac_sdn` signal whose
source is `treasury.gov`.

Branch on `recommendation`, not only `risk_score`:

- `allow` — no flagged match. Still confirm the full destination.
- `review` — hold for human review; do not treat as cleared.
- `block` — stop; quote the matching signal.
- `partial: true` on an EVM address — the reputation lookup failed and only the
  sanctions check ran. Hold and retry.
- `partial: true` on a Solana address — always the case. `allow` means "not on
  the sanctions list", nothing more. Treat it as provisional and decide in your
  own policy whether that is enough.
- missing fields, `chain_inferred: "unknown"`, or an error — hold, don't pay.

## Errors

- `402` — payment not settled; the challenge is in the body.
- `422` — the `wallet` field is missing.
- An address that isn't a valid EVM or Solana shape does not error: it returns
  `200` with `chain_inferred: "unknown"`, `recommendation: "review"` and
  `partial: true`. Don't pay it.
- Upstream failure — the screen could not complete; fail closed and retry later.

## Limits

- Address-poisoning look-alikes are not detected.
- Reputation data covers EVM addresses only. Solana gets the sanctions check
  only, and is always `partial: true`.
- On an EVM address, `partial: true` means the reputation lookup was unavailable
  and only the sanctions check ran.
- Fresh addresses can have no history. A clean verdict is not proof.
- One screen is one check. Re-screen if the destination changes.

## Do it from an agent

```bash
npx skills add hypeprinter007-stack/anchor-agent-skills --skill screen-before-pay
```

The skill instructs the agent to fail closed and keeps the actual payment out of
the screening path.

## Markdown version

[Raw markdown for this page](https://raw.githubusercontent.com/hypeprinter007-stack/anchor-x402/main/docs/screen-wallet/index.md)

---

[All task pages](/tasks/) · [llms.txt](/llms.txt) · [API docs](https://api.anchor-x402.com/docs)
