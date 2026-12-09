/**
 * The data views: season plan, fair-price market, audit trail, and how-it-works.
 *
 * These read the same endpoints the agent writes through, so they are a second,
 * independent look at the stored state — useful at a defense, where "the model
 * said so" and "the database says so" need to be distinguishable.
 *
 * Plan and financial shapes are read defensively. The planner and financial
 * engine are allowed to evolve their output; a panel that hard-codes one key
 * name would start silently rendering blanks instead of failing loudly.
 */

import { api } from "./api.js";
import { escapeHtml } from "./markdown.js";
import { t } from "./i18n.js";

const BDT = new Intl.NumberFormat("en-BD", { maximumFractionDigits: 0 });
const num = (value, digits = 2) =>
  typeof value === "number" && Number.isFinite(value)
    ? value.toLocaleString("en-BD", { maximumFractionDigits: digits })
    : "—";
const taka = (value) =>
  typeof value === "number" && Number.isFinite(value) ? `৳${BDT.format(value)}` : "—";

/** First present key out of several candidate names. */
function pick(object, ...keys) {
  if (!object || typeof object !== "object") return undefined;
  for (const key of keys) {
    if (object[key] !== undefined && object[key] !== null) return object[key];
  }
  return undefined;
}

function emptyState(title, hint) {
  return `<div class="empty"><b>${escapeHtml(title)}</b>${escapeHtml(hint)}</div>`;
}

function kpi(label, value, note, tone) {
  return `<div class="card kpi"${tone ? ` data-tone="${tone}"` : ""}>
    <div class="k-label">${escapeHtml(label)}</div>
    <div class="k-value">${value}</div>
    ${note ? `<div class="k-note">${escapeHtml(note)}</div>` : ""}
  </div>`;
}

/* ==========================================================================
   Season plan
   ========================================================================== */
