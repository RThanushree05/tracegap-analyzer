import { checkAnalyzer } from "./api.js";
import { PROTOTYPE_VERSION } from "./config.js";
import { clear, el, icon } from "./dom.js";
import { getScan, subscribe, clearScan } from "./store.js";
import { aboutView } from "./views/about.js";
import { evidenceView } from "./views/evidence.js";
import { findingsView } from "./views/findings.js";
import { overviewView } from "./views/overview.js";
import { emptyState, button } from "./views/parts.js";
import { reportView } from "./views/report.js";
import { scanView } from "./views/scan.js";
import { assistantView, twinView } from "./views/intelligence.js";
import { landingView, loginView, getDemoSession, clearDemoSession } from "./views/public.js";

const ROUTES = {
  "/scan": { title: "New Scan", icon: "upload", view: scanView },
  "/overview": { title: "Overview", icon: "overview", view: overviewView },
  "/findings": { title: "Findings", icon: "findings", view: findingsView },
  "/evidence": { title: "Evidence", icon: "evidence", view: evidenceView },
  "/twin": { title: "Digital Twin", icon: "twin", view: twinView },

  "/about": { title: "How it works", icon: "about", view: aboutView },
  "/report": { title: "Health report", icon: "print", view: reportView },
};

const PUBLIC_ROUTES = {
  "/landing": { title: "TraceGap", view: landingView },
  "/login": { title: "Access", view: loginView },
};

const publicRoot = document.getElementById("public-root");
const appShell = document.getElementById("app-shell");
const host = document.getElementById("view");
const navHost = document.getElementById("nav");
const statusHost = document.getElementById("status");
const userMenu = document.getElementById("user-menu");
let teardown = null;

export function navigate(hash) {
  if (window.location.hash === hash) render();
  else window.location.hash = hash;
}

