---
layout: page
title: "Verifiable randomness: signed dice and range rolls"
description: "Roll random integers for games and simulations with a signed receipt that ties the result to your request. $0.001. Not for secret generation or proof of unbiased entropy."
permalink: /verifiable-randomness-api/
---

# Verifiable randomness: signed dice and range rolls

> **The question:** "Give me a random result, with a signed receipt I can show others later."

`/v1/roll` returns integers from an inclusive range with a signed receipt. The
receipt ties the result to your exact request, so a third party can check that
these numbers are what Anchor returned for that request and that nobody changed
them afterwards.

The numbers come from Anchor's server-side secure random generator. The draw
can't be reproduced, and you are trusting Anchor not to re-roll before
answering. Use it for games, raffles and simulations where a tamper-evident
record matters, not where you need trustless randomness.

> **What you need:** a wallet with a little USDC on Base (this call costs a tenth of a cent)
> and its private key available to your code as `BASE_PRIVATE_KEY`. The API uses
> x402, a standard for paying per request: your first request gets a `402 Payment
> Required` reply with the price, and the x402 client library signs the USDC
> payment and retries for you. [How x402 payments work](/guides/pay-x402-api-node/).


## Use this when

- You want a signed record of a draw rather than an unsigned random number.
- You want to show participants the receipt after the fact.
- The range and count are small and known before the call.

## What it does not answer

- It does not prove the server used unbiased physical randomness. A signature
  proves the result was signed by the key, not that the entropy was unbiased.
- It is not for secrets, keys, tokens, or anything that must stay private.
- It does not stop the signer from rolling several times and returning the one
  it likes. A commitment ties the result to your request, not to a single roll.
- It has no timestamp. Anchor the `result_hash` with `/v1/anchor` if you need to
  prove when the roll happened.

## The call

`POST /v1/roll`

```json
{ "low": 1, "high": 6, "count": 1 }
```

- `low`, `high` — inclusive integer bounds; `high` must be greater than or equal
  to `low`.
  The range can span up to 2^32 values.
- `count` — how many integers to sample, 1-100.
- `commitment` — optional 32-byte hex value from you (for example a hash of the
  game state), included in the signed input so the receipt is tied to it.
- `label` — optional tag up to 200 characters, included verbatim.

**$0.001 USDC** on Base, Solana, or Arc, or ¥0.1 in JPYC on Polygon.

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
            "https://api.anchor-x402.com/v1/roll",
            json={"low": 1, "high": 6, "count": 1, "label": "dice"},
        )
        r.raise_for_status()
        print(r.json())

asyncio.run(main())
```

### TypeScript

`paidFetch` is the x402-wrapped `fetch` from the
[Node.js client guide](/guides/pay-x402-api-node/).

```js
const res = await paidFetch("https://api.anchor-x402.com/v1/roll", {
  method: "POST",
  headers: { "content-type": "application/json" },
  body: JSON.stringify({ low: 1, high: 6, count: 1, label: "dice" }),
});
console.log(await res.json());
```

## Example response (abridged)

```json
{
  "range": [1, 6],
  "count": 1,
  "commitment": null,
  "label": "dice",
  "result": [4],
  "input_hash": "64-hex",
  "result_hash": "64-hex",
  "signature": "0x...",
  "signer": "0xSigner...",
  "scheme": "eip191",
  "domain": "anchor-x402/roll/v1"
}
```

## Check a receipt

1. `input_hash` is the SHA-256 of
   `{"commitment":…,"count":…,"label":…,"range":[low,high]}` serialised as JSON
   with sorted keys and no spaces.
2. `result_hash` is the SHA-256 of `{"input_hash":"…","result":[…]}` serialised
   the same way.
3. The signature is an EIP-191 (Ethereum `personal_sign`) signature over the
   exact text below. Recover the signer and compare it to `signer`:

```text
anchor-x402/roll/v1
input=<input_hash>
result=<result_hash>
```

A valid signature proves Anchor returned this result for this request. It is
not evidence of unbiased randomness.

## Errors

- `402` — payment not settled.
- `422` — `count` outside 1-100, non-integer bounds, or a missing field.
- `400` — `high < low`, a range wider than 2^32 values, or a malformed
  commitment.

## Limits

- Use for games and simulations, not secret generation.
- A commitment ties the receipt to your input; it does not prevent re-rolls.
- A valid signature is not a statistical fairness guarantee.
- Do not roll more than you need; each call is a paid payment.

## Install as an agent skill

```bash
npx skills add hypeprinter007-stack/anchor-agent-skills --skill generate-auditable-randomness
```

## Markdown version

[Raw markdown for this page](https://raw.githubusercontent.com/hypeprinter007-stack/anchor-x402/main/docs/verifiable-randomness-api/index.md)

---

[All task pages](/tasks/) · [llms.txt](/llms.txt) · [API docs](https://api.anchor-x402.com/docs)
