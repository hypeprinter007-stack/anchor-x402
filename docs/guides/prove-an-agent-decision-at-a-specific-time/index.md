---
layout: page
title: "How to prove an AI agent made a decision at a specific time"
description: "Create and verify a signed Anchor attestation over input/output hashes and a decision, then prove the Base anchor independently."
permalink: /guides/prove-an-agent-decision-at-a-specific-time/
---

# How to prove an AI agent made a decision at a specific time

A log entry is a claim. An attestation is a signed, anchored claim. This guide
shows how an agent should record a decision, and how a third party should check
that it happened at a specific time.

The two endpoints are different jobs:

- `/v1/attest` ($0.01) creates a signed receipt over input/output hashes and a
  decision, anchored to Base and Solana.
- `/v1/attest/verify` (free) checks an existing receipt and its anchor.

A hash here is a SHA-256 fingerprint: the same file always gives the same
64-character hex string, and the string doesn't reveal the file. A signature
proves which key approved the record. Anchoring writes a fingerprint of the
record into a public blockchain transaction, which fixes the time it existed.

> **What you need:** a wallet with a little USDC on Base and its private key
> available to your code as `BASE_PRIVATE_KEY`. The API uses x402: your first
> request gets a `402 Payment Required` reply with the price, and the x402 client
> library signs the USDC payment and retries for you.
> [How x402 payments work](/guides/pay-x402-api-node/).

## 1. Capture the decision payload before signing

Record exactly what will be signed:

- `input_hash` — SHA-256 of the exact input (or a stable identifier with a
  documented hashing rule).
- `output_hash` — SHA-256 of the exact model output or decision payload.
- `decision` — the exact string the decision used (`approve`, `block`, etc.), up
  to 64 characters.
- `scheme` and `signature` — your signature over the record, `eip191` for an
  Ethereum key or `ed25519` for a Solana key (with `signer_pubkey`).

The signature covers these exact bytes (UTF-8, `\n` line breaks, no trailing
newline):

```text
anchor-x402/attest/v1
input=<input_hash>
output=<output_hash>
decision=<decision>
```

Do not sign a paraphrased decision. If the wording changes, the hashes change and
the receipt no longer covers the decision you are defending.

## 2. Create the attestation

`POST /v1/attest` with the hashes, the decision, and your signature. Anchor
checks the signature, then anchors the Merkle root (a combined fingerprint of
the three fields) on Base and Solana.

The response includes `merkle_root`, the recovered `signer`, `signed_at`, and
the Base and Solana transactions. It does not echo your signature, so keep it
together with the response: you need the hashes, decision, scheme, signature and
`base.tx` to verify later.

**$0.01 USDC** on Base, Solana, or Arc, or ¥2 in JPYC on Polygon.

If you leave out `scheme` and `signature`, Anchor's treasury key signs instead
(`signed_by: "treasury"`). That is convenient for agents without a key, but the
treasury signature isn't returned yet, so such a receipt can't be re-checked
with `/v1/attest/verify`. Sign it yourself if a third party needs to verify it.

```python
import asyncio, hashlib, os
from eth_account import Account
from eth_account.messages import encode_defunct
from x402.client import x402Client
from x402.http.clients.httpx import x402HttpxClient
from x402.mechanisms.evm.exact.client import ExactEvmScheme
from x402.mechanisms.evm.signers import EthAccountSigner

account = Account.from_key(os.environ["BASE_PRIVATE_KEY"])
client = x402Client()
client.register("eip155:8453", ExactEvmScheme(EthAccountSigner(account)))

input_hash = hashlib.sha256(b"exact input bytes").hexdigest()
output_hash = hashlib.sha256(b"exact output bytes").hexdigest()
decision = "approve"
message = f"anchor-x402/attest/v1\ninput={input_hash}\noutput={output_hash}\ndecision={decision}"
signature = "0x" + account.sign_message(encode_defunct(text=message)).signature.hex().removeprefix("0x")

async def main():
    record = {"input_hash": input_hash, "output_hash": output_hash,
              "decision": decision, "scheme": "eip191", "signature": signature}
    async with x402HttpxClient(client) as http:
        r = await http.post("https://api.anchor-x402.com/v1/attest", json=record)
        r.raise_for_status()
        receipt = r.json()
    # Keep what verify needs: the signed fields plus the Base transaction.
    print({**record, "base_tx": receipt["base"]["tx"]})

asyncio.run(main())
```

## 3. Prove it independently

To check a receipt later:

1. Recompute the input/output hashes from the original artifacts.
2. Confirm the hashes match the receipt.
3. Verify the signature and compare the signer to the key you trust.
4. Read the Base transaction and compare the Merkle root.
5. Check the anchored block/time and confirmation status.

`/v1/attest/verify` automates 3-5 (except the trust decision about the signer)
and returns `valid`, `signature_valid`, `anchor_confirmed`, `root_matches`,
`signer`, `anchored_at_block` and `anchored_at_time`. It is free. It checks the
Base anchor only. See [Verify an AI agent decision receipt](/verify-ai-agent-decisions/).

Require the full set before calling a receipt verified: valid signature, expected
signer, anchor confirmed, and root matched. A valid signature from an unknown key
is not an authorized decision.

## 4. What the proof does and does not mean

It proves:

- A specific signed receipt existed at the anchored time.
- The receipt covers the input/output hashes and decision you supplied.
- The anchor transaction exists on the reported chain(s).

It does not prove:

- When the underlying model ran, unless your hashes and timestamps align.
- That the input/output artifacts are unmodified (keep them and re-hash).
- That the decision was correct, allowed, or authorized by policy.
- Authorship of the model output, unless you also control the signing key and
  your own provenance.

Time is established by the chain, not by the agent's clock. If you need the
decision time, include it in the output you hash and keep the original.

## 5. Failure modes

- Reformatting the JSON between signing and verification invalidates the signature.
- Hashing a different serialization (key order, whitespace, Unicode normalization)
  changes the digest. Define the canonical form once.
- Verifying with the wrong signer or scheme.
- Treating anchor confirmation on one chain as proof on both.
- Retaining only the root and losing the receipt, signature, and transaction.

## Where this fits

Use the [verify-agent-decisions skill](https://github.com/hypeprinter007-stack/anchor-agent-skills/tree/main/skills/verify-agent-decisions)
for the verification path, and see the [proof-of-existence page](/proof-of-existence-api/)
when you need a file/output commitment without a decision string.

## Markdown version

[Raw guide](https://raw.githubusercontent.com/hypeprinter007-stack/anchor-x402/main/docs/guides/prove-an-agent-decision-at-a-specific-time/index.md)

---

[All task pages](/tasks/) · [llms.txt](/llms.txt)
