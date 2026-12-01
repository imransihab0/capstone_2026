/**
 * The conversation: sending a turn, rendering the stream, and turning the
 * agent's control tokens into real controls.
 *
 * One rule shapes this file: the farmer never sees protocol. Tokens like
 * `[[CONFIRM_PAY:…]]` are stripped from the prose and re-rendered as buttons
 * and dialogs, and a payment token always opens a confirmation dialog rather
 * than acting — the confirmation gate is a UI guarantee as much as a backend
 * one.
 */

import { streamChat } from "./api.js";
import { renderMarkdown, extractTokens, escapeHtml } from "./markdown.js";
import { collectSources } from "./trace.js";
import { t } from "./i18n.js";

/** Sources that are explicitly not authoritative get a warning treatment. */
const isUnverified = (source) => /web \(unverified\)|unverified/i.test(source);

export class Chat {
  constructor({ thread, trace, shortcuts, toast, confirmDialog, sessionId }) {
    this.thread = thread;
    this.trace = trace;
    this.shortcutsMount = shortcuts;
    this.toast = toast;
    this.dialog = confirmDialog;
    this.sessionId = sessionId;
    this.busy = false;
    this.lastTurnEvents = [];
    this.shortcuts = this.loadShortcuts();
    this.onSend = null; // set by the shell, to send a follow-up message
    this.renderShortcuts();
  }

  /* ---------------------------------------------------------------- state */
  loadShortcuts() {
    try {
      const raw = localStorage.getItem("agrisense.shortcuts");
      const parsed = raw ? JSON.parse(raw) : [];
      return Array.isArray(parsed) ? parsed.slice(0, 8) : [];
    } catch {
      return [];
    }
  }

  saveShortcuts() {
    try {
      localStorage.setItem("agrisense.shortcuts", JSON.stringify(this.shortcuts));
    } catch {
      /* per-page-load only */
    }
  }

  renderShortcuts() {
    if (!this.shortcutsMount) return;
    this.shortcutsMount.innerHTML = "";
    for (const shortcut of this.shortcuts) {
      const button = document.createElement("button");
      button.className = "shortcut";
      button.type = "button";
      button.textContent = shortcut.label;
      button.title = shortcut.message;
      button.addEventListener("click", () => this.onSend?.(shortcut.message));
      this.shortcutsMount.append(button);
    }
  }

  /* ----------------------------------------------------------- rendering */
  hideOpening() {
    document.getElementById("opening")?.remove();
  }

  addMessage(role, html) {
    const who = role === "user" ? t("you") : t("agent");
    const element = document.createElement("article");
    element.className = "msg";
    element.dataset.role = role;
    element.innerHTML = `<div class="msg-who"><b>${escapeHtml(who)}</b></div>
      <div class="msg-body">${html}</div>`;
    this.thread.append(element);
    this.scroll();
    return element.querySelector(".msg-body");
  }

  scroll() {
    this.thread.scrollTop = this.thread.scrollHeight;
  }

  showWorking(text) {
    this.hideWorking();
    this.workingEl = document.createElement("div");
    this.workingEl.className = "working";
    this.workingEl.innerHTML = `<span class="bars"><i></i><i></i><i></i></span><span></span>`;
    this.workingEl.querySelector("span:last-child").textContent = text || `${t("working")}…`;
    this.thread.append(this.workingEl);
    this.scroll();
  }

  updateWorking(text) {
    if (this.workingEl) this.workingEl.querySelector("span:last-child").textContent = text;
    else this.showWorking(text);
  }

  hideWorking() {
    this.workingEl?.remove();
    this.workingEl = null;
  }

  notify(message, tone = "") {
    const element = document.createElement("div");
    element.className = "toast";
    if (tone) element.dataset.tone = tone;
    element.textContent = message;
    this.toast.append(element);
    setTimeout(() => element.remove(), 6000);
  }

  /* -------------------------------------------------------------- sending */
  async send(message, imageDataUrl) {
    const text = (message || "").trim();
    if ((!text && !imageDataUrl) || this.busy) return;

    this.busy = true;
    this.hideOpening();
    // Citations are drawn from this turn's tool results, so the turn's events
    // are collected as they arrive rather than reconstructed afterwards.
    this.lastTurnEvents = [];

    const shown = text || "(photo)";
    this.addMessage("user", renderMarkdown(shown));
    if (imageDataUrl) {
      const body = this.thread.lastElementChild.querySelector(".msg-body");
      const img = document.createElement("img");
      img.src = imageDataUrl;
      img.alt = "The photo you sent";
      img.style.cssText = "max-width:220px;margin-top:8px;display:block";
      body.append(img);
    }

    this.trace.startTurn();
    this.showWorking();

    const events = [];
    try {
      const terminal = await streamChat({
        sessionId: this.sessionId,
        message: text,
        imageDataUrl,
        onEvent: (event) => {
          events.push(event);
          this.lastTurnEvents.push(event);
          this.handleEvent(event);
        },
      });
      this.hideWorking();
      if (!terminal) {
        this.addMessage(
          "assistant",
          renderMarkdown(
            "The connection ended before I finished answering. Nothing was saved for this turn — please ask again."
          )
        );
      }
    } catch (error) {
      this.hideWorking();
      this.addMessage(
        "assistant",
        renderMarkdown(
          `I could not reach the server (${error.message}). Your saved data is safe — please try again.`
        )
      );
    } finally {
      this.busy = false;
    }
    return events;
  }

