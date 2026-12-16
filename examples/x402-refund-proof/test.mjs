// node test.mjs  (uses a public Base RPC; set BASE_RPC to override)
//
// Real Base mainnet vectors from the anchor-x402 settle-race test of
// 2026-12-15 (our own test wallet paying our own endpoint, $0.001 each), a real
// cancelAuthorization by the same wallet, and two stubbed failure modes.

import assert from "node:assert/strict";
import { createPublicClient, http } from "viem";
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

// The cancelAuthorization trap, on real chain data: the same test wallet
// cancelled this nonce on-chain (tx below). authorizationState() now says
// "used", yet no money moved, so paymentLanded() must say false.
const CANCEL_TX = "0x874b29d0d1fb1258afef5cbf60469dd0640e967949278858d3399646f215e0e5";
const CANCELED_NONCE = "0x0f7842df95882faf25129933df192e74d5682f2beba32b42cf7ebb23db09910c";
const cancelBlock = (await client.getTransactionReceipt({ hash: CANCEL_TX })).blockNumber;
const head = await client.getBlockNumber();
const cancelTo = cancelBlock + 1000n < head ? cancelBlock + 1000n : head;
await check("cancelled authorization: authorizationState() is true (the trap)", async () =>
  assert.equal(await client.readContract({
    address: USDC, functionName: "authorizationState", args: [PAYER, CANCELED_NONCE],
    abi: [{ name: "authorizationState", type: "function", stateMutability: "view",
            inputs: [{ type: "address" }, { type: "bytes32" }], outputs: [{ type: "bool" }] }],
  }), true));
await check("...but paymentLanded() is false", async () =>
  assert.equal(await paymentLanded(client, {
    ...p, nonce: CANCELED_NONCE, fromBlock: cancelBlock - 1000n, toBlock: cancelTo,
  }), false));

// A reverted settlement must not count even if it emitted logs before reverting.
const reverted = {
  getLogs: async () => [{ transactionHash: PAID_TX }],
  getTransactionReceipt: async () => ({ status: "reverted", logs: [] }),
};
await check("reverted settlement -> false", async () =>
  assert.equal(await paymentLanded(reverted, { ...p, nonce: PAID_NONCE }), false));

// Batched tx: the authorization pays someone else (its own Transfer right
// after it), and a separate plain transfer to payTo appears later. The money
// arrived, but not from this authorization, so it does not count.
const OTHER = "0x000000000000000000000000000000000000bEEF";
const topic = (a) => "0x" + a.slice(2).toLowerCase().padStart(64, "0");
const TRANSFER = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef";
const xfer = (to, i) => ({ address: USDC, logIndex: i, data: "0x" + (1000n).toString(16).padStart(64, "0"),
  topics: [TRANSFER, topic(PAYER), topic(to)] });
const batched = {
  getLogs: async () => [{ transactionHash: PAID_TX, logIndex: 0 }],
  getTransactionReceipt: async () => ({ status: "success", logs: [xfer(OTHER, 1), xfer(PAY_TO, 2)] }),
};
await check("batched tx: authorization paid someone else, separate transfer to payTo -> false", async () =>
  assert.equal(await paymentLanded(batched, { ...p, nonce: PAID_NONCE }), false));

// RPC failure must surface, never read as paid.
const down = { getLogs: async () => { throw new Error("rpc down"); } };
await check("RPC error -> throws (caller refunds nothing)", async () =>
  assert.rejects(paymentLanded(down, { ...p, nonce: PAID_NONCE })));

console.log(`\n${n} checks passed`);
