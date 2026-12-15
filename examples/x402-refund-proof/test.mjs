// node test.mjs  (uses a public Base RPC; set BASE_RPC to override)
//
// Real Base mainnet vectors from the anchor-x402 settle-race test of
// 2026-12-15 (our own test wallet paying our own endpoint, $0.001 each), plus a
// stubbed-chain vector for the cancelAuthorization trap.

import assert from "node:assert/strict";
import { createPublicClient, http, pad } from "viem";
import { base } from "viem/chains";
import { paymentLanded } from "./paymentLanded.mjs";

const USDC = "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913";
const PAYER = "0x928932fC550ee636DFcC5BbD1f07fF11Ff7fb630";
const PAY_TO = "0x127462e296fAc1A7F5cF33bA57bB2f0FFf5cD0B6";
const PAID_TX = "0x71620c1a5f1934e3c4a8d84a337da544557f10b39d4e86759a4487e494b18084";
const PAID_NONCE = "0x15ac48fb98721a46b4f178f6d096cefcc0b36eeca1d10eae4fe181f3672f13fb";
const UNPAID_NONCE = "0x1587a9a0e31a93065a142cb839d1c578974c5a96952000a5df3e55e36a447f21";

const client = createPublicClient({ chain: base, transport: http(process.env.BASE_RPC || "https://base-rpc.publicnode.com") });
const { blockNumber } = await client.getTransactionReceipt({ hash: PAID_TX });
const win = { fromBlock: blockNumber - 1000n, toBlock: blockNumber + 1000n };
const p = { token: USDC, payer: PAYER, payTo: PAY_TO, minValue: 1000n, ...win };

let n = 0;
async function check(name, fn) { await fn(); n++; console.log("  ok  ", name); }

await check("paid authorization -> true", async () =>
  assert.equal(await paymentLanded(client, { ...p, nonce: PAID_NONCE }), true));
await check("never-settled authorization (refused, same burst) -> false", async () =>
  assert.equal(await paymentLanded(client, { ...p, nonce: UNPAID_NONCE }), false));
await check("paid, but less than minValue -> false", async () =>
  assert.equal(await paymentLanded(client, { ...p, nonce: PAID_NONCE, minValue: 1001n }), false));
await check("paid, but to someone else -> false", async () =>
  assert.equal(await paymentLanded(client, { ...p, nonce: PAID_NONCE, payTo: PAYER }), false));

// The cancelAuthorization trap, on a stubbed chain: the nonce is "used"
// (authorizationState would return true) but the only event is
// AuthorizationCanceled, so there is no AuthorizationUsed log to find.
const canceled = {
  getLogs: async () => [],  // the AuthorizationUsed filter matches nothing
  getTransactionReceipt: async () => { throw new Error("must not be reached"); },
};
await check("cancelled authorization (authorizationState true, no transfer) -> false", async () =>
  assert.equal(await paymentLanded(canceled, { ...p, nonce: pad("0xc0ffee") }), false));

// A reverted settlement must not count even if it emitted logs before reverting.
const reverted = {
  getLogs: async () => [{ transactionHash: PAID_TX }],
  getTransactionReceipt: async () => ({ status: "reverted", logs: [] }),
};
await check("reverted settlement -> false", async () =>
  assert.equal(await paymentLanded(reverted, { ...p, nonce: PAID_NONCE }), false));

// RPC failure must surface, never read as paid.
const down = { getLogs: async () => { throw new Error("rpc down"); } };
await check("RPC error -> throws (caller refunds nothing)", async () =>
  assert.rejects(paymentLanded(down, { ...p, nonce: PAID_NONCE })));

console.log(`\n${n} checks passed`);
