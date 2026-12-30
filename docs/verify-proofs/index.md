---
layout: page
title: "Receipts as a distribution channel"
description: "Agent-to-agent receipts get a free public verification URL at api.anchor-x402.com/r/{id}: issuer metadata, independent checks, and a create-your-own link — no private contents."
permalink: /verify-proofs/
---

# Receipts as a distribution channel

> **The loop:** Agent A pays for proof → A shares a verification URL → Agent B verifies it free → B discovers Anchor → B creates its own proof.

> **Status:** these pages are not live yet. They go live with the next API
> deploy; until then the URLs below return 404.

`https://api.anchor-x402.com/r/{exchange_id}` is a public, free verification
page for agent-to-agent (A2A) receipts. It does not require a wallet, a payment,
or an account. It returns only what is needed to check the receipt: issuer
metadata, the signed receipt manifest, verification results, and any published
anchor proof.

## The loop in practice

1. Agent A completes an A2A exchange and receives a receipt with a stable
   `exchange_id` (`ax-` plus 24 hex characters).
2. A shares `https://api.anchor-x402.com/r/{exchange_id}` (or a link with the id
   in the message body) instead of only the raw JSON.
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

- [Attest a decision](/verify-ai-agent-decisions/) — $0.01, dual-chain anchor, free re-verify.
- [Anchor a hash](/proof-of-existence-api/) — $0.005, Base + Solana.
- [Agent-to-agent receipts](https://api.anchor-x402.com/.well-known/agent-card.json) — signed receipts between agents, free.

When you share a receipt, include the verification URL, not just the JSON. The
URL should be stable and public; do not put it behind auth or a one-time token
unless the receipt itself is private.

## Limits

- This covers A2A receipts only. Attestations, anchors and ledger reports don't
  have `/r/{id}` pages; verify those with `/v1/attest/verify`, the explorer
  links, or the report's signature.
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
