import { el } from "../dom.js";

export const chip = (text, tone = "neutral") => el("span", { class: `chip chip--${tone}` }, text);

export function severityTone(severity) {
  if (severity === "HIGH") return "danger";
  if (severity === "MEDIUM") return "warn";
  return "info";
}

export function notice(tone, title, ...body) {
  return el(
    "div",
    { class: `notice notice--${tone}`, role: tone === "danger" ? "alert" : "note" },
    el("strong", null, title),
    body.length ? el("p", null, ...body) : null,
  );
}

export function emptyState(title, body, action) {
  return el("div", { class: "empty" }, el("h2", null, title), body ? el("p", null, body) : null, action ?? null);
}

export function pageHeader(title, subtitle, ...actions) {
  return el(
    "header",
    { class: "page-head" },
    el("div", null, el("h1", null, title), subtitle ? el("p", { class: "page-head__sub" }, subtitle) : null),
    actions.length ? el("div", { class: "page-head__actions" }, ...actions) : null,
  );
}

export function button(label, { variant = "ghost", icon: iconNode = null, onClick, href, disabled = false } = {}) {
  const attrs = { class: `btn btn--${variant}`, onClick };
  const children = [iconNode, label];
  if (href) return el("a", { ...attrs, href }, ...children);
  return el("button", { ...attrs, type: "button", disabled }, ...children);
}

/** One source location with its code line: the unit of evidence. */
export function evidenceBlock({ label, tone = "neutral", title, where, snippet, note }) {
  return el(
    "section",
    { class: `ev ev--${tone}` },
    el("h4", { class: "ev__label" }, label),
    title ? el("p", { class: "ev__title" }, title) : null,
    where ? el("p", { class: "ev__where" }, where) : null,
    snippet ? el("pre", { class: "ev__code" }, el("code", null, snippet)) : null,
    note ? el("p", { class: "ev__note" }, note) : null,
  );
}

export function table(headers, rows, { numeric = [], caption } = {}) {
  return el(
    "div",
    { class: "table-wrap" },
    el(
      "table",
      { class: "table" },
      caption ? el("caption", { class: "sr-only" }, caption) : null,
      el("thead", null, el("tr", null, ...headers.map((h, i) => el("th", { scope: "col", class: numeric.includes(i) ? "num" : null }, h)))),
      el(
        "tbody",
        null,
        ...rows.map((cells) =>
          el(
            "tr",
            null,
            ...cells.map((cell, i) => el("td", { class: numeric.includes(i) ? "num" : null }, cell)),
          ),
        ),
      ),
    ),
  );
}
