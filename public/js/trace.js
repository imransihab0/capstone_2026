/**
 * The live agent trace.
 *
 * Tool calls are grouped by the pipeline node that made them, which is what
 * turns a flat log into something readable: under the deterministic engine the
 * groups are the graph's nodes in order, and under the ReAct engine they all
 * fall under one. Either way the reader sees what was consulted, in what
 * order, how long it took, and what came back.
 */

import { escapeHtml } from "./markdown.js";
import { t } from "./i18n.js";

/** Friendlier labels for the tools a farmer might actually read. */
const TOOL_LABELS = {
  geocode_location: "locate farm",
  lookup_soil_texture: "read soil map",
  lookup_awd_suitability: "read AWD map",
  get_weather_forecast: "live forecast",
  search_knowledge_base: "search corpus",
  web_search: "web search (unverified)",
  get_market_prices: "crop prices",
  get_input_prices: "input prices",
  convert_land_area: "convert land area",
  scale_official_rate: "scale official rate",
  compare_input_offers: "compare offers",
  cost_input_basket: "cost basket",
  compute_financials: "cost & profit",
  compute_livestock_financials: "livestock cost & profit",
  generate_season_plan: "build calendar",
  generate_livestock_plan: "build rearing calendar",
  assess_pest_risk: "pest risk",
  check_weather_alerts: "weather alerts",
  market_price_intelligence: "sell / store / wait",
  compare_suppliers: "compare dealers",
  predict_crop_suitability: "ML crop ranking",
  get_model_comparison: "ML benchmark",
  save_farm_profile: "save to memory",
  clear_farm_data: "delete farm data",
  "intake.extract": "parse your message",
  "vision.diagnose_leaf": "inspect photo",
  "gemini.render": "write the answer",
};

const label = (tool) => TOOL_LABELS[tool] || tool.replace(/_/g, " ");

function pretty(value) {
  if (value === null || value === undefined) return "—";
  if (typeof value === "string") {
    // Trace rows read back from the database arrive JSON-encoded.
    try {
      return JSON.stringify(JSON.parse(value), null, 1);
    } catch {
      return value;
    }
  }
  try {
    return JSON.stringify(value, null, 1);
  } catch {
    return String(value);
  }
}

/** Trim a long result so one verbose forecast cannot swamp the panel. */
function clamp(text, limit = 1600) {
  return text.length > limit
    ? `${text.slice(0, limit)}\n… (${text.length - limit} more characters)`
    : text;
}

export class TracePanel {
  constructor(bodyElement, countElement) {
    this.body = bodyElement;
    this.count = countElement;
    this.reset();
  }

  reset() {
    this.body.innerHTML = `<p class="trace-empty">${escapeHtml(t("traceEmpty"))}</p>`;
    this.nodes = new Map();
    this.calls = 0;
    this.statusLine = null;
    this.updateCount();
  }

  updateCount() {
    if (!this.count) return;
    this.count.textContent = this.calls ? `${this.calls} calls` : "";
  }

  /** Remove the empty-state text on the first real event. */
  clearPlaceholder() {
    const placeholder = this.body.querySelector(".trace-empty");
    if (placeholder) placeholder.remove();
  }

  /** Begin a fresh turn: keep previous turns visible, separated by a rule. */
  startTurn() {
    this.clearPlaceholder();
    this.nodes = new Map();
    if (this.body.children.length) {
      const rule = document.createElement("hr");
      rule.style.cssText =
        "border:0;border-top:1px dashed var(--line);margin:14px 0 12px";
      this.body.append(rule);
    }
  }

  nodeGroup(name) {
    const key = name || "AgentLoop";
    if (this.nodes.has(key)) return this.nodes.get(key);

    const wrap = document.createElement("div");
    wrap.className = "node";
    wrap.innerHTML = `<div class="node-name">${escapeHtml(key)}</div><div class="node-calls"></div>`;
    this.body.append(wrap);

    const group = wrap.querySelector(".node-calls");
    this.nodes.set(key, group);
    return group;
  }

