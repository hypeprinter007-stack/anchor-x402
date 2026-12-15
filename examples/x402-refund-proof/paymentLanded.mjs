// Prove an x402 `exact` (EIP-3009) payment actually moved funds to you.
//
// Use it before any refund, credit, or "paid" bookkeeping. A middleware or
// facilitator success response, your own database, and
// `authorizationState(payer, nonce)` are all NOT proof:
// `cancelAuthorization(payer, nonce, sig)` marks a nonce used without moving
// any money, so a payer can let a payment fail, cancel it for a fraction of a
// cent of gas, and still pass a nonce-only check.
//
// What holds: the AuthorizationUsed(payer, nonce) event (emitted only by
// transferWithAuthorization / receiveWithAuthorization) in a successful
// transaction that also carries Transfer(payer -> payTo, value >= minValue)
// on the same token.

import { parseAbiItem, parseEventLogs, erc20Abi } from "viem";

const AUTHORIZATION_USED = parseAbiItem(
  "event AuthorizationUsed(address indexed authorizer, bytes32 indexed nonce)",
);

const same = (a, b) => a.toLowerCase() === b.toLowerCase();

/**
 * @param client  viem PublicClient for the payment's chain
 * @param p.token      token contract (e.g. USDC)
 * @param p.payer      authorization.from
 * @param p.payTo      your receiving address
 * @param p.nonce      authorization.nonce (bytes32 hex)
 * @param p.minValue   bigint, the least that must have arrived (e.g. the refund amount)
 * @param p.fromBlock  bigint, search window start (just before the request)
 * @param p.toBlock    bigint, search window end (settlement lands within the request; add margin)
 * @returns true only if the transfer provably happened. Throws on RPC errors:
 *          callers must treat a throw as "unknown" and refund nothing.
 */
export async function paymentLanded(client, { token, payer, payTo, nonce, minValue, fromBlock, toBlock }) {
  const used = await client.getLogs({
    address: token,
    event: AUTHORIZATION_USED,
    args: { authorizer: payer, nonce },
    fromBlock,
    toBlock,
  });
  for (const log of used) {
    const receipt = await client.getTransactionReceipt({ hash: log.transactionHash });
    if (receipt.status !== "success") continue;
    const transfers = parseEventLogs({ abi: erc20Abi, logs: receipt.logs, eventName: "Transfer" });
    if (transfers.some((t) => same(t.address, token) && same(t.args.from, payer)
        && same(t.args.to, payTo) && t.args.value >= minValue)) {
      return true;
    }
  }
  return false;
}
