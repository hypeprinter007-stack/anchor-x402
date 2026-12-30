---
layout: page
title: "Decode an EVM or Solana transaction"
description: "Get a structured read of a Base, Ethereum, or Solana transaction: status, participants, value, gas, calldata, and program calls. $0.001."
permalink: /decode-evm-transaction/
---

# Decode an EVM or Solana transaction

> **The question:** "What actually happened in this transaction?"

`/v1/decode/tx` returns a structured read of a transaction by hash (or Solana
signature): whether it succeeded, the block, who sent it and to whom, how much
of the chain's own coin (ETH or SOL) moved, the fee, and the raw call data (the
encoded instructions sent to a contract) or, on Solana, the programs it called.
It is for reading a transaction you already have a hash for, not for finding
transactions.

> **What you need:** a wallet with a little USDC on Base (this call costs a tenth of a cent)
> and its private key available to your code as `BASE_PRIVATE_KEY`. The API uses
> x402, a standard for paying per request: your first request gets a `402 Payment
> Required` reply with the price, and the x402 client library signs the USDC
> payment and retries for you. [How x402 payments work](/guides/pay-x402-api-node/).

## Use this when

- You see a hash or signature and need to understand the movement and call.
- You are reconciling a charge and need the decoded transfer or call.
- You want to distinguish a token transfer from a native value transfer.

## What it does not answer

- It does not tell you whether a decoded transfer was legitimate or beneficial.
- It does not index a wallet or return all transactions.
- It does not simulate the transaction. Decoding is not simulation.
- It returns raw calldata, not a decoded function call. To turn calldata into
  a function name and arguments, use `/v1/decode/calldata`.

## The call

`POST /v1/decode/tx`

```json
{ "chain": "base", "tx_hash": "0xtransaction-hash" }
```

`chain` is `base`, `ethereum`, or `solana`. EVM hashes are `0x`-prefixed 32-byte
hex; Solana uses a base58 transaction signature. Do not infer the EVM network
from the hash alone.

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
            "https://api.anchor-x402.com/v1/decode/tx",
            json={"chain": "base", "tx_hash": "0xtransaction-hash"},
        )
        r.raise_for_status()
        print(r.json())

asyncio.run(main())
```

### TypeScript

`paidFetch` is the x402-wrapped `fetch` from the
[Node.js client guide](/guides/pay-x402-api-node/).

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
  "timestamp": 1798545600,
  "from_address": "0xSender",
  "to_address": "0xRecipient",
  "value_wei": "1000000000",
  "value_eth": "0.000000001",
  "gas_used": 52000,
  "status": 1,
  "native_currency": "ETH",
  "input_calldata_hex": "0x..."
}
```

On Base and Ethereum, `status` is `1` for success and `0` for failure. Solana
responses use `status: "success"` or `"failed"`, and include `slot`,
`block_time`, `fee_lamports` (lamports are SOL's smallest unit, a billionth of a
SOL), `signers` and `program_calls`.
Token transfers are not the same as native value; inspect logs or calldata for
the token movement you care about.

## Errors

- `402` — payment not settled.
- `422` — `chain` isn't `base`, `ethereum` or `solana`, or a field is missing.
- `400` — the hash or signature is malformed.
- `404` — transaction not found on that chain. You are not charged. It may be
  too new; retry briefly, then treat as not found.

## Limits

- A missing status is unknown, not success.
- Native value is not a token amount. For ERC-20 transfers, decode the
  calldata/logs or use a token-aware tool.
- Calldata is returned raw; decode it separately if you need the function call.
- Decoding does not prove the transaction had the intended effect.

## Install as an agent skill

```bash
npx skills add hypeprinter007-stack/anchor-agent-skills --skill decode-transaction
```

## Markdown version

[Raw markdown for this page](https://raw.githubusercontent.com/hypeprinter007-stack/anchor-x402/main/docs/decode-evm-transaction/index.md)

---

[All task pages](/tasks/) · [llms.txt](/llms.txt) · [API docs](https://api.anchor-x402.com/docs)