  handleEvent(event) {
    switch (event.type) {
      case "status":
        this.updateWorking(event.text);
        this.trace.status(event.text);
        break;

      case "tool_call":
        this.trace.began(event);
        break;

      case "tool_result":
        this.trace.finished(event);
        break;

      case "final":
        this.renderFinal(event);
        break;

      case "error":
        this.hideWorking();
        this.addMessage(
          "assistant",
          renderMarkdown(
            `${event.text || "Something went wrong."}${
              event.detail ? `\n\n\`${event.detail}\`` : ""
            }`
          )
        );
        break;

      default:
        break;
    }
  }

  renderFinal(event) {
    this.hideWorking();
    const { visible, tokens } = extractTokens(event.content || "");
    const body = this.addMessage("assistant", renderMarkdown(visible));

    // Citations, drawn from what the knowledge-base calls actually returned —
    // never from the model claiming a source.
    const sources = collectSources(this.lastTurnEvents || []);
    if (sources.length) {
      const strip = document.createElement("div");
      strip.className = "sources";
      strip.innerHTML =
        `<span class="label">${escapeHtml(t("sources"))}</span>` +
        sources
          .map(
            (source) =>
              `<span class="source"${
                isUnverified(source) ? ' data-unverified="true"' : ""
              }>${escapeHtml(source)}</span>`
          )
          .join("");
      body.append(strip);
    }

    this.renderTokens(body, tokens);

    // An honest stop deserves a visible explanation.
    const notes = {
      max_iterations: "The agent stopped at its tool-call limit rather than guess.",
      timeout: "The agent stopped at its time limit rather than guess.",
      api_error: "The reasoning service returned an error, so the agent stopped.",
      not_configured: "No API key is configured for the reasoning engine.",
      no_llm_renderer:
        "Written straight from the computed evidence — the language model was unavailable.",
      synthesis_failed:
        "Written straight from the computed evidence — the language model failed to respond.",
    };
    if (notes[event.stop_reason]) {
      const note = document.createElement("p");
      note.className = "trace-status";
      note.style.marginTop = "10px";
      note.textContent = notes[event.stop_reason];
      body.append(note);
    }

    this.scroll();
  }

  renderTokens(body, tokens) {
    if (!tokens.length) return;
    const chips = document.createElement("div");
    chips.className = "chips";
    let used = false;

    for (const { kind, parts } of tokens) {
      if (kind === "BUTTON") {
        const [label, message] = parts;
        if (!label || !message) continue;
        const chip = document.createElement("button");
        chip.className = "chip";
        chip.type = "button";
        chip.textContent = label;
        chip.addEventListener("click", () => {
          if (message === "__FILE_PICKER__") document.getElementById("file")?.click();
          else this.onSend?.(message);
        });
        chips.append(chip);
        used = true;
      } else if (kind === "CALL") {
        const [label, number] = parts;
        // Only digits and a leading +: a phone number from a model is input,
        // and a tel: href is still a navigation.
        const safe = String(number || "").replace(/[^\d+]/g, "");
        if (!label || !safe) continue;
        const link = document.createElement("a");
        link.className = "chip";
        link.dataset.kind = "call";
        link.href = `tel:${safe}`;
        link.textContent = label;
        chips.append(link);
        used = true;
      } else if (kind === "CONFIRM_PAY") {
        const [amount, description, number] = parts;
        const chip = document.createElement("button");
        chip.className = "chip";
        chip.dataset.kind = "pay";
        chip.type = "button";
        chip.textContent = `৳${amount} — ${t("confirmPay")}`;
        chip.addEventListener("click", () =>
          this.askToPay({ amount, description, number })
        );
        chips.append(chip);
        used = true;
      } else if (kind === "SHORTCUT") {
        const [label, message] = parts;
        if (label && message && !this.shortcuts.some((s) => s.label === label)) {
          this.shortcuts.push({ label, message });
          this.shortcuts = this.shortcuts.slice(-8);
          this.saveShortcuts();
          this.renderShortcuts();
        }
      } else if (kind === "REMOVE_SHORTCUT") {
        const needle = (parts[0] || "").toLowerCase();
        this.shortcuts = this.shortcuts.filter(
          (s) =>
            !s.label.toLowerCase().includes(needle) &&
            !s.message.toLowerCase().includes(needle)
        );
        this.saveShortcuts();
        this.renderShortcuts();
      }
    }

    if (used) body.append(chips);
  }

  /**
   * The confirmation gate.
   *
   * The dialog does not pay anything. On confirmation it sends an explicit
   * confirmation *message*, so the charge is still made by the agent through
   * its audited tool — which keeps one code path, and one audit trail, for
   * every payment.
   */
  askToPay({ amount, description, number }) {
    const masked = String(number || "").replace(/\d(?=\d{3})/g, "•");
    this.dialog.querySelector("#confirm-amount").textContent = `৳${amount}`;
    this.dialog.querySelector("#confirm-sub").textContent =
      "This will charge your mobile balance. Nothing is charged until you confirm.";
    this.dialog.querySelector("#confirm-detail").innerHTML = `
      <dt>Item</dt><dd>${escapeHtml(String(description || "—"))}</dd>
      <dt>Number</dt><dd class="mono">${escapeHtml(masked)}</dd>`;

    const onClose = () => {
      this.dialog.removeEventListener("close", onClose);
      if (this.dialog.returnValue === "ok") {
        this.onSend?.(
          `কনফার্ম — confirm the payment of ${amount} BDT for ${description}.`
        );
      }
    };
    this.dialog.addEventListener("close", onClose);
    this.dialog.showModal();
  }
}
