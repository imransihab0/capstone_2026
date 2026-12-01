/**
 * The client's single door to the backend.
 *
 * The chat endpoint streams NDJSON rather than returning a finished answer,
 * which is the whole reason the trace panel can be live. `streamChat` turns
 * that byte stream back into discrete events, tolerating the fact that a
 * network chunk boundary can fall anywhere — including mid-character in a
 * multi-byte Bengali grapheme, which is why decoding is done with
 * `{ stream: true }` rather than per-chunk.
 */

const SESSION_KEY = "agrisense.session";

/** A stable per-browser session id — the agent's memory is keyed to it. */
export function sessionId() {
  let id = null;
  try {
    id = localStorage.getItem(SESSION_KEY);
  } catch {
    /* private mode or blocked storage: fall through to an ephemeral id */
  }
  if (!id) {
    id = `s-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 8)}`;
    try {
      localStorage.setItem(SESSION_KEY, id);
    } catch {
      /* ephemeral session; the conversation still works for this page load */
    }
  }
  return id;
}

async function json(path, options) {
  const response = await fetch(path, options);
  if (!response.ok) {
    let detail = `HTTP ${response.status}`;
    try {
      const body = await response.json();
      if (body && body.detail) detail = body.detail;
    } catch {
      /* a non-JSON error body: the status line is all we have */
    }
    const error = new Error(detail);
    error.status = response.status;
    throw error;
  }
  return response.json();
}

export const api = {
  health: () => json("/api/health"),
  models: () => json("/api/model"),
  setModel: (model) =>
    json("/api/model", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ model }),
    }),
  tools: () => json("/api/tools"),
  profile: (sid) => json(`/api/profile/${encodeURIComponent(sid)}`),
  history: (sid) => json(`/api/history/${encodeURIComponent(sid)}`),
  trace: (sid) => json(`/api/trace/${encodeURIComponent(sid)}`),
  plan: (sid) => json(`/api/plan/${encodeURIComponent(sid)}`),
  alerts: (sid) => json(`/api/alerts/${encodeURIComponent(sid)}`),
  inputs: () => json("/api/inputs"),
  crops: () => json("/api/crops"),
  reset: (sid) =>
    json(`/api/reset/${encodeURIComponent(sid)}`, { method: "POST" }),
};

/**
 * Run one agent turn, invoking `onEvent` for each trace event as it arrives.
 *
 * Returns the terminal event so the caller can tell a completed answer from a
 * clarification request or a stop. A malformed line is reported as an event
 * rather than thrown: losing one frame must not abandon a turn whose earlier
 * tool results were perfectly good.
 */
export async function streamChat({ sessionId, message, imageDataUrl, onEvent, signal }) {
  const response = await fetch("/api/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      session_id: sessionId,
      message,
      image_data_url: imageDataUrl || null,
    }),
    signal,
  });

  if (!response.ok || !response.body) {
    throw new Error(`The agent endpoint returned HTTP ${response.status}.`);
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let terminal = null;

  const handle = (line) => {
    const text = line.trim();
    if (!text) return;
    let event;
    try {
      event = JSON.parse(text);
    } catch {
      onEvent({ type: "error", text: "Received a malformed event from the agent." });
      return;
    }
    if (event.type === "final" || event.type === "error") terminal = event;
    onEvent(event);
  };

  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    // stream: true keeps a multi-byte character split across chunks intact.
    buffer += decoder.decode(value, { stream: true });
    let newline;
    while ((newline = buffer.indexOf("\n")) >= 0) {
      handle(buffer.slice(0, newline));
      buffer = buffer.slice(newline + 1);
    }
  }
  buffer += decoder.decode();
  if (buffer.trim()) handle(buffer);

  return terminal;
}

/** Read a picked image as a data URL, bounded so a phone photo cannot bloat the turn. */
export function readImage(file, maxBytes = 4_000_000) {
  return new Promise((resolve, reject) => {
    if (!file.type.startsWith("image/")) {
      reject(new Error("That file is not an image."));
      return;
    }
    if (file.size > maxBytes) {
      reject(
        new Error(
          `That photo is ${(file.size / 1e6).toFixed(1)} MB. Please send one under ${
            maxBytes / 1e6
          } MB.`
        )
      );
      return;
    }
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result));
    reader.onerror = () => reject(new Error("Could not read that photo."));
    reader.readAsDataURL(file);
  });
}
