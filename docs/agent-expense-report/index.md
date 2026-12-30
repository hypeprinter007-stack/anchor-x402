---
layout: page
title: "Generate a signed x402 expense report"
description: "Export a signed Markdown or CSV expense report for a Base wallet's x402 spending, anchored to Base and Solana. $0.35, async job, poll for delivery."
permalink: /agent-expense-report/
---

# Generate a signed x402 expense report

> **The question:** "Give me a receipt my accountant can verify for what my agent spent."

`/v1/ledger/report` turns a wallet's reconstructed x402 activity into a signed
Markdown and/or CSV report, anchored to Base and Solana. It is for a specific
accounting export, not a quick balance check. For a fast breakdown, use
`/v1/ledger/summary` at $0.01.

> **What you need:** a wallet with at least $0.35 of USDC on Base and its private
> key available to your code as `BASE_PRIVATE_KEY`. The API uses x402, a standard
> for paying per request: your first request gets a `402 Payment Required` reply
> with the price, and the x402 client library signs the USDC payment and retries
> for you. [How x402 payments work](/guides/pay-x402-api-node/).

## Use this when

- Finance or a contractor needs a report they can verify independently.
- You need a deterministic, signed artifact rather than a dashboard screenshot.
- The spending is x402 payments from a Base wallet and you want a period export.

## What the report contains

- Reconstructed x402 activity for the wallet and period, grouped as requested.
- Merchant/recipient attribution where known; unattributed or unknown transfers
  are called out rather than silently labeled.
- Proof of who made it and when: the SHA-256 fingerprint of the Markdown report
  is signed by anchor's treasury key (an EIP-191 signature, the standard
  Ethereum message signature) and recorded on Base and Solana. Anyone can check
  that a copy of the report is unchanged.
- Markdown, CSV, or both, depending on the `format` field. The signature and the
  on-chain record cover the Markdown file, so ask for `both` (the default) if you
  need the evidence. A CSV-only report can't be checked against the anchor.

It is not a full accounting system, and the signature proves who produced the
report, not that its accounting treatment is correct. Non-x402 transfers can be
included as `Other transfer` only when explicitly requested, and they are not
x402 spend.

## The call

`POST /v1/ledger/report`

```json
{
  "wallet": "0xBaseWallet",
  "from": "2026-11-01T00:00:00Z",
  "to": "2026-12-01T00:00:00Z",
  "direction": "outbound",
  "format": "both",
  "group_by": "service"
}
```

**$0.35 USDC** on Base, Solana, or Arc (JPYC is not accepted for this route).
The request is async: it returns `job_id` and `status_url`, then you poll the
status URL for free. A report usually takes about two minutes.

The wallet must be a `0x` address and the range can be up to 90 days (`to`
defaults to now, `from` to 30 days before `to`). Optional `title` and
`prepared_for` fields are printed on the report.

### Python

```python
import asyncio, os, time
import httpx
from eth_account import Account
from x402.client import x402Client
from x402.http.clients.httpx import x402HttpxClient
from x402.mechanisms.evm.exact.client import ExactEvmScheme
from x402.mechanisms.evm.signers import EthAccountSigner

client = x402Client()
client.register("eip155:8453", ExactEvmScheme(
    EthAccountSigner(Account.from_key(os.environ["BASE_PRIVATE_KEY"]))
))

payload = {
    "wallet": "0xBaseWallet",
    "from": "2026-11-01T00:00:00Z",
    "to": "2026-12-01T00:00:00Z",
    "direction": "outbound",
    "format": "both",
}

async def main():
    async with x402HttpxClient(client) as http:
        r = await http.post("https://api.anchor-x402.com/v1/ledger/report", json=payload)
        r.raise_for_status()
        job = r.json()
    print(job["job_id"], job["status_url"])

    # The status URL is free: poll it with a plain client, never resubmit the paid request.
    deadline = time.monotonic() + 10 * 60
    async with httpx.AsyncClient() as plain:
        while time.monotonic() < deadline:
            state = (await plain.get(job["status_url"])).json()
            if state["status"] in ("DELIVERED", "FAILED", "UNKNOWN"):
                print(state["status"], state.get("deliverable") or state.get("error"))
                return
            await asyncio.sleep(10)
    print("still running after 10 minutes; keep the job_id and check again later")

asyncio.run(main())
```

### TypeScript

