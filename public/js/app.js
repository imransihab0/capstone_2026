/**
 * The shell: wiring, health polling, view routing, and language.
 *
 * Deliberately plain: no framework, no build step, no bundler. The client is
 * served from the same origin as the API by the same FastAPI process, so a
 * defense demo is one command, and a field deployment has no toolchain to go
 * wrong.
 */

import { api, sessionId, readImage } from "./api.js";
import { TracePanel } from "./trace.js";
import { Chat } from "./chat.js";
import { renderPlan, renderAlerts, renderMarket, renderAudit, renderAbout } from "./panels.js";
import { t, apply as applyI18n, toggleLang, lang } from "./i18n.js";
import { renderMarkdown, extractTokens } from "./markdown.js";

const $ = (id) => document.getElementById(id);
const state = { view: "console", marketItem: null, health: null };
const SID = sessionId();

/* ==========================================================================
   Health pills
   ========================================================================== */
function pill(element, level, text, title) {
  element.dataset.state = level;
  element.querySelector("span").textContent = text;
  element.title = title;
}

async function refreshHealth() {
  let health;
  try {
    health = await api.health();
  } catch (error) {
    pill($("pill-db"), "down", "api", `The backend is not reachable: ${error.message}`);
    pill($("pill-agent"), "down", "agent", "The backend is not reachable.");
    pill($("pill-kb"), "down", "kb", "The backend is not reachable.");
    pill($("pill-ml"), "down", "ml", "The backend is not reachable.");
    return null;
  }
  state.health = health;

  // Database. "Connected" is only claimed when Convex actually answered; a
  // session running on the offline mirror must look different.
  const db = health.database || {};
  if (db.convex_connected && !db.degraded) {
    pill($("pill-db"), "up", "convex", `Convex connected — ${db.convex_url}`);
  } else if (db.active_store === "sqlite" && db.convex_configured) {
    pill(
      $("pill-db"),
      "warn",
      "offline db",
      `Convex is configured but not answering, so writes are going to the local mirror.\n${
        db.last_error || ""
      }`
    );
  } else {
    pill(
      $("pill-db"),
      "warn",
      "local db",
      "Convex is not configured; running on the local SQLite mirror."
    );
  }

  // Reasoning engine.
  const brain = health.intelligence || {};
  if (!brain.api_key_configured) {
    pill(
      $("pill-agent"),
      "down",
      "no key",
      "GEMINI_API_KEY is not set, so the agent will not answer rather than guess."
    );
  } else {
    const graph = brain.engine === "deterministic-graph";
    const last = brain.last_call || {};
    if (last.ok === false) {
      // The key authenticates but the last real call failed. Saying "up" here
      // would be the exact dishonesty the status bar exists to prevent.
      pill(
        $("pill-agent"),
        "warn",
        graph ? "graph" : "llm error",
        `The last call to Gemini failed, so answers fall back to the deterministic pipeline.\n\n${
          last.error || ""
        }`
      );
    } else {
      pill(
        $("pill-agent"),
        "up",
        graph ? "graph" : "gemini",
        graph
          ? "Deterministic Agent Graph: grounding nodes run in a fixed order and the model only writes the answer."
          : `Gemini tool-calling loop — ${brain.model}`
      );
    }
  }

  // Knowledge base.
  const kb = health.knowledge_base || {};
  if (kb.ready) {
    pill(
      $("pill-kb"),
      "up",
      `kb ${kb.chunks}`,
      `${kb.chunks} chunks from ${kb.documents} official documents:\n${(kb.sources || [])
        .slice(0, 20)
        .join("\n")}`
    );
  } else {
    pill(
      $("pill-kb"),
      "down",
      "kb empty",
      `No corpus ingested. Run: npm run ingest\n${kb.reason || ""}`
    );
  }

  // ML microservice — optional, so an outage is a warning, not a failure.
  const ml = health.ml_inference || {};
  pill(
    $("pill-ml"),
    ml.reachable ? "up" : "warn",
    "ml",
    ml.reachable
      ? `ML inference reachable at ${ml.url}`
      : `ML inference offline. The agent reports this rather than guessing a prediction.\n${
          ml.reason || ""
        }`
  );

  return health;
}

/* ==========================================================================
   Engine selector
   ========================================================================== */
async function loadEngines() {
  const select = $("engine");
  let options;
  try {
    options = await api.models();
  } catch {
    select.innerHTML = `<option value="">engine unavailable</option>`;
    return;
  }

  const groups = [];
  for (const model of options.models || []) {
    groups.push(
      `<option value="${model.id}"${
        model.id === options.current_model ? " selected" : ""
      } title="${(model.note || "").replace(/"/g, "&quot;")}">${model.label}</option>`
    );
  }
  if ((options.also_available || []).length) {
    groups.push(
      `<optgroup label="also available to this key">${options.also_available
        .map((model) => `<option value="${model.id}">${model.id}</option>`)
        .join("")}</optgroup>`
    );
  }
  select.innerHTML = groups.join("");
  noteEngine(options.current_model, options.graph_engine_id);

  select.addEventListener("change", async () => {
    const chosen = select.value;
    try {
      await api.setModel(chosen);
      noteEngine(chosen, options.graph_engine_id);
      await refreshHealth();
      chat.notify(
        chosen === options.graph_engine_id
          ? "Switched to the deterministic Agent Graph."
          : `Switched to ${chosen}.`,
        "good"
      );
    } catch (error) {
      chat.notify(`Could not switch engine: ${error.message}`, "bad");
    }
  });
}

