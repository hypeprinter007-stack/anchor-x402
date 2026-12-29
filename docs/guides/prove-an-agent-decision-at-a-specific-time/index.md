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

- `/v1/attest` ($0.010) creates a signed receipt over input/output hashes and a
  decision, anchored to Base and Solana.
- `/v1/attest/verify` (free) checks an existing receipt and its anchor.

## 1. Capture the decision payload before signing

Record exactly what will be signed:

- `input_hash` — SHA-256 of the exact input (or a stable identifier with a
  documented hashing rule).
- `output_hash` — SHA-256 of the exact model output or decision payload.
- `decision` — the exact string the decision used (`approve`, `block`, etc.).
- `scheme` — `eip191` for EVM signatures, `ed25519` for Ed25519.
- `label`/`note` — optional context kept short and non-sensitive.

Do not sign a paraphrased decision. If the wording changes, the hashes change and
the receipt no longer covers the decision you are defending.

## 2. Create the attestation

`POST /v1/attest`:

```json
{
  "input_hash": "64-hex",
  "output_hash": "64-hex",
  "decision": "approve",
  "scheme": "eip191"
}
```

The response includes a Merkle root, Base and Solana transaction hashes, the
timestamp, and the signature over the receipt. Keep the full response, not just
the root.

**$0.010 USDC** on Base, Solana, or Arc; JPYC on Polygon.

Example with the x402 client pattern:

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
    r = await http.post("https://api.anchor-x402.com/v1/attest", json={
        "input_hash": "64-hex",
        "output_hash": "64-hex",
        "decision": "approve",
        "scheme": "eip191",
    })
    r.raise_for_status()
    receipt = r.json()
print(receipt["merkle_root"], receipt["base"]["tx"])
```

## 3. Prove it independently

To check a receipt later:

1. Recompute the input/output hashes from the original artifacts.
2. Confirm the hashes match the receipt.
3. Verify the signature with the expected signer.
4. Read the Base transaction and compare the Merkle root/anchor data.
5. Check the anchored block/time and confirmation status.

`/v1/attest/verify` automates 2-4 and returns fields such as `valid`,
`signature_valid`, `anchor_confirmed`, `root_matches`, `signer`, and
`anchored_at_block`. It is free.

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
decision time, record it inside the signed payload and keep the original.

## 5. Failure modes

- Reformatting the JSON between signing and verification invalidates the signature.
- Hashing a different serialization (key order, whitespace, Unicode normalization)
  changes the digest. Define the canonical form once.
- Verifying with the wrong signer or scheme.
- Treating anchor confirmation on one chain as proof on both.
- Retaining only the root and losing the receipt, signature, and transaction.

## Where this fits

Use the [verify-agent-decisions skill](https://skills.sh/hypeprinter007-stack/anchor-agent-skills/verify-agent-decisions)
for the verification path, and see the [proof-of-existence page](/proof-of-existence-api/)
when you need a file/output commitment without a decision string.

## Markdown version

[Raw guide](https://raw.githubusercontent.com/hypeprinter007-stack/anchor-x402/main/docs/guides/prove-an-agent-decision-at-a-specific-time/index.md)

---

[All task pages](/tasks/) · [llms.txt](/llms.txt)
