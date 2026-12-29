---
layout: page
title: "Verifiable randomness: signed dice and range rolls"
description: "Roll signed random integers for games and simulations with a receipt you can check. $0.001. Not for secret generation or proof of unbiased entropy."
permalink: /verifiable-randomness-api/
---

# Verifiable randomness: signed dice and range rolls

> **The question:** "Give me a random result I can check later, without trusting the server's word."

`/v1/roll` returns integers from an inclusive range with a signed receipt. The
receipt includes the input hash, result hash, signature, signer, scheme, and
domain, so a third party can check that the returned values correspond to the
signed payload.

Use it for games, raffles, simulations, and deterministic picks where auditability
matters more than speed.

## Use this when

- You need a reproducible, checkable draw rather than an opaque random number.
- You want to show participants the receipt after the fact.
- The range and count are small and known before the call.

## What it does not answer

- It does not prove the server used unbiased physical randomness. A signature
  proves the result was signed by the key, not that the entropy was unbiased.
- It is not for secrets, keys, tokens, or anything that must stay private.
- It does not prevent a server from choosing inputs before signing if no
  commitment is supplied.

## The call

`POST /v1/roll`

```json
{ "low": 1, "high": 6, "count": 1 }
```

- `low`, `high` — inclusive integer bounds; `high` must be greater than or equal
  to `low`.
- `count` — how many integers to sample, 1-100.
- `commitment` — optional 32-byte hex pre-commitment from the caller, included
  in the signed payload so the server cannot change the agreed input.
- `label` — optional caller-defined tag included verbatim.

**$0.001 USDC** on Base, Solana, or Arc; JPYC on Polygon.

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
        "https://api.anchor-x402.com/v1/roll",
        json={"low": 1, "high": 6, "count": 1, "label": "dice"},
    )
    r.raise_for_status()
    print(r.json())
```

### TypeScript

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
  "range": { "low": 1, "high": 6 },
  "count": 1,
  "label": "dice",
  "result": [4],
  "input_hash": "64-hex",
  "result_hash": "64-hex",
  "signature": "0x...",
  "signer": "0xSigner...",
  "scheme": "eip191",
  "domain": "..."
}
```

Check `range`, `count`, and every integer in `result`. Preserve the full receipt
if you need to verify later. A service signature is not evidence of unbiased
entropy; verify the signature against the expected signer if you need that.

## Errors

- `402` — payment not settled.
- `400` — `high < low`, non-integer bounds, or `count` outside 1-100.

## Limits

- Use for games and simulations, not secret generation.
- Without a commitment, the server chooses the input; with one, it is bound.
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
