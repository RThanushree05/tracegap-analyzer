import { el } from "../dom.js";

const SESSION_KEY = "tracegap-demo-session";

export function getDemoSession() {
  try { return JSON.parse(window.sessionStorage.getItem(SESSION_KEY) || "null"); }
  catch { return null; }
}

export function setDemoSession(value) {
  window.sessionStorage.setItem(SESSION_KEY, JSON.stringify(value));
}

export function clearDemoSession() {
  window.sessionStorage.removeItem(SESSION_KEY);
}

function mark() {
  return el("span", { class: "brand__mark brand__mark--css", "aria-hidden": "true" }, el("i"), el("b"));
}

function publicBrand() {
  return el("a", { class: "brand brand--public", href: "#/landing" }, mark(), el("span", { class: "brand__name" }, "TraceGap"));
}

function publicHeader(navigate) {
  return el("header", { class: "public-nav" },
    publicBrand(),
    el("nav", { class: "public-nav__links", "aria-label": "Landing navigation" },
      el("button", { type: "button", onClick: () => document.getElementById("capabilities")?.scrollIntoView({ behavior: "smooth" }) }, "Capabilities"),
      el("button", { type: "button", onClick: () => document.getElementById("workflow")?.scrollIntoView({ behavior: "smooth" }) }, "Workflow"),
      el("button", { type: "button", onClick: () => document.getElementById("principles")?.scrollIntoView({ behavior: "smooth" }) }, "Principles"),
    ),
    el("button", { class: "landing-pill", type: "button", onClick: () => navigate("#/login") }, "Launch analyzer", el("span", null, "↗")),
  );
}

function scannerStage(label, tone, angle) {
  return el("div", { class: `scanner-stage scanner-stage--${tone}`, style: `--angle:${angle}deg` },
    el("span", { class: "scanner-stage__dot" }),
    el("span", { class: "scanner-stage__label" }, label),
  );
}

