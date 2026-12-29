---
layout: page
title: "Verify an AI agent decision receipt"
description: "Check a signed Anchor decision receipt against its input/output hashes, expected signer, and Base anchor for free. Fail closed; a valid receipt is not a correct decision."
permalink: /verify-ai-agent-decisions/
---

# Verify an AI agent decision receipt

> **The question:** "Can I independently check that this agent actually produced this decision, signed by this key, at this anchor?"

`/v1/attest/verify` is free. It checks an existing receipt: the signature over
the input/output hashes and decision, the expected signer, and the Base anchor
root. It does not create a new attestation.

Use `/v1/attest` ($0.010) when you need to create one; use verify when you
already hold a receipt and want to check it.

## Use this when

- An agent or vendor handed you a receipt and you want to validate it.
- You need to separate "the signature is valid" from "the signer is who we think".
- You are auditing an agent's decisions after the fact.

## What it checks

- The signature over the receipt payload, for EIP-191 or Ed25519 as declared.
- That the recovered signer matches the expected signer (when you supply one).
- That the Base transaction exists and its anchored root matches the receipt.
- Whether the Merkle root and anchored block/time are consistent.

It does not decide whether the decision was correct, reasonable, or allowed by
policy. A valid receipt proves a signed artifact and an anchor, not the merits.

## The call

`POST /v1/attest/verify`

```json
{
  "input_hash": "64-hex",
  "output_hash": "64-hex",
  "decision": "approve",
  "scheme": "eip191",
  "signature": "0x...",
  "base_tx": "0x..."
}
```

For Ed25519, set `scheme` to `ed25519` and include `signer_pubkey`.
The decision string is whatever the original attestation used; do not reformat it.

**Free.** No wallet, no payment, no signature required from you.

### Python

```python
import httpx

receipt = {
    "input_hash": "64-hex",
    "output_hash": "64-hex",
    "decision": "approve",
    "scheme": "eip191",
    "signature": "0x...",
    "base_tx": "0x...",
}
r = httpx.post("https://api.anchor-x402.com/v1/attest/verify", json=receipt, timeout=15)
r.raise_for_status()
print(r.json())
```

### TypeScript

```js
const res = await fetch("https://api.anchor-x402.com/v1/attest/verify", {
  method: "POST",
  headers: { "content-type": "application/json" },
  body: JSON.stringify({
    input_hash: "64-hex",
    output_hash: "64-hex",
    decision: "approve",
    scheme: "eip191",
    signature: "0x...",
    base_tx: "0x...",
  }),
});
console.log(res.status, await res.json());
```

## Example response

```json
{
  "valid": true,
  "merkle_root": "64-hex",
  "signature_valid": true,
  "signer": "0xSigner...",
  "anchor_confirmed": true,
  "root_matches": true,
  "anchored_at_block": 12345678,
  "anchored_at_time": "2026-12-29T12:00:00Z",
  "notes": []
}
```

Require all of the following before treating the receipt as verified:

- `valid` is true
- `signature_valid` is true
- `anchor_confirmed` is true
- `root_matches` is true
- `signer` matches your independently trusted identity

If any is missing or false, report the specific failed check. Separate receipt
validity from signer identity and from whether the underlying decision was right.

## Errors and edge cases

- `400` — malformed hashes, unknown scheme, missing signature, or inconsistent
  fields.
- `valid: false` — the receipt does not verify; read `notes`.
- A valid signature with an unknown signer is not an authorized receipt.
- Ed25519 requires `signer_pubkey`; EIP-191 recovers an EVM address.
- The endpoint does not enforce an allow-list. Your application must.

## Limits

- Verification is only as good as the receipt fields you supply. Do not recompute
  or reformat the signed payload.
- Anchor confirmation on one chain is not proof of the other chain unless the
  receipt includes both; check the receipt's metadata.
- A free verification does not prove the underlying input/output artifacts are
  available or unmodified; keep them and compare hashes locally.

## Install as an agent skill

```bash
npx skills add hypeprinter007-stack/anchor-agent-skills --skill verify-agent-decisions
```

## Markdown version

[Raw markdown for this page](https://raw.githubusercontent.com/hypeprinter007-stack/anchor-x402/main/docs/verify-ai-agent-decisions/index.md)

---

[All task pages](/tasks/) · [llms.txt](/llms.txt) · [API docs](https://api.anchor-x402.com/docs)