export async function renderPlan(mount, sessionId) {
  let plan = null;
  try {
    plan = await api.plan(sessionId);
  } catch (error) {
    if (error.status !== 404) {
      mount.innerHTML = emptyState("Could not load the plan", error.message);
      return;
    }
  }

  if (!plan) {
    mount.innerHTML = emptyState(t("noPlan"), t("noPlanHint"));
    return;
  }

  const crop = pick(plan, "crop", "crop_key", "crop_name") || "crop";
  const cropLabel = String(crop).replace(/_/g, " ");
  const finance = pick(plan, "financials", "finance", "projection") || plan;

  const parts = [];

  // --- headline figures -------------------------------------------------
  const net = pick(finance, "net_profit_bdt", "net_profit", "net_bdt");
  const roi = pick(finance, "roi_pct", "roi", "roi_percent");
  const cost = pick(finance, "total_cost_bdt", "total_cost");
  const breakEven = pick(
    finance,
    "breakeven_price_bdt_per_kg",
    "break_even_price_per_kg",
    "break_even_bdt_per_kg"
  );
  const yieldKg = pick(finance, "expected_yield_kg", "yield_kg");

  const tiles = [];
  if (net !== undefined) {
    tiles.push(
      kpi("Net return", taka(net), "Revenue minus itemised costs", net >= 0 ? "good" : "bad")
    );
  }
  if (roi !== undefined) tiles.push(kpi("ROI", `${num(roi, 1)}<small>%</small>`, "On total cost"));
  if (cost !== undefined) tiles.push(kpi("Total cost", taka(cost), "All inputs, labour and transport"));
  if (breakEven !== undefined) {
    tiles.push(kpi("Break-even", `${taka(breakEven)}<small>/kg</small>`, "Sell above this to profit"));
  }
  if (yieldKg !== undefined) {
    tiles.push(kpi("Expected yield", `${num(yieldKg, 0)}<small> kg</small>`, "At the modelled yield"));
  }
  if (revenue !== undefined) {
    tiles.push(kpi("Expected revenue", taka(revenue), "Yield at the catalog farm-gate price"));
  }
  // The budget is the farmer's binding constraint, so a shortfall is stated
  // outright rather than left to be inferred from cost minus budget.
  if (budget) {
    const fits = finance.within_budget === true;
    tiles.push(
      kpi(
        fits ? "Within budget" : "Over budget",
        taka(Math.abs(budgetGap ?? 0)),
        fits
          ? `Your ${taka(budget)} budget covers this, with this much to spare.`
          : `This costs more than your ${taka(budget)} budget. A smaller area or a cheaper crop would fit.`,
        fits ? "good" : "warn"
      )
    );
  }

  parts.push(`<div class="view-head" style="margin-bottom:12px">
      <div><h1 style="font-size:17px;text-transform:capitalize">${escapeHtml(cropLabel)}</h1>
      <p>${escapeHtml(
        [
          pick(plan, "area_acres") ? `${num(pick(plan, "area_acres"), 2)} acre` : "",
          pick(plan, "soil_type") || "",
          pick(plan, "season") || "",
          pick(plan, "start_date") ? `sow ${pick(plan, "start_date")}` : "",
          pick(plan, "harvest_date") ? `harvest ${pick(plan, "harvest_date")}` : "",
        ]
          .filter(Boolean)
          .join(" · ")
      )}</p></div>
    </div>`);

  if (tiles.length) parts.push(`<div class="grid">${tiles.join("")}</div>`);

  // --- dated calendar ---------------------------------------------------
  // The planner emits `stages`; the other names are tolerated in case it changes.
  const calendar = pick(plan, "stages", "calendar", "timeline", "schedule", "activities");
  if (Array.isArray(calendar) && calendar.length) {
    const events = calendar
      .map((item) => {
        if (!item || typeof item !== "object") return "";
        const when = pick(item, "date", "day", "when") ?? "";
        const what = pick(item, "stage", "activity", "task", "action") ?? "";
        const why = pick(item, "action", "note", "detail", "why");
        return `<div class="event">
          <div class="e-date">${escapeHtml(String(when))}</div>
          <div class="e-mark"></div>
          <div class="e-what"><b>${escapeHtml(String(what))}</b>${
            why && why !== what ? `<span>${escapeHtml(String(why))}</span>` : ""
          }</div>
        </div>`;
      })
      .join("");
    parts.push(
      `<div class="section"><h2>Dated calendar</h2><div class="card"><div class="timeline">${events}</div></div></div>`
    );
  }

  // --- itemised costs ---------------------------------------------------
  const costs = pick(finance, "cost_breakdown_bdt", "costs_bdt", "cost_items", "costs");
  const revenue = pick(finance, "expected_revenue_bdt", "revenue_bdt");
  const budget = pick(finance, "budget_bdt");
  const budgetGap = pick(finance, "budget_gap_bdt");
  if (costs && typeof costs === "object" && !Array.isArray(costs)) {
    const rows = Object.entries(costs)
      .filter(([, value]) => typeof value === "number")
      .sort((a, b) => b[1] - a[1])
      .map(
        ([key, value]) =>
          `<tr><td style="text-transform:capitalize">${escapeHtml(
            key.replace(/_/g, " ")
          )}</td><td class="n">${taka(value)}</td></tr>`
      )
      .join("");
    if (rows) {
      parts.push(`<div class="section"><h2>Itemised cost</h2>
        <div class="table-scroll"><table class="data">
          <thead><tr><th>Item</th><th class="n">Amount</th></tr></thead>
          <tbody>${rows}</tbody>
        </table></div></div>`);
    }
  }

  // --- provenance -------------------------------------------------------
  parts.push(`<div class="section"><h2>Provenance</h2><div class="card"><dl class="kv">
      <dt>Calendar</dt><dd>Computed and validated by the Python season planner — not written by the language model.</dd>
      <dt>Costing</dt><dd>Deterministic financial engine over the seeded crop catalog.</dd>
      <dt>Stored in</dt><dd>Convex <code>seasonPlans</code>, keyed to this session.</dd>
    </dl></div></div>`);

  mount.innerHTML = parts.join("");
}

