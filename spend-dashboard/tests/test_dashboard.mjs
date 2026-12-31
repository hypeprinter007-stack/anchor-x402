import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
require("../../docs/spend-dashboard/app.js");
const D = globalThis.SpendDashboard;

const summary = JSON.parse(readFileSync(new URL("../../docs/spend-dashboard/sample/summary.json", import.meta.url), "utf8"));
const model = D.normalizeSummary(summary);
assert.equal(model.totals.usdc, 128.42);
assert.equal(model.totals.tx_count, 87);
assert.equal(model.groups.length, 5);
assert.equal(model.groups[0].label, "x402 screen fees");
assert.equal(model.daily.length, 13);
assert.equal(model.granularity, "day");

const csv = readFileSync(new URL("../../docs/spend-dashboard/sample/transactions.csv", import.meta.url), "utf8");
const csvModel = D.summaryFromCsv(csv);
assert.equal(csvModel.totals.tx_count, 6);
assert.equal(Number(csvModel.totals.usdc).toFixed(2), "20.00");
const screenGroup = csvModel.groups.find(g => g.label === "x402 screen fees");
assert.equal(screenGroup.usdc, 1.50);
assert.equal(screenGroup.tx_count, 2);
assert.equal(csvModel.transactions[0].date.slice(0, 10), "2026-11-03");

const rec = D.recurring(csvModel.transactions);
assert.deepEqual(rec.map(r => r.label), ["model inference", "x402 screen fees"]);
assert.equal(rec[0].count, 2);
assert.equal(rec[0].total_usdc, 5.0);

assert.equal(D.esc("<img src=x onerror=alert(1)>"), "&lt;img src=x onerror=alert(1)&gt;");
assert.throws(() => D.normalizeSummary({ totals: { usdc: "1" } }), /groups/);
assert.throws(() => D.summaryFromCsv("date,amount_usdc\n2026-01-01,1.00"), /timestamp/);
assert.equal(D.buildModel(csv).totals.tx_count, 6);

const empty = D.normalizeSummary({
  wallet: "0x0000000000000000000000000000000000000000",
  chain: "base",
  range: { from: "2026-11-01T00:00:00Z", to: "2026-12-01T00:00:00Z" },
  direction: "outbound",
  totals: { usdc: "0.000000", tx_count: 0, unique_recipients: 0, identified_pct: 0 },
  groups: [],
  daily: [],
  granularity: "day",
});
assert.equal(empty.totals.usdc, 0);
assert.equal(empty.groups.length, 0);
assert.equal(empty.daily.length, 0);
assert.throws(() => D.summaryFromCsv("timestamp,amount_usdc\n"), /at least one data row/);
console.log("ok dashboard real-format fixtures");