const currentPath = () => (window.location.hash.replace(/^#/, "") || "/landing").split("?")[0];

function initials(value = "TraceGap") {
  const parts = value.replace(/[^A-Za-z0-9@._ -]/g, " ").split(/[@._\s-]+/).filter(Boolean);
  return ((parts[0]?.[0] || "T") + (parts[1]?.[0] || "G")).toUpperCase().slice(0, 2);
}

function renderNav() {
  const path = currentPath();
  const scan = getScan();
  clear(navHost);
  for (const [route, def] of Object.entries(ROUTES)) {
    if (def.hidden) continue;
    const active = route === path;
    navHost.append(el("a", {
      class: `dock__item${active ? " dock__item--active" : ""}`,
      href: `#${route}`,
      "aria-current": active ? "page" : null,
      "data-label": def.title,
      "aria-label": def.title,
      title: def.title,
    },
      el("span", { class: "dock__icon" }, icon(def.icon, 19)),
      el("span", { class: "dock__label" }, def.title),
      route === "/findings" && scan && scan.stats.findings > 0 ? el("span", { class: "dock__count" }, String(scan.stats.findings)) : null,
    ));
  }
}

function errorPage(error) {
  return emptyState("This page could not be displayed", `${error?.message ?? "An unexpected error occurred."} Your scan result is unchanged.`, button("New Scan", { variant: "primary", onClick: () => navigate("#/scan") }));
}

function activatePublic(route) {
  document.body.classList.add("is-public");
  appShell.hidden = true;
  ask.hidden=true; launcher.setAttribute("aria-expanded","false");
  publicRoot.hidden = false;
  let out;
  try { out = route.view({ navigate }); }
  catch (error) { console.error(error); out = errorPage(error); }
  publicRoot.replaceChildren(out.node ?? out);
  teardown = out.destroy ?? null;
}

function activateApp(route, path) {
  document.body.classList.remove("is-public");
  publicRoot.hidden = true;
  appShell.hidden = false;
  let out;
  try {
    out = route ? route.view({ scan: getScan(), navigate }) : emptyState("Page not found", "That address does not match a TraceGap page.", button("Overview", { variant: "primary", onClick: () => navigate("#/overview") }));
  } catch (error) {
    console.error(error);
    out = errorPage(error);
  }
  host.replaceChildren(out.node ?? out);
  teardown = out.destroy ?? null;
  renderNav();
  const session = getDemoSession();
  userMenu.textContent = initials(session?.identity);
  userMenu.title = session?.identity ? `${session.identity} · click to sign out` : "Sign out";
  window.scrollTo(0, 0);
}

function render() {
  const path = currentPath();
  if (teardown) {
    try { teardown(); } catch { /* ignore */ }
    teardown = null;
  }

  const publicRoute = PUBLIC_ROUTES[path];
  if (publicRoute) {
    activatePublic(publicRoute);
    document.title = `${publicRoute.title} · TraceGap`;
    return;
  }

  if (!getDemoSession()) {
    navigate("#/login");
    return;
  }

  if (path === "/ask") {
    history.replaceState(null,"",getScan()?"#/overview":"#/scan");
    render();
    toggleAsk(true);
    return;
  }
  const route = ROUTES[path];
  activateApp(route, path);
  document.title = `${route?.title ?? "TraceGap"} · TraceGap`;
}

async function refreshStatus() {
  if (appShell.hidden) return;
  const { ready, version } = await checkAnalyzer();
  statusHost.className = `status status--${ready ? "ready" : "offline"}`;
  clear(statusHost);
  statusHost.append(el("span", { class: "status__dot" }), el("span", { class: "status__text" }, ready ? "Analyzer live" : "Analyzer offline"), ready && version ? el("span", { class: "status__ver" }, `v${version}`) : null);
}

userMenu.addEventListener("click", () => {
  toggleAsk(false);
  clearDemoSession();
  clearScan();
  navigate("#/landing");
});

document.getElementById("proto-version").textContent = `v${PROTOTYPE_VERSION.replace(/^V/i, "")}`;
window.addEventListener("hashchange", render);
window.addEventListener("focus", refreshStatus);
const ask = el("aside",{class:"ask-window no-print",id:"ask-window",hidden:true,role:"dialog","aria-label":"Ask TraceGap"});
const launcher=el("button",{class:"ask-launch no-print",type:"button","aria-controls":"ask-window","aria-expanded":"false","aria-label":"Ask TraceGap",onClick:()=>toggleAsk(ask.hidden)},icon("spark",20),el("span",null,"Ask TraceGap"));
appShell.append(ask,launcher);
function toggleAsk(open) {
  ask.hidden=!open;
  launcher.setAttribute("aria-expanded",String(open));
  if (!open) { launcher.focus({preventScroll:true}); return; }
  ask.querySelector(".ask-body")?.dispatchEvent(new Event("refresh-usage"));
  if (!ask.childElementCount) {
    const scan=getScan();
    ask.append(el("header",null,el("div",null,el("h2",null,"Ask TraceGap"),el("small",null,scan?.projectName ?? "No active scan")),
      el("button",{type:"button","aria-label":"Close assistant",onClick:()=>toggleAsk(false)},"×")),
      scan ? assistantView({scan,navigate}) : el("div",{class:"proof-body"},el("p",null,"Start a scan to ask questions about your project."),button("New Scan",{onClick:()=>{toggleAsk(false);navigate("#/scan");}})));
  }
  (ask.querySelector("textarea") ?? ask.querySelector("header button"))?.focus({preventScroll:true});
}
ask.addEventListener("click",e=>{if(e.target.closest("a"))toggleAsk(false);});
window.addEventListener("keydown",e=>{if(e.key==="Escape"&&!ask.hidden)toggleAsk(false);});
subscribe(()=>{ask.replaceChildren(); if(!ask.hidden)toggleAsk(false);renderNav();});

render();
refreshStatus();
window.setInterval(refreshStatus, 20000);