export function landingView({ navigate }) {
  const shell = el("div", { class: "marketing-shell" });

  const visual = el("div", { class: "hero-visual", "aria-hidden": "true" },
    el("div", { class: "cloud cloud--violet" }),
    el("div", { class: "cloud cloud--cyan" }),
    el("div", { class: "cloud cloud--coral" }),
    el("div", { class: "integrity-scanner" },
      el("div", { class: "scanner-halo scanner-halo--outer" }),
      el("div", { class: "scanner-halo scanner-halo--inner" }),
      el("div", { class: "scanner-sweep" }),
      el("div", { class: "scanner-core" },
        el("span", { class: "scanner-core__eyebrow" }, "APPLICATION MAP"),
        el("strong", null, "</>"),
        el("span", { class: "scanner-core__title" }, "Integrity scan"),
        el("span", { class: "scanner-core__status" }, el("i"), "relationships mapped"),
      ),
      scannerStage("Frontend", "cyan", -138),
      scannerStage("Route", "blue", -55),
      scannerStage("Handler", "violet", 12),
      scannerStage("Service", "orange", 78),
      scannerStage("Model", "green", 145),
      el("div", { class: "scanner-gap" }, el("span", null, "gap detected")),
    ),
    el("div", { class: "scanner-caption" },
      el("span", null, "LIVE RELATIONSHIP TRACE"),
      el("strong", null, "Frontend → Route → Handler → Service → Model"),
    ),
  );

  const hero = el("section", { class: "landing-hero" },
    el("div", { class: "hero-copy" },
      el("span", { class: "eyebrow" }, el("i"), "APPLICATION IMPLEMENTATION INTEGRITY"),
      el("h1", null, "See the gaps", el("span", null, " your code doesn't show.")),
      el("p", { class: "hero-lede" }, "Follow a request from page to server. See where the code disagrees, inspect the exact lines and check a suggested fix."),
      el("div", { class: "hero-actions" },
        el("button", { class: "landing-cta", type: "button", onClick: () => navigate("#/login") }, "Enter TraceGap", el("span", null, "→")),
        el("button", { class: "landing-secondary", type: "button", onClick: () => document.getElementById("workflow")?.scrollIntoView({ behavior: "smooth" }) }, "Explore the workflow"),
      ),
      el("div", { class: "hero-proof" },
        el("span", null, "Deterministic first"),
        el("span", null, "Graph-assisted RAG"),
        el("span", null, "Verified remediation"),
      ),
    ),
    visual,
  );

  const capabilities = el("section", { class: "story-section", id: "capabilities" },
    el("div", { class: "section-number" }, "01"),
    el("div", { class: "section-heading" }, el("span", { class: "eyebrow" }, "WHY TRACEGAP"), el("h2", null, "AI can generate code. TraceGap asks whether it is actually connected.")),
    el("div", { class: "story-grid" },
      el("article", { class: "story-card story-card--dark" }, el("span", { class: "story-index" }, "A"), el("h3", null, "Reconstruct"), el("p", null, "Build a software Digital Twin from frontend calls, backend routes, handlers, services, and models.")),
      el("article", { class: "story-card" }, el("span", { class: "story-index" }, "B"), el("h3", null, "Detect"), el("p", null, "Flag supported path mismatches, method incompatibilities, unresolved links, and likely hollow implementations.")),
      el("article", { class: "story-card story-card--accent" }, el("span", { class: "story-index" }, "C"), el("h3", null, "Reason"), el("p", null, "Retrieve exact, graph, and semantic context before Gemini explains a finding or answers a codebase question.")),
      el("article", { class: "story-card" }, el("span", { class: "story-index" }, "D"), el("h3", null, "Verify"), el("p", null, "Generate a bounded candidate edit, apply it to a temporary copy, and deterministically re-run the structural check.")),
    ),
  );

  const workflow = el("section", { class: "workflow-section", id: "workflow" },
    el("div", { class: "section-number" }, "02"),
    el("div", { class: "section-heading section-heading--light" }, el("span", { class: "eyebrow" }, "THE LOOP"), el("h2", null, "From source code to evidence-backed action.")),
    el("div", { class: "workflow-rail" },
      ...[
        ["01", "Scan", "ZIP / repository source"],
        ["02", "Map", "Digital Twin relationships"],
        ["03", "Detect", "Evidence-backed findings"],
        ["04", "Retrieve", "Exact + graph + semantic"],
        ["05", "Explain", "Grounded AI reasoning"],
        ["06", "Verify", "Temporary-copy re-analysis"],
      ].map(([n, title, copy]) => el("article", { class: "workflow-step" }, el("span", null, n), el("h3", null, title), el("p", null, copy))),
    ),
    el("p", { class: "workflow-mantra" }, "AI proposes.", el("strong", null, " Deterministic analysis verifies.")),
  );

  const principles = el("section", { class: "principles-section", id: "principles" },
    el("div", { class: "section-number" }, "03"),
    el("div", { class: "principles-copy" },
      el("span", { class: "eyebrow" }, "BUILT FOR EVIDENCE"),
      el("h2", null, "Not another chat-with-your-codebase demo."),
      el("p", null, "The foundation model is not the source of truth. TraceGap's deterministic analyzer and application graph establish the evidence first; AI is used for explanation, retrieval-assisted reasoning, and bounded repair selection."),
    ),
    el("button", { class: "landing-cta landing-cta--dark", type: "button", onClick: () => navigate("#/login") }, "Launch the analyzer", el("span", null, "↗")),
  );

  shell.append(publicHeader(navigate), hero, capabilities, workflow, principles,
    el("footer", { class: "public-footer public-footer--rich" },
      el("div", { class: "footer-brand" }, publicBrand(), el("p", null, "Evidence-first integrity analysis for AI-assisted full-stack applications.")),
      el("div", { class: "footer-grid" },
        el("div", null, el("span", null, "PRODUCT"), el("b", null, "Digital Twin"), el("b", null, "Findings"), el("b", null, "Verified repair")),
        el("div", null, el("span", null, "PRINCIPLE"), el("b", null, "AI proposes"), el("b", null, "Evidence grounds"), el("b", null, "Analyzer verifies")),
        el("div", null, el("span", null, "DEMO"), el("b", null, "Static analysis"), el("b", null, "Graph-assisted RAG"), el("b", null, "Gemini reasoning")),
      ),
      el("div", { class: "footer-bottom" }, el("span", null, "TraceGap · Application Implementation Integrity Analyzer"), el("span", null, "2026 · Exhibition build")),
    ));

  const onPointer = (event) => {
    const x = (event.clientX / window.innerWidth - .5) * 2;
    const y = (event.clientY / window.innerHeight - .5) * 2;
    shell.style.setProperty("--px", x.toFixed(3));
    shell.style.setProperty("--py", y.toFixed(3));
  };
  const onScroll = () => {
    const y = Math.min(window.scrollY, 700);
    shell.style.setProperty("--hero-zoom", String(1 + y / 2400));
    shell.style.setProperty("--hero-fade", String(Math.max(.2, 1 - y / 900)));
  };
  window.addEventListener("pointermove", onPointer, { passive: true });
  window.addEventListener("scroll", onScroll, { passive: true });
  onScroll();

  return { node: shell, destroy() { window.removeEventListener("pointermove", onPointer); window.removeEventListener("scroll", onScroll); } };
}

