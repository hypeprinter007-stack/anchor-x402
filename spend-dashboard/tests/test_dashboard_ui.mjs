import http from "node:http";
import { readFile } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../docs/spend-dashboard");
const types = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".json": "application/json", ".csv": "text/csv" };

const server = http.createServer(async (req, res) => {
  try {
    const rel = decodeURIComponent(new URL(req.url, "http://x").pathname);
    const file = path.join(root, rel === "/" ? "index.html" : rel);
    const body = await readFile(file);
    res.writeHead(200, { "content-type": types[path.extname(file)] || "application/octet-stream" });
    res.end(body);
  } catch {
    res.writeHead(404); res.end("not found");
  }
});
await new Promise(r => server.listen(8791, r));

const browser = await chromium.launch();
const page = await browser.newPage();
const errors = [];
page.on("pageerror", e => errors.push(String(e)));

await page.goto("http://127.0.0.1:8791/", { waitUntil: "networkidle" });
await page.click("#sample");
await page.waitForFunction(() => document.body.innerText.includes("128.42"));
const assertNoError = async (step) => {
  const msg = await page.locator("#error").innerText();
  if (msg) throw new Error(`${step}: ${msg}`);
};
await page.waitForLoadState("networkidle");
await assertNoError("sample");
if (await page.locator("#recurring tr").count() !== 2) throw new Error("sample should show 2 recurring services");
await page.setViewportSize({ width: 360, height: 800 });
const overflow = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
if (overflow > 0) throw new Error(`page overflows a phone screen by ${overflow}px`);
const text = await page.locator("body").innerText();
if (!text.includes("x402 screen fees")) throw new Error("missing group label");
if (!text.includes("Other transfer")) throw new Error("missing Other transfer label");
if (!text.includes("model inference")) throw new Error("missing daily/group label");
if (errors.length) throw new Error("page errors: " + errors.join("; "));

// Load a real-format CSV with an escaped-looking label and check it renders as text.
const csv = "timestamp,tx_hash,recipient,service_id,service_name,category,amount_usdc,direction\n" +
  "2026-11-01T00:00:00Z,0x1,0xabc,,evil <img src=x onerror=alert(1)>,x402,1.00,outbound\n";
await page.setInputFiles("#file", { name: "real.csv", mimeType: "text/csv", buffer: Buffer.from(csv) });
await page.waitForFunction(() => document.body.innerText.includes("evil <img src=x"));
const txt2 = await page.locator("body").innerText();
await assertNoError("csv");
if (!txt2.includes("evil <img src=x")) throw new Error("escaped label not shown");

const emptySummary = {
  wallet: "0x0000000000000000000000000000000000000000",
  chain: "base",
  range: { from: "2026-11-01T00:00:00Z", to: "2026-12-01T00:00:00Z" },
  direction: "outbound",
  totals: { usdc: "0.000000", tx_count: 0, unique_recipients: 0, identified_pct: 0 },
  groups: [],
  daily: [],
  granularity: "day",
};
await page.setInputFiles("#file", { name: "empty.json", mimeType: "application/json", buffer: Buffer.from(JSON.stringify(emptySummary)) });
await page.waitForFunction(() => document.body.innerText.includes("0.00"));
const txt3 = await page.locator("body").innerText();
await assertNoError("empty summary");
if (!txt3.includes("No category rows")) throw new Error("empty summary did not show the no-rows state");

console.log("ok dashboard UI: real-format sample + CSV + escaped labels + empty state");
await browser.close();
server.close();