/* ==========================================================================
   Weather alerts
   ========================================================================== */
export async function renderAlerts(mount, sessionId) {
  let payload;
  try {
    payload = await api.alerts(sessionId);
  } catch {
    mount.innerHTML = "";
    return;
  }
  const alerts = payload && Array.isArray(payload.alerts) ? payload.alerts : [];
  if (!alerts.length) {
    mount.innerHTML = "";
    return;
  }
  mount.innerHTML = `<div class="alerts">${alerts
    .map((alert) => {
      const severity = pick(alert, "severity", "level") || "info";
      return `<div class="alert" data-severity="${escapeHtml(String(severity))}">
        <div class="a-body">
          <b>${escapeHtml(String(pick(alert, "message", "title", "text") ?? ""))}</b>
          <span>${escapeHtml(String(pick(alert, "suggestion", "action", "advice") ?? ""))}</span>
        </div>
        <div class="a-when">${escapeHtml(
          String(pick(alert, "date", "dateTrigger", "date_trigger") ?? "")
        )}</div>
      </div>`;
    })
    .join("")}</div>`;
}

/* ==========================================================================
   Fair-price market
   ========================================================================== */
const STATUS_NOTE = {
  fair: "In line with the median of comparable offers.",
  overpriced: "More than 25% above the median for this product.",
  suspiciously_low:
    "More than 40% below the median — verify the seal before buying. Adulterated and counterfeit stock prices like this.",
  unverified: "Not enough comparable offers to benchmark.",
};

