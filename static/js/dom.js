// Tiny DOM helpers. Everything the analyzer returns (file paths, code lines,
// project names) is untrusted text from an uploaded ZIP, so nothing here ever
// uses innerHTML: strings always become text nodes.

const SVG_NS = "http://www.w3.org/2000/svg";

function applyAttrs(node, attrs) {
  for (const [key, value] of Object.entries(attrs ?? {})) {
    if (value === false || value == null) continue;
    if (key === "class") node.setAttribute("class", value);
    else if (key === "text") node.textContent = value;
    else if (key === "style" && typeof value === "object") Object.assign(node.style, value);
    else if (key.startsWith("on") && typeof value === "function") node.addEventListener(key.slice(2).toLowerCase(), value);
    else node.setAttribute(key, value === true ? "" : String(value));
  }
}

function append(node, kids) {
  for (const kid of kids.flat(Infinity)) {
    if (kid == null || kid === false) continue;
    node.append(kid.nodeType ? kid : document.createTextNode(String(kid)));
  }
}

export function el(tag, attrs, ...kids) {
  const node = document.createElement(tag);
  applyAttrs(node, attrs);
  append(node, kids);
  return node;
}

export function svg(tag, attrs, ...kids) {
  const node = document.createElementNS(SVG_NS, tag);
  applyAttrs(node, attrs);
  append(node, kids);
  return node;
}

const ICONS = {
  upload: "M12 16V4m0 0-4 4m4-4 4 4M4 16v3a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-3",
  download: "M12 4v12m0 0-4-4m4 4 4-4M4 20h16",
  check: "M5 12.5l4.5 4.5L19 7.5",
  x: "M6 6l12 12M18 6 6 18",
  alert: "M12 9v4m0 4h.01M10.3 3.9 2.4 17.5A2 2 0 0 0 4.1 20.5h15.8a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z",
  search: "M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14zm9 16-4-4",
  arrow: "M5 12h14m-6-6 6 6-6 6",
  back: "M19 12H5m6-6-6 6 6 6",
  file: "M7 3h7l5 5v13H7zM14 3v5h5",
  print: "M7 9V3h10v6M7 17H5a1 1 0 0 1-1-1v-6a1 1 0 0 1 1-1h14a1 1 0 0 1 1 1v6a1 1 0 0 1-1 1h-2M7 14h10v7H7z",
  overview: "M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z",
  findings: "M5 21V4m0 0h11l-2 4 2 4H5",
  evidence: "M6 3h9l4 4v14H6zM9 12h7M9 16h7M9 8h3",
  about: "M12 11v5m0-8h.01M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18z",
  twin: "M12 3l8 4.5v9L12 21l-8-4.5v-9L12 3zm0 0v18M4 7.5l8 4.5 8-4.5",
  spark: "M12 3l1.7 5.3L19 10l-5.3 1.7L12 17l-1.7-5.3L5 10l5.3-1.7L12 3zm7 12 .8 2.2L22 18l-2.2.8L19 21l-.8-2.2L16 18l2.2-.8L19 15",
};

export function icon(name, size = 18) {
  return svg(
    "svg",
    {
      width: size,
      height: size,
      viewBox: "0 0 24 24",
      fill: "none",
      stroke: "currentColor",
      "stroke-width": "2",
      "stroke-linecap": "round",
      "stroke-linejoin": "round",
      "aria-hidden": "true",
      focusable: "false",
    },
    svg("path", { d: ICONS[name] ?? ICONS.file }),
  );
}

/** The chain's link: intact, or cut where the integrity breaks. */
export function wire(state) {
  const children =
    state === "break"
      ? [
          svg("path", { d: "M2 14h20" }),
          svg("path", { d: "M42 14h20" }),
          svg("path", { class: "wire__cut", d: "M28 5l8 18" }),
          svg("path", { class: "wire__cut", d: "M35 5l8 18" }),
        ]
      : state === "ghost"
        ? [svg("path", { d: "M2 14h60", "stroke-dasharray": "3 5" })]
        : [svg("path", { d: "M2 14h54" }), svg("path", { d: "M50 8l7 6-7 6" })];

  return el(
    "span",
    { class: `wire wire--${state}` },
    svg(
      "svg",
      {
        viewBox: "0 0 64 28",
        width: 64,
        height: 28,
        role: state === "break" ? "img" : null,
        "aria-label": state === "break" ? "Gap in the relationship" : null,
        "aria-hidden": state === "break" ? null : "true",
      },
      ...children,
    ),
  );
}

export function clear(node) {
  while (node.firstChild) node.removeChild(node.firstChild);
}
