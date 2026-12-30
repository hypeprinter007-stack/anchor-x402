---
layout: page
title: "Prove a file or output existed with an on-chain timestamp"
description: "Anchor a SHA-256 digest to Base and Solana for $0.005, then verify it independently. Public, immutable, and independent of Anchor."
permalink: /proof-of-existence-api/
---

# Prove a file or output existed with an on-chain timestamp

> **The question:** "Prove this exact file or model output existed at this time, without uploading it."

`/v1/anchor` records a digest of your file on Base mainnet and Solana mainnet in
parallel and returns both transaction hashes. A digest (a SHA-256 hash) is a
short fingerprint of the file: anyone holding the same file gets the same
fingerprint, but the fingerprint doesn't reveal the file. Anyone can read the
chains and check the digest independently, with no contact with Anchor.

> **What you need:** a wallet with a little USDC on Base (this call costs half a
> cent) and its private key available to your code as `BASE_PRIVATE_KEY`. The API
> uses x402, a standard for paying per request: your first request gets a `402
> Payment Required` reply with the price, and the x402 client library signs the
> USDC payment and retries for you. [How x402 payments work](/guides/pay-x402-api-node/).

## Use this when

- You need proof that a specific document, model output, or record existed by a
  certain time.
- You want evidence that survives the service being gone, changed, or disputed.
- You can publish the digest (the file itself need not be published).

## What it does not answer

- It proves existence at the anchored time, not authorship, truth, or that the
  file was not created earlier and backdated.
- It does not prove the content still matches unless you keep the original and
  recompute the same digest.
- It is public. Anyone with the digest can see that it was anchored; predictable
  documents can be identified by their hash. Do not anchor secrets.

## The call

`POST /v1/anchor` with either a precomputed digest or arbitrary JSON:

```json
{ "hash": "64-lowercase-hex-characters-no-0x" }
```

or

```json
{ "data": { "anything": "JSON" }, "note": "optional 200-char note" }
```

Send exactly one of `hash` or `data`. For `hash`, you supply the digest: 64 hex
characters, no `0x` prefix. For `data`, Anchor serialises the JSON with sorted
keys and compact separators (Python's `json.dumps(data, sort_keys=True,
separators=(",", ":"))`, which escapes non-ASCII characters as `\uXXXX`) and
hashes that. If you will verify from another language, hash the file yourself and
send `hash`. The `note` is returned to you but not written on-chain.

**$0.005 USDC** on Base, Solana, or Arc; the Polygon rail accepts JPYC at ¥1 per
anchor.

### Python

```python
import asyncio, hashlib, os
from eth_account import Account
from x402.client import x402Client
from x402.http.clients.httpx import x402HttpxClient
from x402.mechanisms.evm.exact.client import ExactEvmScheme
from x402.mechanisms.evm.signers import EthAccountSigner

digest = hashlib.sha256(b"exact original bytes").hexdigest()

client = x402Client()
client.register("eip155:8453", ExactEvmScheme(
    EthAccountSigner(Account.from_key(os.environ["BASE_PRIVATE_KEY"]))
))

async def main():
    async with x402HttpxClient(client) as http:
        r = await http.post("https://api.anchor-x402.com/v1/anchor", json={"hash": digest})
        r.raise_for_status()
        print(r.json())

asyncio.run(main())
```

### TypeScript

Using the `paidFetch` from the [Node.js guide](/guides/pay-x402-api-node/):

```js
const digest = "64-lowercase-hex-characters-no-0x";
const res = await paidFetch("https://api.anchor-x402.com/v1/anchor", {
  method: "POST",
  headers: { "content-type": "application/json" },
  body: JSON.stringify({ hash: digest }),
});
console.log(await res.json());
```

## Example response

```json
{
  "merkle_root": "64-hex-characters",
  "base": { "tx": "0x...", "explorer_url": "https://basescan.org/tx/0x..." },
  "solana": { "tx": "...", "explorer_url": "https://solscan.io/tx/..." },
  "anchored_at": 1798545600,
  "note": null
}
```

When you send `hash`, `merkle_root` is that same digest. `anchored_at` is a Unix
timestamp. `solana` is `null` if the Solana write failed; the Base anchor still
stands on its own.

## Verify independently

1. Keep the exact original bytes and recompute SHA-256.
2. Read the Base transaction input and the Solana memo/anchor for the digest.
3. Compare the digest and, if relevant, the Merkle root.
4. Confirm each chain's inclusion/confirmation separately.

A missing receipt is not confirmation. If only one chain reports, say so.

## Errors

- `402` — payment not settled.
- `422` — `hash` isn't 64 hex characters, or you sent both or neither of
  `hash` and `data`.
- Upstream anchoring failure — retry; check whether one chain landed before
  resubmitting to avoid a duplicate.

## Limits

- Existence at anchor time, not creation time or authorship.
- The commitment is public; secrets should not be anchored directly.
- Anchoring on two independent chains (Base and Solana) means a forger would have
  to rewrite both histories, but it does not make the underlying data true.
- Use `/v1/attest` when you also need a signed decision over input/output hashes.

## Install as an agent skill

```bash
npx skills add hypeprinter007-stack/anchor-agent-skills --skill prove-document-existence
```

## Markdown version

[Raw markdown for this page](https://raw.githubusercontent.com/hypeprinter007-stack/anchor-x402/main/docs/proof-of-existence-api/index.md)

---

[All task pages](/tasks/) · [llms.txt](/llms.txt) · [API docs](https://api.anchor-x402.com/docs)
