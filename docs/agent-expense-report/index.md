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

## Use this when

- Finance or a contractor needs a report they can verify independently.
- You need a deterministic, signed artifact rather than a dashboard screenshot.
- The spending is x402 payments from a Base wallet and you want a period export.

## What the report contains

- Reconstructed x402 activity for the wallet and period, grouped as requested.
- Merchant/recipient attribution where known; unattributed or unknown transfers
  are called out rather than silently labeled.
- A deterministic byte layout, an EIP-191 signature, and a SHA-256 anchored to
  Base and Solana.
- Markdown, CSV, or both, depending on the `format` field.

It is not a full accounting system. Non-x402 transfers can be included as
`other_transfer` only when explicitly requested, and they are not x402 spend.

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

**$0.35 USDC** on Base, Solana, or Arc; JPYC on Polygon. The request is async:
it returns `job_id` and `status_url`, then you poll.

### Python

```python
import os, httpx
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
async with x402HttpxClient(client) as http:
    r = await http.post("https://api.anchor-x402.com/v1/ledger/report", json=payload)
    r.raise_for_status()
    job = r.json()
print(job["job_id"], job["status_url"])
```

Then poll the returned status URL without paying:

```python
async with x402HttpxClient(client) as http:
    while True:
        r = await http.get(job["status_url"])
        r.raise_for_status()
        state = r.json()
        if state["status"] in ("DELIVERED", "FAILED"):
            print(state["status"], state.get("error"))
            break
```

Use a plain HTTP client for the status poll if it is free; do not resubmit the
paid report request. Respect `eta_seconds` and retry/backoff.

### TypeScript

```js
// Same paidFetch pattern as the Node guide; this shows the job flow only.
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

for (let attempt = 0; attempt < 20; attempt++) {
  const res = await fetch(job.status_url);
  const state = await res.json();
  if (state.status === "DELIVERED" || state.status === "FAILED") {
    console.log(state.status, state.error ?? "");
    break;
  }
  await new Promise((r) => setTimeout(r, 2000));
}
```

## Example response (accepted job)

```json
{
  "job_id": "job_01J...",
  "status_url": "https://api.anchor-x402.com/v1/ledger/report/job_01J...",
  "status": "DISPATCHING"
}
```

On completion, the deliverable includes the signed report and metadata such as
the Merkle root, anchor transaction hashes, and verifier links. Treat download
links as private and short-lived if the API marks them that way.

## Errors and failure handling

- `402` — payment not settled for the report request.
- `400` — missing wallet or invalid period.
- `FAILED` — the job failed; check `error` and `refund_tx` / `refund_pending`
  when provided. A failed job may be refunded automatically; verify rather than
  assume.
- `UNKNOWN` — stop and preserve the job id; do not blindly resubmit and double-charge.

## Limits

- Reconstructed from chain data at request time, not from stored merchant records.
- Merchant labels are estimates; verify a disputed charge against the transfer.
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