export async function renderMarket(mount, state) {
  mount.innerHTML = `<p class="trace-empty">Loading the input catalog…</p>`;

  let catalog;
  try {
    catalog = await api.inputs();
  } catch (error) {
    mount.innerHTML = emptyState("Could not load input prices", error.message);
    return;
  }

  // /api/inputs wraps the grouped catalog under `catalog`, alongside the
  // disclaimer and currency. Unwrap it, tolerating a bare object too.
  const grouped = catalog && catalog.catalog ? catalog.catalog : catalog;
  const items = [];
  for (const [category, entries] of Object.entries(grouped || {})) {
    if (category.startsWith("_") || typeof entries !== "object" || entries === null) continue;
    for (const [key, spec] of Object.entries(entries)) {
      if (!spec || typeof spec !== "object") continue;
      items.push({
        key,
        category,
        name: pick(spec, "name", "display") || key.replace(/_/g, " "),
        unit: pick(spec, "unit") || "",
        price: pick(spec, "price", "price_bdt"),
      });
    }
  }

  if (!items.length) {
    mount.innerHTML = emptyState(
      "No input catalog",
      "The seeded price catalog could not be read from the backend."
    );
    return;
  }

  const selected = state.marketItem && items.some((i) => i.key === state.marketItem)
    ? state.marketItem
    : items[0].key;
  state.marketItem = selected;

  const categories = [...new Set(items.map((item) => item.category))];
  const options = categories
    .map(
      (category) =>
        `<optgroup label="${escapeHtml(category)}">` +
        items
          .filter((item) => item.category === category)
          .map(
            (item) =>
              `<option value="${escapeHtml(item.key)}"${
                item.key === selected ? " selected" : ""
              }>${escapeHtml(item.name)}</option>`
          )
          .join("") +
        "</optgroup>"
    )
    .join("");

  mount.innerHTML = `
    <div class="section">
      <h2>Compare an input</h2>
      <div class="card" style="display:flex;gap:12px;align-items:center;flex-wrap:wrap">
        <label class="sr-only" for="market-pick">Input</label>
        <select class="control" id="market-pick" style="max-width:280px">${options}</select>
        <span class="mono" style="font-size:11px;color:var(--ink-faint)">
          price per common unit = (listed price + delivery) ÷ pack size
        </span>
      </div>
    </div>
    <div id="market-table"></div>`;

  const picker = mount.querySelector("#market-pick");
  const tableMount = mount.querySelector("#market-table");

  const draw = async (key) => {
    state.marketItem = key;
    const item = items.find((i) => i.key === key);
    tableMount.innerHTML = `<p class="trace-empty">Normalising offers…</p>`;

    // The seeded catalog is the reference price; the marketplace offers come
    // from the agent's own fair-price comparison over the stored listings.
    let offers = [];
    try {
      const response = await fetch(
        `/api/market/offers?item=${encodeURIComponent(key)}`
      );
      if (response.ok) offers = (await response.json()).offers || [];
    } catch {
      offers = [];
    }

    if (!offers.length) {
      tableMount.innerHTML = emptyState(
        "No seller offers stored",
        `Reference price for ${item ? item.name : key}: ${taka(
          item && item.price
        )} per ${item ? item.unit : "unit"}. Seed the marketplace with: npm run seed`
      );
      return;
    }

    const rows = offers
      .map((offer) => {
        const status = offer.priceStatus || "unverified";
        return `<tr>
          <td>${escapeHtml(String(offer.seller?.name ?? "—"))}${
            offer.seller?.isVerified
              ? ' <span class="tag" data-tone="fair">verified</span>'
              : ""
          }</td>
          <td class="n">${num(offer.packSize, 2)} ${escapeHtml(String(offer.packUnit ?? ""))}</td>
          <td class="n">${taka(offer.price)}</td>
          <td class="n">${offer.deliveryCharge ? taka(offer.deliveryCharge) : "free"}</td>
          <td class="n"><b>${taka(offer.pricePerUnit)}</b>/${escapeHtml(
            String(offer.baseUnit ?? "")
          )}</td>
          <td><span class="tag" data-tone="${escapeHtml(status)}">${escapeHtml(
            status.replace(/_/g, " ")
          )}</span></td>
        </tr>`;
      })
      .join("");

    const flagged = offers.filter((o) => o.priceStatus && o.priceStatus !== "fair");

    tableMount.innerHTML = `
      <div class="section">
        <h2>${escapeHtml(item ? item.name : key)} — ranked by true unit price</h2>
        <div class="table-scroll"><table class="data">
          <thead><tr>
            <th>Seller</th><th class="n">Pack</th><th class="n">Listed</th>
            <th class="n">Delivery</th><th class="n">Per unit</th><th>Status</th>
          </tr></thead>
          <tbody>${rows}</tbody>
        </table></div>
      </div>
      ${
        flagged.length
          ? `<div class="section"><h2>Why these are flagged</h2><div class="card"><dl class="kv">${[
              ...new Set(flagged.map((o) => o.priceStatus)),
            ]
              .map(
                (status) =>
                  `<dt style="text-transform:capitalize">${escapeHtml(
                    status.replace(/_/g, " ")
                  )}</dt><dd>${escapeHtml(STATUS_NOTE[status] || "")}</dd>`
              )
              .join("")}</dl></div></div>`
          : ""
      }`;
  };

  picker.addEventListener("change", () => draw(picker.value));
  await draw(selected);
}

/* ==========================================================================
   Audit trail
   ========================================================================== */
