---
layout: page
title: "How to verify an AI-generated document independently"
description: "Anchor a document digest to Base and Solana, keep the original, and verify the commitment without trusting the tool that produced it."
permalink: /guides/verify-an-ai-generated-document/
---

# How to verify an AI-generated document independently

Anyone can claim they produced a document. To make that claim checkable, anchor a
SHA-256 digest of the exact document, keep the original, and give the digest plus
the anchor to a verifier who can read the chains without trusting you.

A digest (SHA-256 hash) is a 64-character fingerprint of the file: the same
bytes always give the same digest, and the digest doesn't reveal the content.
Anchoring writes it into public Base and Solana transactions, which fixes the
time it existed.

This guide covers the commitment and the verification. It does not prove authorship
or truth by itself. Anchoring is paid per call with x402, so you need a wallet
with a little USDC on Base. [How x402 payments work](/guides/pay-x402-api-node/).

## 1. Fix the artifact

- Use the exact bytes that will be verified. Do not re-save through an editor,
  PDF converter, or image tool unless you re-anchor the new bytes.
- Define canonical JSON rules if the document is JSON: sorted keys, no whitespace
  changes, explicit Unicode handling. Write the rule down.
- Keep the original in immutable storage if it matters.

## 2. Anchor the digest

`POST /v1/anchor` with a 64-character SHA-256 hex digest:

```json
{ "hash": "64-lowercase-hex-characters-no-0x" }
```

Or anchor arbitrary JSON and let Anchor hash it:

```json
{ "data": { "document": "..." }, "note": "optional" }
```

**$0.005 USDC** on Base, Solana, or Arc, or ¥1 in JPYC on Polygon. The response
includes `merkle_root` (your digest, when you send `hash`), the Base and Solana
transaction hashes, and the anchored timestamp. Hashing the file yourself and
sending `hash` is the safer choice: with `data`, Anchor serialises the JSON
Python-style, and a verifier in another language may get a different digest.

Do not anchor secrets or private content unless the risk is acceptable. The digest
is public and can be checked by anyone.

## 3. Verify independently

A verifier should be able to:

1. Obtain the exact original bytes.
2. Recompute SHA-256 (or apply the documented canonical form).
3. Compare the digest to the anchor.
4. Read the Base and Solana transactions and compare the Merkle root/anchor data.
5. Check confirmation and inclusion for each chain.

If any step fails, do not accept the document as anchored. If one chain is missing,
say exactly what is and is not proven.

## 4. Add a decision receipt when it matters

For "an agent decided this document was approved/rejected", pair the document
digest with `/v1/attest`:

- `input_hash` — hash of the input that produced the document.
- `output_hash` — hash of the document (or the decision payload).
- `decision` — the exact decision string.
- `scheme` and `signature` — your own signature over the record (eip191 or
  ed25519).

If you leave the signature out, Anchor's treasury signs instead; the response
returns the `scheme` and `signature` either way. Sign it yourself when the
receipt should show that your key approved the decision. Then verify the receipt with the free `/v1/attest/verify`
(see the [decision guide](/guides/prove-an-agent-decision-at-a-specific-time/)
for the signing code). That gives you a signed
decision plus an independent commitment. Keep the document, the receipt, and the
anchor together.

## 5. What this proves and what it does not

Proves:

- The anchored digest existed at the anchor time on the reported chains.
- The document you verify matches that digest (if you have the exact bytes).
- A signed receipt covers the specified hashes and decision, if you used attest.

Does not prove:

- Who wrote or generated the document, unless you control the signing key and
  the provenance story.
- That the content is true, complete, or unmodified after the anchor (unless you
  keep and re-hash the exact original).
- That the model output is authentic beyond the digest you chose.
- That the signer's key was not compromised.

## 6. Failure modes

- Anchoring a re-encoded or lossy conversion, then verifying the original.
- Storing only the root and losing the receipt/signature.
- Verifying on one chain and claiming both.
- Treating a valid signature as proof of authorship or truth.
- Not documenting the canonicalization rule for JSON.

## Where this fits

See the [proof-of-existence page](/proof-of-existence-api/) for the raw anchor
request, and the [verify decisions guide](/guides/prove-an-agent-decision-at-a-specific-time/)
when you need a signed decision as well. The
[prove-document-existence skill](https://github.com/hypeprinter007-stack/anchor-agent-skills/tree/main/skills/prove-document-existence)
covers the agent-side workflow.

## Markdown version

[Raw guide](https://raw.githubusercontent.com/hypeprinter007-stack/anchor-x402/main/docs/guides/verify-an-ai-generated-document/index.md)

---

[All task pages](/tasks/) · [llms.txt](/llms.txt)
