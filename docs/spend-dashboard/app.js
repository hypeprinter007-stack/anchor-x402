/*
 * anchor-x402 spending dashboard logic.
 * Real /v1/ledger/summary shape: totals {usdc,tx_count,...}, groups [{label,usdc,tx_count,...}],
 * daily [{date,usdc,tx_count}]. Report CSV: timestamp,tx_hash,recipient,service_id,
 * service_name,category,amount_usdc,direction.
 * Exposed for Node tests: parseCsv, summaryFromCsv, normalizeSummary, buildModel.
 */
(function (root, factory) {
  const api = factory();
  if (typeof module === "object" && module.exports) module.exports = api;
  root.SpendDashboard = api;
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  function esc(value) {
    return String(value == null ? "" : value)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  }

  function parseCsv(text) {
    const rows = [];
    let row = [], field = "", inQuotes = false;
    const s = String(text).replace(/^\uFEFF/, "");
    for (let i = 0; i < s.length; i++) {
      const c = s[i];
      if (inQuotes) {
        if (c === '"') {
          if (s[i + 1] === '"') { field += '"'; i++; }
          else inQuotes = false;
        } else field += c;
      } else if (c === '"') {
        inQuotes = true;
      } else if (c === ",") {
        row.push(field); field = "";
      } else if (c === "\n") {
        row.push(field); rows.push(row); row = []; field = "";
      } else if (c !== "\r") {
        field += c;
      }
    }
    if (field !== "" || row.length) { row.push(field); rows.push(row); }
    return rows.filter(r => r.some(c => c !== ""));
  }

  function headerIndex(head, ...names) {
    const wanted = names.map(n => n.toLowerCase());
    return head.findIndex(h => wanted.includes(String(h).trim().toLowerCase()));
  }

  function summaryFromCsv(text) {
    const rows = parseCsv(text);
    if (rows.length < 2) throw new Error("CSV needs a header and at least one data row");
    const head = rows[0].map(h => h.trim());
    const ts = headerIndex(head, "timestamp");
    const amount = headerIndex(head, "amount_usdc");
    const direction = headerIndex(head, "direction");
    const service = headerIndex(head, "service_name");
    const category = headerIndex(head, "category");
    const recipient = headerIndex(head, "recipient");
    if (ts < 0 || amount < 0) {
      throw new Error("CSV needs timestamp and amount_usdc columns (found: " + head.join(", ") + ")");
    }
    const txs = [];
    for (const r of rows.slice(1)) {
      if (r.every(c => c === "")) continue;
      const get = i => (i >= 0 && i < r.length ? r[i] : "");
      const timestamp = get(ts);
      const amount_usdc = Number(get(amount));
      if (!timestamp || !Number.isFinite(amount_usdc)) continue;
      const cat = get(category);
      const svc = get(service);
      const label = svc || (cat === "x402" ? "Unknown recipient" : "Other transfer");
      txs.push({
        timestamp,
        amount_usdc,
        direction: get(direction) || "outbound",
        service_name: svc,
        category: cat,
        recipient: get(recipient),
        label,
        date: timestamp.slice(0, 10),
      });
    }
    if (!txs.length) throw new Error("No usable rows found in CSV");

    const groups = new Map();
    const daily = new Map();
    let total = 0;
    const recipients = new Set();
    for (const t of txs) {
      total += t.amount_usdc;
      recipients.add(t.recipient || t.label);
      const g = groups.get(t.label) || { label: t.label, usdc: 0, tx_count: 0, recipient: t.recipient || "" };
      g.usdc += t.amount_usdc;
      g.tx_count += 1;
      groups.set(t.label, g);
      const d = daily.get(t.date) || { date: t.date, usdc: 0, tx_count: 0 };
      d.usdc += t.amount_usdc;
      d.tx_count += 1;
      daily.set(t.date, d);
    }
    return {
      wallet: "",
      chain: "base",
      range: { from: txs[0].timestamp, to: txs[txs.length - 1].timestamp },
      direction: "mixed",
      totals: {
        usdc: total.toFixed(6),
        tx_count: txs.length,
        unique_recipients: recipients.size,
        identified_pct: null,
      },
      groups: [...groups.values()].sort((a, b) => b.usdc - a.usdc),
      daily: [...daily.values()].sort((a, b) => a.date.localeCompare(b.date)),
      granularity: "day",
      registry_version: "",
      spec_version: "",
      source: "csv",
      transactions: txs,
    };
  }

  function normalizeSummary(data) {
    if (!data || typeof data !== "object") throw new Error("Summary must be a JSON object");
    if (!data.totals || typeof data.totals !== "object") {
      throw new Error("Not a ledger summary: missing totals object (expected totals.usdc and totals.tx_count)");
    }
    if (!Array.isArray(data.groups)) {
      throw new Error("Not a ledger summary: missing groups[]");
    }
    const groups = data.groups.map(g => ({
      label: g.label || g.service_name || g.recipient || "Unknown",
      usdc: Number(g.usdc || 0),
      tx_count: Number(g.tx_count || 0),
      recipient: g.recipient || "",
      service_id: g.service_id || null,
    }));
    const daily = (data.daily || []).map(d => ({
      date: d.date,
      usdc: Number(d.usdc || 0),
      tx_count: Number(d.tx_count || 0),
    }));
    const groupTx = groups.reduce((s, g) => s + g.tx_count, 0);
    return {
      wallet: data.wallet || "",
      chain: data.chain || "base",
      range: data.range || { from: "", to: "" },
      direction: data.direction || "outbound",
      totals: {
        usdc: Number(data.totals.usdc || 0),
        tx_count: Number(data.totals.tx_count ?? groupTx),
        unique_recipients: Number(data.totals.unique_recipients ?? 0),
        identified_pct: data.totals.identified_pct == null ? null : Number(data.totals.identified_pct),
      },
      groups,
      daily,
      granularity: data.granularity || "day",
      registry_version: data.registry_version || "",
      spec_version: data.spec_version || "",
      source: "summary",
      transactions: [],
    };
  }

  function buildModel(input) {
    if (typeof input === "string") {
      const text = input.trim();
      if (text.startsWith("{")) return normalizeSummary(JSON.parse(text));
      return summaryFromCsv(text);
    }
    if (input && Array.isArray(input.groups) && input.totals) return normalizeSummary(input);
    if (input && Array.isArray(input.transactions)) return summaryFromCsv(toCsv(input.transactions));
    throw new Error("Unsupported summary: expected a ledger summary object or CSV text");
  }

  function toCsv(txs) {
    const head = ["timestamp", "tx_hash", "recipient", "service_id", "service_name", "category", "amount_usdc", "direction"];
    const escCell = v => {
      const s = String(v == null ? "" : v);
      return /[",\n]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s;
    };
    return [head.join(","), ...txs.map(t => [t.timestamp, t.tx_hash || "", t.recipient || "", t.service_id || "", t.service_name || "", t.category || "", Number(t.amount_usdc).toFixed(6), t.direction || "outbound"].map(escCell).join(","))].join("\n");
  }

  function recurring(txs) {
    const m = new Map();
    for (const t of txs) {
      const k = t.label || t.service_name || t.recipient || "unknown";
      const cur = m.get(k) || { label: k, count: 0, total_usdc: 0 };
      cur.count += 1;
      cur.total_usdc += Number(t.amount_usdc || 0);
      m.set(k, cur);
    }
    return [...m.values()].filter(r => r.count > 1).sort((a, b) => b.count - a.count || b.total_usdc - a.total_usdc);
  }

  return { esc, parseCsv, summaryFromCsv, normalizeSummary, buildModel, recurring, toCsv };
});
