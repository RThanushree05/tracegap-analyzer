import { checkAnalyzer } from "./api.js";
import { PROTOTYPE_VERSION } from "./config.js";
import { clear, el, icon } from "./dom.js";
import { getScan, subscribe } from "./store.js";
import { aboutView } from "./views/about.js";
import { evidenceView } from "./views/evidence.js";
import { findingsView } from "./views/findings.js";
import { overviewView } from "./views/overview.js";
import { emptyState, button } from "./views/parts.js";
import { reportView } from "./views/report.js";
import { scanView } from "./views/scan.js";

const ROUTES = {
  "/scan": { title: "New Scan", icon: "upload", view: scanView },
  "/overview": { title: "Overview", icon: "overview", view: overviewView },
  "/findings": { title: "Findings", icon: "findings", view: findingsView },
  "/evidence": { title: "Evidence", icon: "evidence", view: evidenceView },
  "/about": { title: "About Analysis", icon: "about", view: aboutView },
  "/report": { title: "Report", icon: "print", view: reportView, hidden: true },
};

const host = document.getElementById("view");
const navHost = document.getElementById("nav");
let teardown = null;

export function navigate(hash) {
  if (window.location.hash === hash) render();
  else window.location.hash = hash;
}

const currentPath = () => (window.location.hash.replace(/^#/, "") || "/scan").split("?")[0];

function renderNav() {
  const path = currentPath();
  const scan = getScan();
  clear(navHost);

  for (const [route, def] of Object.entries(ROUTES)) {
    if (def.hidden) continue;
    const active = route === path || (route === "/overview" && path === "/report");
    navHost.append(
      el(
        "a",
        { class: `nav__link${active ? " nav__link--active" : ""}`, href: `#${route}`, "aria-current": active ? "page" : null },
        icon(def.icon, 18),
        el("span", { class: "nav__label" }, def.title),
        route === "/findings" && scan && scan.stats.findings > 0 ? el("span", { class: "nav__count" }, String(scan.stats.findings)) : null,
      ),
    );
  }
}

function errorPage(error) {
  return emptyState(
    "This page could not be displayed",
    `${error?.message ?? "An unexpected error occurred."} Your scan result is unchanged. Try New Scan, or reload the page.`,
    button("New Scan", { variant: "primary", onClick: () => navigate("#/scan") }),
  );
}

function render() {
  const path = currentPath();
  const route = ROUTES[path];

  if (teardown) {
    try {
      teardown();
    } catch {
      /* ignore */
    }
    teardown = null;
  }

  let node;
  try {
    if (!route) {
      node = emptyState("Page not found", "That address does not match any page in TraceGap.", button("New Scan", { variant: "primary", onClick: () => navigate("#/scan") }));
    } else {
      const out = route.view({ scan: getScan(), navigate });
      node = out.node ?? out;
      teardown = out.destroy ?? null;
    }
  } catch (error) {
    console.error(error);
    node = errorPage(error);
  }

  host.replaceChildren(node);
  document.title = `${route?.title ?? "TraceGap"} · TraceGap`;
  renderNav();
  window.scrollTo(0, 0);
}

// ---- analyzer status ---------------------------------------------------------

const statusHost = document.getElementById("status");

async function refreshStatus() {
  const { ready, version } = await checkAnalyzer();
  statusHost.className = `status status--${ready ? "ready" : "offline"}`;
  clear(statusHost);
  statusHost.append(
    el("span", { class: "status__dot" }),
    ready ? "Analyzer Ready" : "Analyzer unreachable",
    ready && version ? el("span", { class: "status__ver" }, `v${version}`) : null,
  );
  statusHost.title = ready ? "FastAPI is responding." : "Start it with: uvicorn main:app --reload";
}

document.getElementById("proto-version").textContent = `Prototype ${PROTOTYPE_VERSION}`;

window.addEventListener("hashchange", render);
window.addEventListener("focus", refreshStatus);
subscribe(renderNav);

render();
refreshStatus();
window.setInterval(refreshStatus, 20000);
