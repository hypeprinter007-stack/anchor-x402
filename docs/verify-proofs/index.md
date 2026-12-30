---
layout: page
title: "Receipts as a distribution channel"
description: "Every shareable anchor-x402 receipt gets a free public verification URL at verify.anchor-x402.com/r/{id}: issuer metadata, independent checks, and a create-your-own link — no private contents."
permalink: /verify-proofs/
---

# Receipts as a distribution channel

> **The loop:** Agent A pays for proof → A shares a verification URL → Agent B verifies it free → B discovers Anchor → B creates its own proof.

`https://verify.anchor-x402.com/r/{receipt_id}` is a public, free verification
page. It does not require a wallet, a payment, or an account. It returns only
what is needed to check the receipt: issuer metadata, the signed receipt
manifest, verification results, and any published anchor proof.

## The loop in practice

1. Agent A creates a receipt — an A2A `peer/receipt`, an attestation, or an
   anchor — and receives a stable id.
2. A shares `https://verify.anchor-x402.com/r/{id}` (or a link with the id in
   the message body) instead of only the raw JSON.
3. Agent B opens the URL or calls the JSON endpoint. The page recomputes the
   digest, checks the Ed25519 signature against the issuer key, reports the key
   status, and shows the anchor proof if one is published.
4. B learns Anchor as the issuer and can create its own proof with the links on
   the page.

This is a product loop, not a directory: the artifact carries its own proof and
its own call to action.

## What is public

- Receipt type, exchange id, issuer name and key id, peer, skill, price, quote
  and receipt times.
- The signed fields: quote digest, settlement reference, and the
  `proves`/`does_not_prove` statements.
- Digest, signature, algorithm, and verification status.
- The anchor proof (root and transaction hashes/URLs) if the daily root job has
  published one.

## What is never public

- Document contents, model outputs, or report bodies.
- Wallet histories, balances, or transaction lists beyond a settlement reference
  that was already part of the signed receipt.
- Confidential accounting notes or investigation narratives.
- Secrets or private keys.

Receipt records expire with their TTL. If a receipt contains sensitive data,
anchor a digest or a redacted manifest instead of the raw artifact, and use a
verification id that points only to public fields.

## How verification works

For an A2A receipt:

1. Take the signed fields exactly as stored.
2. Canonicalize JSON (sorted keys, compact separators) and SHA-256 it; compare to
   `receipt.digest`.
3. Verify `receipt.signature` (Ed25519, raw 64-byte signature over the ASCII
   digest) with the issuer key named by `receipt.key_id`.
4. Check the key is active; a retired key is reported, not silently accepted.
5. If an anchor proof exists, check the root/transaction on Base and Solana
   independently.

A valid signature proves issuer intent and integrity. It does not prove that the
peer settled on-chain, that the underlying content is true, or that the decision
was correct.

## Endpoints

- `GET /r/{exchange_id}` — human-readable verification page.
- `GET /api/r/{exchange_id}` — machine-readable manifest (JSON).
- `?format=json` or `Accept: application/json` on `/r/{id}` — same manifest.

Unknown, expired, or malformed ids return 404. Verification failures are served
with an explicit `verified: false` and the failing check, rather than a 404, so
a viewer can tell "bad receipt" from "no such receipt".

Example manifest (abridged):

```json
{
  "type": "anchor-x402.receipt-verification.v1",
  "receipt": {
    "type": "a2a.receipt.v1",
    "exchange_id": "ax-...",
    "peer": "https://peer.example",
    "skill": "anchor_hash",
    "price_usd": 0.005,
    "digest": "sha256:...",
    "signature_algorithm": "ed25519",
    "key_id": "anchor-a2a-2026-01",
    "signed": true
  },
  "verification": {
    "digest_ok": true,
    "signature_ok": true,
    "key_status": "active",
    "anchor_present": false,
    "verified": true
  },
  "issuer": {"name": "anchor-x402", "url": "https://anchor-x402.com"},
  "anchor": null
}
```

## Create your own proof

- [Attest a decision](/v1/attest) — $0.01, dual-chain anchor, free re-verify.
- [Anchor a hash](/v1/anchor) — $0.005, Base + Solana.
- [Agent-to-agent receipts](/v1/a2a) — signed receipts between agents, free.

When you share a receipt, include the verification URL, not just the JSON. The
URL should be stable and public; do not put it behind auth or a one-time token
unless the receipt itself is private.

## Limits

- This implementation covers A2A receipts that have a stored id and signature.
  Attestations and reports can adopt the same `/r/{id}` convention once they
  expose a stable public id; the pattern is: store a public manifest, verify a
  signature, serve only that manifest.
- Anchor proof can lag the receipt by up to the daily root job interval.
- A 404 can mean unknown, expired, or malformed; it does not distinguish them
  by design, to avoid turning the page into an enumeration oracle.
- Verification is not a compliance or legal opinion.

## Implement it for another artifact

1. Give the artifact a stable, non-enumerable id (or a public id).
2. Store a public manifest with the signed fields and signature; never store
   private contents under the same key.
3. Sign the manifest with a key published in an issuer card or JWKS.
4. Serve `/r/{id}` with the issuer name, key id, verification instructions, and
   a create-your-own link.
5. Return 404 for unknown ids and `verified: false` for bad signatures.

## Markdown version

[Raw guide](https://raw.githubusercontent.com/hypeprinter007-stack/anchor-x402/main/docs/verify-proofs/index.md)

---

[All task pages](/tasks/) · [llms.txt](/llms.txt)