export async function renderAudit(mount, sessionId) {
  mount.innerHTML = `<p class="trace-empty">Reading the audit trail…</p>`;
  let rows = [];
  try {
    rows = (await api.trace(sessionId)).traces || [];
  } catch (error) {
    mount.innerHTML = emptyState("Could not read the audit trail", error.message);
    return;
  }
  if (!rows.length) {
    mount.innerHTML = emptyState(t("noTrace"), t("noTraceHint"));
    return;
  }

  const failures = rows.filter((row) => row.outcome === "error").length;
  const latencies = rows
    .map((row) => row.latencyMs)
    .filter((ms) => typeof ms === "number")
    .sort((a, b) => a - b);
  const median = latencies.length
    ? latencies[Math.floor(latencies.length / 2)]
    : null;
  const turns = new Set(rows.map((row) => row.turnId)).size;

  const body = rows
    .slice()
    .reverse()
    .map((row) => {
      const when = row.timestamp
        ? new Date(row.timestamp).toLocaleTimeString([], {
            hour: "2-digit",
            minute: "2-digit",
            second: "2-digit",
          })
        : "—";
      return `<tr>
        <td class="n">${escapeHtml(when)}</td>
        <td><span class="mono" style="font-size:11px">${escapeHtml(String(row.node ?? ""))}</span></td>
        <td><span class="mono" style="font-size:11px">${escapeHtml(String(row.tool ?? ""))}</span></td>
        <td class="n">${row.latencyMs != null ? `${Math.round(row.latencyMs)} ms` : "—"}</td>
        <td><span class="tag" data-tone="${row.outcome === "error" ? "high" : "fair"}">${escapeHtml(
          String(row.outcome ?? "")
        )}</span></td>
      </tr>`;
    })
    .join("");

  mount.innerHTML = `
    <div class="grid">
      ${kpi("Tool calls", String(rows.length), "Logged this session")}
      ${kpi("Turns", String(turns), "Each groups one question's calls")}
      ${kpi("Median latency", median != null ? `${Math.round(median)}<small> ms</small>` : "—", "Per tool call")}
      ${kpi("Failures", String(failures), failures ? "Returned to the agent to retry" : "None", failures ? "warn" : "good")}
    </div>
    <div class="section">
      <h2>Calls, newest first</h2>
      <div class="table-scroll"><table class="data">
        <thead><tr><th class="n">Time</th><th>Node</th><th>Tool</th><th class="n">Latency</th><th>Outcome</th></tr></thead>
        <tbody>${body}</tbody>
      </table></div>
    </div>`;
}

/* ==========================================================================
   How it works
   ========================================================================== */
