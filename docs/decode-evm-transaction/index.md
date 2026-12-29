---
layout: page
title: "Decode an EVM or Solana transaction"
description: "Get a structured read of a Base, Ethereum, or Solana transaction: status, participants, value, gas, calldata, and program calls. $0.001."
permalink: /decode-evm-transaction/
---

# Decode an EVM or Solana transaction

> **The question:** "What actually happened in this transaction?"

`/v1/decode/tx` returns a structured read of a transaction by hash (or Solana
signature): status, block, participants, native value, gas/fee, input calldata,
and program calls where available. It is for reading a transaction you already
have a hash for, not for finding transactions.

## Use this when

- You see a hash or signature and need to understand the movement and call.
- You are reconciling a charge and need the decoded transfer or call.
- You want to distinguish a token transfer from a native value transfer.

## What it does not answer

- It does not tell you whether a decoded transfer was legitimate or beneficial.
- It does not index a wallet or return all transactions.
- It does not simulate the transaction. Decoding is not simulation.
- Ambiguous calldata may return candidates instead of one guess; inspect them.

## The call

`POST /v1/decode/tx`

```json
{ "chain": "base", "tx_hash": "0xtransaction-hash" }
```

`chain` is `base`, `ethereum`, or `solana`. EVM hashes are `0x`-prefixed 32-byte
hex; Solana uses a base58 transaction signature. Do not infer the EVM network
from the hash alone.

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
        "https://api.anchor-x402.com/v1/decode/tx",
        json={"chain": "base", "tx_hash": "0xtransaction-hash"},
    )
    r.raise_for_status()
    print(r.json())
```

### TypeScript

```js
const res = await paidFetch("https://api.anchor-x402.com/v1/decode/tx", {
  method: "POST",
  headers: { "content-type": "application/json" },
  body: JSON.stringify({ chain: "base", tx_hash: "0xtransaction-hash" }),
});
console.log(await res.json());
```

## Example response (abridged)

```json
{
  "chain": "base",
  "tx_hash": "0xtransaction-hash",
  "block_number": 12345678,
  "from_address": "0xSender",
  "to_address": "0xRecipient",
  "value_wei": "1000000000",
  "status": "success",
  "native_currency": "ETH",
  "input_calldata_hex": "0x..."
}
```

Solana responses include a slot, fee in lamports, signers, and program calls.
Token transfers are not the same as native value; inspect logs or calldata for
the token movement you care about.

## Errors

- `402` — payment not settled.
- `400` — unknown chain, malformed hash/signature, or unsupported network.
- Not found — the transaction may not be indexed yet or may not exist; retry
  briefly, then treat as not found.

## Limits

- A missing status is unknown, not success.
- Native value is not a token amount. For ERC-20 transfers, decode the
  calldata/logs or use a token-aware tool.
- Ambiguous selectors may return multiple candidates; the consumer must choose.
- Decoding does not prove the transaction had the intended effect.

## Install as an agent skill

```bash
npx skills add hypeprinter007-stack/anchor-agent-skills --skill decode-transaction
```

## Markdown version

[Raw markdown for this page](https://raw.githubusercontent.com/hypeprinter007-stack/anchor-x402/main/docs/decode-evm-transaction/index.md)

---

[All task pages](/tasks/) · [llms.txt](/llms.txt) · [API docs](https://api.anchor-x402.com/docs)