export function loginView({ navigate }) {
  const identifier = el("input", { type: "text", name: "identity", autocomplete: "username", placeholder: "Email or username", required: true });
  const password = el("input", { type: "password", name: "password", autocomplete: "current-password", placeholder: "Password", minlength: "4", required: true });
  const error = el("p", { class: "login-error", role: "alert", "aria-live": "polite" });
  const submit = el("button", { class: "login-submit", type: "submit" }, "Enter workspace", el("span", null, "→"));
  const reveal = el("button", { class: "reveal-btn", type: "button", onClick: () => {
    password.type = password.type === "password" ? "text" : "password";
    reveal.textContent = password.type === "password" ? "Show" : "Hide";
  } }, "Show");

  const form = el("form", { class: "login-form" },
    el("div", { class: "login-form__heading" }, el("span", { class: "eyebrow" }, "PRESENTATION ACCESS"), el("h1", null, "Enter TraceGap"), el("p", null, "Use an email or username to open this demo workspace.")),
    el("label", null, el("span", null, "Email or username"), identifier),
    el("label", null, el("span", null, "Password"), el("div", { class: "password-wrap" }, password, reveal)),
    el("label", { class: "remember" }, el("input", { type: "checkbox", checked: true }), el("span", null, "Keep me signed in for this browser session")),
    error,
    submit,
    el("p", { class: "login-note" }, "Demo access only — production identity, password storage, and account recovery are not enabled in this exhibition build."),
  );

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const id = identifier.value.trim();
    if (id.length < 2 || password.value.length < 4) {
      error.textContent = "Enter a valid email/username and at least 4 characters for the demo password.";
      return;
    }
    setDemoSession({ identity: id, signedInAt: new Date().toISOString() });
    navigate("#/scan");
  });

  return el("div", { class: "login-shell" },
    el("div", { class: "login-atmosphere", "aria-hidden": "true" }, el("i"), el("i"), el("i")),
    el("header", { class: "login-top" }, publicBrand(), el("button", { class: "back-link", type: "button", onClick: () => navigate("#/landing") }, "← Back to story")),
    el("div", { class: "login-grid" },
      el("section", { class: "login-story" },
        el("span", { class: "eyebrow" }, "TRACEGAP WORKSPACE"),
        el("h2", null, "Find what looks finished", el("span", null, " but isn't.")),
        el("p", null, "Move from detection to evidence, AI explanation, candidate remediation, and deterministic verification inside one workspace."),
        el("div", { class: "login-pipeline" },
          el("span", null, "SCAN"), el("i"), el("span", null, "MAP"), el("i"), el("span", null, "REASON"), el("i"), el("span", null, "VERIFY"),
        ),
      ),
      el("section", { class: "login-card" }, form),
    ),
  );
}