export async function renderAbout(mount) {
  let health = {};
  let tools = { tools: [], count: 0 };
  try {
    [health, tools] = await Promise.all([api.health(), api.tools()]);
  } catch {
    /* render what we can; the invariants do not depend on a live backend */
  }

  const invariants = [
    [
      "Zero LLM arithmetic",
      "Unit conversion, dose scaling, price normalisation and all costing run in unit-tested Python. The model receives results, never operands. 1 bigha is 33 decimals in most districts and 50 in Rajshahi and Dinajpur — a difference the engine knows and a model would guess.",
    ],
    [
      "Approved server-side tools only",
      `The model can call exactly ${
        tools.count || "—"
      } whitelisted functions and nothing else. No database handle, no filesystem, no shell, no arbitrary URL. Adding a capability is a reviewable code change, not a prompt edit.`,
    ],
    [
      "Traceable ground truth",
      "Every tool call is written to the audit trail with its arguments, its result and its latency, so any figure in an answer can be traced to the call that produced it and the document it came from.",
    ],
    [
      "Mandatory confirmation",
      "Nothing is charged or deleted without one explicit, current confirmation. The dispatcher enforces it, so the rule holds even if the prompt is ignored.",
    ],
  ];

  const pipeline = [
    ["IntakeNode", "Parses district, plot size, unit, soil, budget and season from the farmer's own words — deterministically, in both scripts."],
    ["GeoAndSoilNode", "Open-Meteo geocoding, then the SRDI soil texture raster and the BRRI/IRRI AWD suitability raster."],
    ["LiveWeatherNode", "A real 14-day Open-Meteo forecast. Every weather statement comes from here."],
    ["AgronomyRAGNode", "Vector search over the official corpus: BARC FRG, BRRI, SRDI, DAE, BBS and the DAM division price reports."],
    ["SuitabilityNode", "The project's trained models rank candidate crops — a statistical model, not a language model."],
    ["DeterministicMathNode", "The Python financial engine costs each candidate: inputs, yield, revenue, net, ROI, break-even."],
    ["SeasonPlanNode", "A validated dated calendar from land preparation to harvest."],
    ["PestRiskNode", "Pest and disease risk scored from growth stage against the live forecast."],
    ["SynthesisNode", "The model writes the answer with the tool surface removed — it can phrase the evidence, and nothing else."],
  ];

  mount.innerHTML = `
    <div class="section">
      <h2>Four invariants</h2>
      <div class="grid" style="grid-template-columns:repeat(auto-fit,minmax(260px,1fr))">
        ${invariants
          .map(
            ([title, text], index) =>
              `<div class="card"><div class="k-label">Invariant ${index + 1}</div>
               <b style="display:block;margin:6px 0 7px;font-size:14.5px">${escapeHtml(title)}</b>
               <span style="color:var(--ink-dim);font-size:13px">${escapeHtml(text)}</span></div>`
          )
          .join("")}
      </div>
    </div>

    <div class="section">
      <h2>The deterministic Agent Graph</h2>
      <div class="card"><div class="timeline">
        ${pipeline
          .map(
            ([node, what]) =>
              `<div class="event"><div class="e-date mono">${escapeHtml(
                node.replace("Node", "")
              )}</div><div class="e-mark"></div>
              <div class="e-what"><b>${escapeHtml(node)}</b><span>${escapeHtml(
                what
              )}</span></div></div>`
          )
          .join("")}
      </div></div>
      <p style="color:var(--ink-dim);font-size:13px;margin-top:10px">
        Switch the engine selector to <span class="mono">Deterministic Agent Graph</span> to run this pipeline,
        or to a Gemini model to let the agent choose its own tools. Both engines share the same whitelist and the
        same arithmetic, so the numbers must agree — which is the comparison worth running.
      </p>
    </div>

    <div class="section">
      <h2>Live dependencies</h2>
      <div class="card"><dl class="kv">
        <dt>Reasoning</dt><dd>${escapeHtml(
          `${health?.intelligence?.provider ?? "—"} · ${health?.intelligence?.model ?? "—"} (${
            health?.intelligence?.engine ?? "—"
          })`
        )}</dd>
        <dt>Database</dt><dd>${escapeHtml(
          health?.database?.convex_connected
            ? `Convex connected — ${health.database.convex_url ?? ""}`
            : `Convex not connected; running on the ${health?.database?.active_store ?? "local"} mirror`
        )}</dd>
        <dt>Knowledge base</dt><dd>${escapeHtml(
          `${health?.knowledge_base?.chunks ?? 0} chunks from ${
            health?.knowledge_base?.documents ?? 0
          } official documents`
        )}</dd>
        <dt>ML service</dt><dd>${escapeHtml(
          health?.ml_inference?.reachable
            ? `reachable at ${health.ml_inference.url}`
            : "offline — the agent reports this rather than guessing a prediction"
        )}</dd>
        <dt>Tools</dt><dd>${escapeHtml(String(tools.count ?? 0))} whitelisted${
          tools.write_tools ? `, ${tools.write_tools.length} of which mutate state` : ""
        }</dd>
      </dl></div>
    </div>

    <div class="section">
      <h2>The whitelist</h2>
      <div class="table-scroll"><table class="data">
        <thead><tr><th>Tool</th><th>Purpose</th><th>Writes?</th></tr></thead>
        <tbody>${(tools.tools || [])
          .map(
            (tool) =>
              `<tr><td><span class="mono" style="font-size:11.5px">${escapeHtml(
                tool.name
              )}</span></td>
              <td style="color:var(--ink-dim);font-size:12.5px">${escapeHtml(
                String(tool.description || "").split(".")[0]
              )}.</td>
              <td>${
                tool.mutates_state
                  ? '<span class="tag" data-tone="medium">writes</span>'
                  : '<span class="tag">read-only</span>'
              }</td></tr>`
          )
          .join("")}</tbody>
      </table></div>
    </div>

    <div class="section">
      <h2>Project</h2>
      <div class="card"><dl class="kv">
        <dt>Course</dt><dd>SE-331 Software Engineering Design Capstone</dd>
        <dt>Institution</dt><dd>Daffodil International University, Department of Software Engineering</dd>
        <dt>Group</dt><dd>17 · Supervisor: Md. Rashedul Alam</dd>
      </dl></div>
    </div>`;
}
