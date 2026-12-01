/**
 * A small, deliberately incomplete Markdown renderer.
 *
 * The agent's replies are model output, so they are untrusted input. The rule
 * here is absolute: **escape first, then add markup**. Every transformation
 * below runs over already-escaped text and can only introduce tags this file
 * wrote itself, so no `<script>`, no `onerror=`, and no `javascript:` href can
 * survive from the model into the DOM.
 *
 * Only what the agent is actually told to emit is supported: paragraphs,
 * headings, bold, italics, inline code, lists, tables and rules. No raw HTML
 * passthrough, no images, no links — a link would be an open redirect written
 * by a language model.
 */

const ESCAPES = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };

export function escapeHtml(text) {
  return String(text ?? "").replace(/[&<>"']/g, (ch) => ESCAPES[ch]);
}

/** Inline spans, applied to text that is already HTML-escaped. */
function inline(text) {
  return (
    text
      // `code` first, so emphasis markers inside code are left alone.
      .replace(/`([^`]+)`/g, "<code>$1</code>")
      .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
      .replace(/(^|[\s(])\*([^*\n]+)\*(?=[\s).,!?]|$)/g, "$1<em>$2</em>")
      // _underscore italics_ too: the backend emits them for its own notes,
      // and the inner guard keeps snake_case identifiers intact.
      .replace(/(^|[\s(])_([^_\n]+)_(?=[\s).,!?]|$)/g, "$1<em>$2</em>")
      // Bare ৳/Tk amounts are set in tabular figures so columns line up.
      .replace(/(৳\s?[\d,]+(?:\.\d+)?)/g, '<span class="num">$1</span>')
  );
}

/** Does this line look like a table row? */
const isRow = (line) => /^\s*\|.*\|\s*$/.test(line);
/** …and this one like the `|---|---|` separator? */
const isDivider = (line) => /^\s*\|[\s:|-]+\|\s*$/.test(line);

function cells(line) {
  return line
    .trim()
    .replace(/^\|/, "")
    .replace(/\|$/, "")
    .split("|")
    .map((cell) => cell.trim());
}

/** A cell that is purely numeric is right-aligned and monospaced. */
const NUMERIC = /^[৳$]?\s?-?[\d,]+(\.\d+)?\s?%?$/;

function renderTable(rows) {
  const header = cells(rows[0]);
  const body = rows.slice(2).map(cells);
  const numericColumn = header.map((_, column) =>
    body.length > 0 &&
    body.every((row) => row[column] === undefined || row[column] === "" || NUMERIC.test(row[column]))
  );

  const head = header
    .map((cell, i) => `<th${numericColumn[i] ? ' class="n"' : ""}>${inline(cell)}</th>`)
    .join("");
  const rowsHtml = body
    .map(
      (row) =>
        "<tr>" +
        header
          .map(
            (_, i) =>
              `<td${numericColumn[i] ? ' class="n"' : ""}>${inline(row[i] ?? "")}</td>`
          )
          .join("") +
        "</tr>"
    )
    .join("");

  // Wrapped so a wide comparison table scrolls itself instead of the page.
  return `<div class="table-scroll"><table><thead><tr>${head}</tr></thead><tbody>${rowsHtml}</tbody></table></div>`;
}

export function renderMarkdown(source) {
  const lines = escapeHtml(source).split("\n");
  const out = [];
  let paragraph = [];
  let list = null; // "ul" | "ol" | null

  const flushParagraph = () => {
    if (paragraph.length) {
      out.push(`<p>${inline(paragraph.join(" "))}</p>`);
      paragraph = [];
    }
  };
  const closeList = () => {
    if (list) {
      out.push(`</${list}>`);
      list = null;
    }
  };
  const flush = () => {
    flushParagraph();
    closeList();
  };

  for (let i = 0; i < lines.length; i += 1) {
    const line = lines[i];

    // --- table: a header row followed by a divider row ---
    if (isRow(line) && isDivider(lines[i + 1] || "")) {
      flush();
      const block = [];
      while (i < lines.length && isRow(lines[i])) {
        block.push(lines[i]);
        i += 1;
      }
      i -= 1;
      out.push(renderTable(block));
      continue;
    }

    if (!line.trim()) {
      flush();
      continue;
    }

    const heading = line.match(/^(#{1,6})\s+(.*)$/);
    if (heading) {
      flush();
      const level = Math.min(heading[1].length + 1, 4); // never an <h1> inside a message
      out.push(`<h${level}>${inline(heading[2])}</h${level}>`);
      continue;
    }

    if (/^\s*([-*_])\s*\1\s*\1[\s-*_]*$/.test(line)) {
      flush();
      out.push("<hr />");
      continue;
    }

    const bullet = line.match(/^\s*[-*•]\s+(.*)$/);
    if (bullet) {
      flushParagraph();
      if (list !== "ul") {
        closeList();
        out.push("<ul>");
        list = "ul";
      }
      out.push(`<li>${inline(bullet[1])}</li>`);
      continue;
    }

    const numbered = line.match(/^\s*\d+[.)]\s+(.*)$/);
    if (numbered) {
      flushParagraph();
      if (list !== "ol") {
        closeList();
        out.push("<ol>");
        list = "ol";
      }
      out.push(`<li>${inline(numbered[1])}</li>`);
      continue;
    }

    closeList();
    paragraph.push(line.trim());
  }

  flush();
  return out.join("");
}

/**
 * Pull the agent's control tokens out of a reply.
 *
 * Tokens are a backend/frontend protocol, not prose: they are stripped from
 * what the farmer reads and returned separately so the caller can render them
 * as real controls.
 */
const TOKEN = /\[\[(BUTTON|CONFIRM_PAY|CALL|SHORTCUT|REMOVE_SHORTCUT):([^\]]*)\]\]/g;

export function extractTokens(text) {
  const tokens = [];
  const visible = String(text ?? "").replace(TOKEN, (_, kind, payload) => {
    const parts = payload.split("|").map((part) => part.trim());
    tokens.push({ kind, parts });
    return "";
  });
  // Collapse the blank lines the removed tokens left behind.
  return { visible: visible.replace(/\n{3,}/g, "\n\n").trim(), tokens };
}
