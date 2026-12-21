# Incident postmortem: x402 refund drain (December 2026)

**Status:** resolved · **Published:** 2026-12-21 · **Impact:** about $28 net in refunds, plus free model calls; no customer data, keys or anchors affected
**Audience:** security reviewers, and anyone building refunds or paid AI calls over x402

---

**TL;DR.** An x402 seller that refunds failed jobs automatically pays out based on its own understanding of who paid what. Over five days, one buyer exploited that understanding three ways:

- It got refunds for jobs it never paid for.
- It paid on one chain and got refunded on another, to an address of its choosing.
- It got free model calls by exploiting the verify → run → settle order.

For a day I blamed the payment facilitator, and I reported it privately. The bug was mine: I read the payer from fields the buyer controlled instead of from what was actually settled. Net loss was about $28 plus some compute, small only because the treasury was small. All three patterns apply to any x402 seller.

## Setup

- A paid route (`POST /v1/ledger/report`, $0.35, `exact` scheme) creates an async job. We accept Base, Solana, Arc and Polygon.
- If the job ends `FAILED`, a refund sends $0.35 USDC on Base back to the payer from the treasury. Three paths trigger it: the job-status poll, a push webhook from the worker, and a daily cron.
- The x402 middleware verifies the payment, runs the route, then settles.

## Round 1: refunding jobs that were never paid

**The bug.** The job was created when the route ran, which is *before* settlement. The refund path checked "job FAILED + buyer wallet recorded" and nothing else.

**The attack.** A wallet with too little USDC sent bursts of fresh authorizations, up to 26 a minute. Each one passed verify (verify checks the signature and balance at that moment and consumes nothing), so each created a job. One settled and the rest reverted, but every failed job was refunded. We saw 88 refunds against 41 settled payments.

**Making the jobs fail.** The jobs failed partly because of the attacker's own traffic: the burst hit our RPC provider's rate limit, so every concurrent report scan failed. **When a refund-on-failure buyer can also cause the failure, the refund is a free option.**

**Fix 1.** Refund only jobs whose payment carries a "settled" mark, written after the payment middleware returns success.

## Round 2: paid on Solana, refunded on Base

The day after fix 1, 77 more refunds went out. 50 were for payments I could not find on Base: in one hour, 95 "settled" calls and zero matching USDC transfers. The payer's Base wallet held 1.31 USDC throughout and kept it.

**What I assumed.** The middleware only passes a request through when settle reports success, so I concluded the facilitator was reporting success for transfers that never landed, and reported it privately. Then I tried to reproduce it against our own endpoint: bursts of 20 and 50 concurrent payments at balances of $0, 1 payment and 4 payments. Every burst behaved perfectly, with N served = N settled on-chain.

**What actually happened.** The money was on Solana. Our Solana treasury received 13 payments of 0.35 USDC, at exactly the timestamps of the "unpaid" jobs. Each request carried three things:

- a real Solana payment in `accepted`, which is what the x402 SDK matches and settles. The facilitator settled it correctly.
- a decoy EVM `payload.authorization` with `from` set to the attacker's Base wallet and a random nonce
- a top-level `"network": "eip155:8453"`, which V2 ignores

Our code read the decoy. Our payer parser took `payload.authorization.from` and the top-level `network` before looking at `accepted`. So each Solana payment was booked as a Base payment from the attacker's Base wallet, and refunded there.

Our replay guard keyed on the same decoy (`network:from:nonce`). Each copy of one Solana payment with a fresh fake nonce got a new key and ran the route again: **13 payments became 50 jobs**, each failing into a $0.35 Base refund. A variant on Base did the same with the top-level network alone: `"eip155:8453:0"` through `":14"` gave 15 runs.

**Fix 2.** Derive network, payer and replay key only from what settles: `accepted.network` (or the top-level field for V1 payloads only), and only that chain's payload shape. That means `authorization` on EVM, and the signed transaction on Solana. The settle response also reports the real `payer` and `network`. That's the strongest source for refund identity, and we now log it on every payment.

Nothing was wrong with the facilitator or the SDK. The SDK treats the scheme payload as a free-form dict and ignores fields it doesn't need, and we were the only ones reading the extra fields. I retracted the private report.

## Fix 3: prove the money moved, and the trap inside it

Even with identity fixed, a refund shouldn't rest on any off-chain claim. The obvious on-chain check is USDC's `authorizationState(authorizer, nonce)`, which returns true once the nonce is used. **It's not enough.** `cancelAuthorization(authorizer, nonce, sig)` also marks a nonce used, and it moves no money. A payer could let a payment fail, cancel the nonce for a fraction of a cent of gas, and pass the check. This isn't hypothetical: the same payer cancelled 6 authorizations on-chain during its burst, five of them submitted by a fresh throwaway wallet.

What holds:

1. Find the `AuthorizationUsed(authorizer, nonce)` event. Only `transferWithAuthorization` and `receiveWithAuthorization` emit it. Search a window around the request, or better, fetch the receipt of the settle tx hash directly.
2. In that receipt (status 1), require the **very next log** to be the call's own `Transfer(from = authorizer, to = your payTo)` with a value at least the refund amount. Binding by log position stops a batched transaction that spends the authorization elsewhere and separately pays you.
3. If the RPC call fails, refund nothing and retry later. Never fail open on an outbound payment.

```ts
// viem sketch: refund only if this authorization actually paid us
const used = await client.getLogs({
  address: USDC,
  event: parseAbiItem('event AuthorizationUsed(address indexed authorizer, bytes32 indexed nonce)'),
  args: { authorizer: payer, nonce },
  fromBlock, toBlock,                       // a window around the request
})
for (const log of used) {
  const r = await client.getTransactionReceipt({ hash: log.transactionHash })
  if (r.status !== 'success') continue
  const next = r.logs.find(l => l.logIndex === log.logIndex + 1)
  const [t] = next ? parseEventLogs({ abi: erc20Abi, logs: [next], eventName: 'Transfer' }) : []
  if (t && t.address.toLowerCase() === USDC.toLowerCase()
      && t.args.from.toLowerCase() === payer.toLowerCase()
      && t.args.to.toLowerCase() === payTo.toLowerCase()
      && t.args.value >= refundAmount) return true
}
return false
```

Against all 77 round-2 refunds, this accepts the 27 real Base payments and rejects the 50 decoys. The check is published with 9 tests at [examples/x402-refund-proof](https://github.com/hypeprinter007-stack/anchor-x402/tree/main/examples/x402-refund-proof). Six use real Base data, including an on-chain cancelled nonce where `authorizationState` returns true.

## Round 3: free compute, no refund needed

The same payer's alarms showed a third vector. x402 runs **verify → route → settle**, and verify reserves nothing. A wallet that can afford one call can send N fresh authorizations at once: all N pass verify (each is individually affordable), all N run the route, and one settles.

On our LLM routes (`/v1/aura`, `/v1/roast`) that meant 584 payment attempts in ten minutes, about 98 model calls, and 5 payments. The burst also hit our model provider's rate limit, so other buyers got 502s. Our own race test showed the same order: the refused requests got their 402 at *settle*, after the route had run.

**Fix: cap requests in flight per payer.** Each wallet holds at most 3 slots (conditional writes, released when the response goes out, self-expiring after the function timeout). A 4th concurrent request gets 429 with `Retry-After` before verify, before the replay claim, and before the route. The cap is keyed on the payer from what settles (see Round 2), so a decoy payer can't dodge it. For expensive async work, also start the work only after settle.

## Checklist for x402 sellers

- **Read who paid from what settled.** Take payer and network from `accepted.network` and that chain's payload, or from the settle response, never from fields a buyer can add alongside it. The same goes for your replay key.
- **Treat a refund as a withdrawal.** It's an outbound transfer triggered by a stranger's input.
- **Base it on the chain, not your records.** Not the job row, not a "settled" flag, not a facilitator success response, not `authorizationState`.
- **Refund at most what was received, on the chain it arrived on, only to whoever paid it, at most once.** Use a conditional write (claim-then-send) so concurrent paths can't double-send.
- **Assume the buyer can make the job fail.** Their own load is a weapon. Cap refunds per payer per window.
- **Cap requests in flight per payer.** The route runs before settlement, so concurrency is the attack, refunds or not.
- **Add a circuit breaker.** If refunds out exceed payments in over a rolling window, stop and page a human.
- **Alarm on money, not just latency.** Every alarm we got said "slow." None said "money is leaving."
- **Check every rail before blaming one.** I searched Base and blamed the facilitator. The money was sitting in my own Solana wallet.

## Timeline

- **2026-11-05:** Base moves to 200 ms blocks. A latent block-time bug makes ledger-report jobs fail, which makes them refund-eligible.
- **2026-12-11:** The wallet probes our payment guards: authorizations valid for more than a year, trailing-slash paths, 13 copies of one authorization, and 6 user agents.
- **2026-12-11 to 12-13:** Round 1. Refunds outpace payments, and the treasury falls to $0.83. Fix 1 deployed.
- **2026-12-14 12:09–12:19 UTC:** Round 3. 584 attempts on the LLM routes, about 98 model calls, 5 payments, and provider 429s for everyone.
- **2026-12-14 20:38 UTC:** Network-suffix variant (`eip155:8453:0`…`:14`), 15 runs.
- **2026-12-15 08:05–08:27 UTC:** Round 2. 13 Solana payments with decoy EVM fields turn into 50 Base refunds. Treasury falls to $0.18. The payer cancels 6 authorizations on-chain mid-burst.
- **2026-12-15:** Route paused, on-chain transfer proof deployed, payer blocked, per-payer in-flight cap deployed, facilitator wrongly suspected and reported privately. Then the Solana payments were found, the parser fixed, the report retracted, and the route and cron turned back on.