```js
// paidFetch is the x402-wrapped fetch from the Node.js client guide.
const created = await paidFetch("https://api.anchor-x402.com/v1/ledger/report", {
  method: "POST",
  headers: { "content-type": "application/json" },
  body: JSON.stringify({
    wallet: "0xBaseWallet",
    from: "2026-11-01T00:00:00Z",
    to: "2026-12-01T00:00:00Z",
    direction: "outbound",
    format: "both",
  }),
});
const job = await created.json();

// Poll the free status URL with plain fetch for up to 10 minutes.
for (let attempt = 0; attempt < 60; attempt++) {
  const state = await (await fetch(job.status_url)).json();
  if (["DELIVERED", "FAILED", "UNKNOWN"].includes(state.status)) {
    console.log(state.status, state.deliverable ?? state.error ?? "");
    break;
  }
  await new Promise((r) => setTimeout(r, 10_000));
}
```

See the [Node.js client guide](/guides/pay-x402-api-node/) for the `paidFetch`
setup.

## Example response (accepted job)

```json
{
  "job_id": "8f14e45f-ea9d-4a4c-b8be-1c1c672f9b2d",
  "status": "accepted",
  "status_url": "https://api.anchor-x402.com/v1/ledger/report/8f14e45f-ea9d-4a4c-b8be-1c1c672f9b2d",
  "eta_seconds": 120
}
```

While it runs, the status URL returns `DISPATCHING` or `IN_PROGRESS`. When it
returns `DELIVERED`, the `deliverable` looks like this:

```json
{
  "report_sha256": "3f1c…",
  "signature": {
    "signer": "0x127462e296fAc1A7F5cF33bA57bB2f0FFf5cD0B6",
    "scheme": "eip191",
    "domain": "anchor-x402/ledger/v1",
    "value": "0x…"
  },
  "anchor": {
    "base_tx": "https://basescan.org/tx/0x…",
    "solana_tx": "https://solscan.io/tx/…"
  },
  "registry_version": "2026-07-15",
  "spec_version": "1.0",
  "report_markdown_url": "https://api.anchor-x402.com/reports/ledger/8f14e45f-….md",
  "report_csv_url": "https://api.anchor-x402.com/reports/ledger/8f14e45f-….csv"
}
```

To check a copy of the report: compute the SHA-256 of the Markdown file and
compare it to `report_sha256`, then recover the signer from the signed message
`anchor-x402/ledger/v1\nsha256=<report_sha256>` and confirm it is the address
above. `solana_tx` can be `null` if the Solana anchor failed.

The report URLs are unguessable but not private: anyone with the link can open
them. They don't change and are kept for 12 months.

## Errors and failure handling

- `402` — payment not settled for the report request.
- `422` — the `wallet` field is missing.
- `400 invalid_wallet` / `400 invalid_range` — not a `0x` address, or a bad date
  range.
- `422 range_too_long` — more than 90 days.
- `FAILED` — the job failed; `error` says why (for example `range_too_active`
  when the range has more than 25,000 transfers). Failed jobs paid in USDC on
  Base are refunded automatically to the paying wallet, and `refund_tx` shows the
  transaction. Jobs paid on Solana or Arc show `refund_pending: "manual"` and are
  refunded by hand. Verify the refund rather than assume it.
- `UNKNOWN` — the job id wasn't found. Stop and keep the job id; do not blindly
  resubmit and pay twice.

## Limits

- Reconstructed from chain data at request time, not from stored merchant records.
- Merchant labels are estimates; verify a disputed charge against the transfer.
- Payments are recognised by matching the recipient against anchor's registry of
  known x402 services, or by the transaction calling USDC's
  `transferWithAuthorization` directly. Payments sent through a smart-account
  wallet that wraps that call may be missed.
- Up to 90 days per report, Base only.
- x402 spend is not all wallet spending. Non-x402 transfers are separate and only
  included when requested.
- Large or historical periods may take longer; poll rather than resubmit.
- The report is signed and anchored after generation; it does not change on-chain
  history retroactively.

## Install as an agent skill

```bash
npx skills add hypeprinter007-stack/anchor-agent-skills --skill generate-expense-report
```

## Markdown version

[Raw markdown for this page](https://raw.githubusercontent.com/hypeprinter007-stack/anchor-x402/main/docs/agent-expense-report/index.md)

---

[All task pages](/tasks/) · [llms.txt](/llms.txt) · [API docs](https://api.anchor-x402.com/docs)