function noteEngine(model, graphId) {
  $("engine-note").textContent =
    model === graphId ? "fixed pipeline · no tool choice" : `tool-calling · ${model}`;
}

/* ==========================================================================
   Views
   ========================================================================== */
async function showView(name) {
  state.view = name;
  for (const section of document.querySelectorAll(".view")) {
    section.dataset.active = String(section.dataset.view === name);
  }
  for (const button of document.querySelectorAll(".rail button")) {
    button.setAttribute("aria-current", String(button.dataset.view === name));
  }

  if (name === "plan") {
    await renderAlerts($("alerts-mount"), SID);
    await renderPlan($("plan-mount"), SID);
  } else if (name === "market") {
    await renderMarket($("market-mount"), state);
  } else if (name === "audit") {
    await renderAudit($("audit-mount"), SID);
  } else if (name === "about") {
    await renderAbout($("about-mount"));
  }
}

/* ==========================================================================
   Opening suggestions
   ========================================================================== */
function renderSuggestions() {
  const mount = $("suggestions");
  if (!mount) return;
  mount.innerHTML = "";
  for (const [tag, message] of t("suggestions")) {
    const button = document.createElement("button");
    button.className = "suggestion";
    button.type = "button";
    button.innerHTML = `<i></i><span></span>`;
    button.querySelector("i").textContent = tag;
    button.querySelector("span").textContent = message;
    button.addEventListener("click", () => submit(message));
    mount.append(button);
  }
}

/* ==========================================================================
   Composer
   ========================================================================== */
const trace = new TracePanel($("trace-body"), $("trace-count"));
const chat = new Chat({
  thread: $("thread"),
  trace,
  shortcuts: $("shortcuts"),
  toast: $("toasts"),
  confirmDialog: $("confirm"),
  sessionId: SID,
});

let pendingImage = null;

function setImage(dataUrl) {
  pendingImage = dataUrl;
  const box = $("attachment");
  box.dataset.shown = String(Boolean(dataUrl));
  if (dataUrl) $("attachment-thumb").src = dataUrl;
}

async function submit(message) {
  const field = $("prompt");
  const text = message !== undefined ? message : field.value;
  if (!text.trim() && !pendingImage) return;

  field.value = "";
  field.style.height = "auto";
  $("send").disabled = true;

  const image = pendingImage;
  setImage(null);

  await chat.send(text, image);
  $("send").disabled = false;

  // The plan and the alerts may have changed; refresh whichever is on screen.
  if (state.view === "plan") await showView("plan");
  if (state.view === "audit") await showView("audit");
  await refreshHealth();
}

/* ==========================================================================
   Boot
   ========================================================================== */
function wire() {
  applyI18n();
  renderSuggestions();

  chat.onSend = (message) => submit(message);

  // Rail / tab bar.
  for (const button of document.querySelectorAll(".rail button")) {
    button.addEventListener("click", () => showView(button.dataset.view));
  }

  // Composer.
  const field = $("prompt");
  field.addEventListener("input", () => {
    field.style.height = "auto";
    field.style.height = `${Math.min(field.scrollHeight, 160)}px`;
  });
  field.addEventListener("keydown", (event) => {
    // Enter sends; Shift+Enter is a newline. On a phone the on-screen keyboard
    // sends its own newline, so only treat a real Enter key as submit.
    if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
      event.preventDefault();
      submit();
    }
  });
  $("send").addEventListener("click", () => submit());

  // Photo attachment.
  $("attach").addEventListener("click", () => $("file").click());
  $("file").addEventListener("change", async (event) => {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    try {
      setImage(await readImage(file));
    } catch (error) {
      chat.notify(error.message, "bad");
    }
  });
  $("attachment-clear").addEventListener("click", () => setImage(null));

  // Trace panel, on narrow screens.
  $("trace-toggle").addEventListener("click", () => {
    const panel = $("trace");
    panel.dataset.open = String(panel.dataset.open !== "true");
  });
  $("trace-hide").addEventListener("click", () => {
    $("trace").dataset.open = "false";
  });

  // Language.
  $("lang").addEventListener("click", () => {
    const next = toggleLang();
    $("lang").innerHTML =
      next === "en" ? "<b>EN</b>&nbsp;/&nbsp;বাং" : "EN&nbsp;/&nbsp;<b>বাং</b>";
    renderSuggestions();
    showView(state.view);
  });
  $("lang").innerHTML =
    lang() === "en" ? "<b>EN</b>&nbsp;/&nbsp;বাং" : "EN&nbsp;/&nbsp;<b>বাং</b>";

  $("audit-refresh").addEventListener("click", () => showView("audit"));
}

/** Replay a previous conversation so a reload does not lose the thread. */
async function restore() {
  try {
    const { messages } = await api.history(SID);
    if (!messages || !messages.length) return;
    chat.hideOpening();
    for (const message of messages) {
      const { visible } = extractTokens(message.content || "");
      if (!visible) continue;
      chat.addMessage(message.role === "user" ? "user" : "assistant", renderMarkdown(visible));
    }
    const { traces } = await api.trace(SID);
    if (traces && traces.length) trace.replay(traces);
  } catch {
    /* a fresh session, or the backend is still starting */
  }
}

async function boot() {
  wire();
  await Promise.all([refreshHealth(), loadEngines()]);
  await restore();

  // Re-check health periodically: a dropped Convex uplink should surface in
  // the status bar, not in a silent fallback.
  setInterval(refreshHealth, 30_000);

  if ("serviceWorker" in navigator) {
    navigator.serviceWorker.register("sw.js").catch(() => {
      /* offline caching is an enhancement, never a requirement */
    });
  }
}

boot();
