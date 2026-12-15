# x402 refund proof

Refund (or credit, or book as paid) only what provably arrived on-chain.

`paymentLanded()` takes an x402 `exact` / EIP-3009 payment and returns `true` only if the token's `AuthorizationUsed(payer, nonce)` event sits in a successful transaction that also moved at least `minValue` from the payer to your `payTo`. It throws on RPC errors, so treat a throw as "unknown" and refund nothing.

**What is not proof:**
- a middleware or facilitator settle success
- a row or "settled" flag in your own database
- `authorizationState(payer, nonce)`, because `cancelAuthorization` sets it without moving any funds

```js
import { paymentLanded } from "./paymentLanded.mjs";
const ok = await paymentLanded(publicClient, {
  token: USDC, payer: auth.from, payTo, nonce: auth.nonce,
  minValue: refundAmount, fromBlock, toBlock,   // a window around the request
});
if (!ok) return; // not paid, or unknown: no refund
```

`npm install && npm test` runs 8 checks. Six use real Base mainnet data: four payments from a $0.001 settle-race test against our own endpoint, plus a real `cancelAuthorization`, where `authorizationState` returns true yet `paymentLanded` returns false. Two use a stubbed chain: reverted settlement and RPC down.

Background: an x402 refund-drain incident, written up on [x402-foundation/x402#4731](https://github.com/x402-foundation/x402/issues/4731#issuecomment-7752071979). MIT.