  status(text) {
    this.clearPlaceholder();
    if (!this.statusLine || !this.statusLine.isConnected) {
      this.statusLine = document.createElement("p");
      this.statusLine.className = "trace-status";
    }
    this.statusLine.textContent = text;
    this.body.append(this.statusLine);
    this.scroll();
  }

  /** A call has started: render it as pending so latency is visibly accruing. */
  began(event) {
    this.clearPlaceholder();
    const group = this.nodeGroup(event.node);
    const call = document.createElement("div");
    call.className = "call";
    call.dataset.outcome = "running";
    call.dataset.tool = event.tool;
    call.innerHTML = `
      <button class="call-head" type="button">
        <span class="glyph">◌</span>
        <span class="tool">${escapeHtml(label(event.tool))}</span>
        <span class="ms">…</span>
      </button>
      <div class="call-detail"></div>`;
    call.querySelector(".call-head").addEventListener("click", () => {
      call.dataset.open = call.dataset.open === "true" ? "false" : "true";
    });
    group.append(call);
    this.scroll();
    return call;
  }

  /**
   * A call has finished. Fills in the pending row for the same tool when there
   * is one, so a `tool_call`/`tool_result` pair renders as one row rather than
   * two — and still renders correctly if only the result arrives (which is how
   * the graph's own nodes report).
   */
  finished(event) {
    this.clearPlaceholder();
    const group = this.nodeGroup(event.node);
    let call = [...group.querySelectorAll('.call[data-outcome="running"]')]
      .reverse()
      .find((node) => node.dataset.tool === event.tool);
    if (!call) call = this.began(event);

    const failed = event.outcome === "error";
    call.dataset.outcome = failed ? "error" : "success";
    call.querySelector(".glyph").textContent = failed ? "×" : "✓";
    call.querySelector(".ms").textContent =
      typeof event.ms === "number" ? `${Math.round(event.ms)} ms` : "";

    const detail = call.querySelector(".call-detail");
    detail.innerHTML = `
      <dl>
        <dt>arguments</dt><dd><pre>${escapeHtml(clamp(pretty(event.params), 600))}</pre></dd>
        <dt>${failed ? "error" : "result"}</dt><dd><pre>${escapeHtml(clamp(pretty(event.result)))}</pre></dd>
      </dl>`;

    // Failures open themselves: a silent error in a collapsed row is how a
    // broken demo gets mistaken for a working one.
    if (failed) call.dataset.open = "true";

    this.calls += 1;
    this.updateCount();
    this.scroll();
  }

  /** Render a trace read back from the database (the Audit view). */
  replay(rows) {
    this.body.innerHTML = "";
    this.nodes = new Map();
    this.calls = 0;
    if (!rows || !rows.length) {
      this.body.innerHTML = `<p class="trace-empty">${escapeHtml(t("traceEmpty"))}</p>`;
      this.updateCount();
      return;
    }
    let turn = null;
    for (const row of rows) {
      if (turn && row.turnId !== turn) {
        this.nodes = new Map();
        const rule = document.createElement("hr");
        rule.style.cssText =
          "border:0;border-top:1px dashed var(--line);margin:14px 0 12px";
        this.body.append(rule);
      }
      turn = row.turnId;
      this.finished({
        node: row.node,
        tool: row.tool,
        params: row.params,
        result: row.result,
        ms: row.latencyMs,
        outcome: row.outcome,
      });
    }
  }

  scroll() {
    this.body.scrollTop = this.body.scrollHeight;
  }
}

/** Source documents cited by a turn's knowledge-base calls, for the message footer. */
export function collectSources(events) {
  const sources = new Set();
  for (const event of events) {
    if (event.type !== "tool_result") continue;
    const result = event.result;
    if (!result || typeof result !== "object") continue;
    for (const chunk of result.retrieved_chunks || []) {
      if (chunk && chunk.source) sources.add(chunk.source);
    }
    if (result.source && typeof result.source === "string") sources.add(result.source);
  }
  return [...sources];
}
