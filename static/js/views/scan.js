import { AnalysisError, uploadProject } from "../api.js";
import { ANALYSIS_PROFILE } from "../config.js";
import { clear, el, icon } from "../dom.js";
import { formatBytes } from "../format.js";
import { setScan } from "../store.js";
import { button, chip, notice, pageHeader } from "./parts.js";

const PROFILE_LABEL = { supported: "Supported", experimental: "Experimental" };
const PROFILE_TONE = { supported: "ok", experimental: "warn" };

export function scanView({ navigate }) {
  const budget = el("p", {class:"muted"});
  let limitText = "ZIP · JS, TS or HTML · Express and selected Python routes";
  fetch("/api/health").then(r => r.json()).then(info => {
    if (info.maxUploadMiB) {
      limitText = `ZIP up to ${info.maxUploadMiB} MiB · JS, TS or HTML · Express and selected Python routes`;
      if (info.maxEntries) budget.textContent = `ZIP limit: ${info.maxUploadMiB} MiB and ${info.maxEntries.toLocaleString()} entries including folders. After filtering: ${info.maxFiles.toLocaleString()} files and ${info.maxSourceMiB} MiB total. Files over ${info.maxFileMiB} MiB are skipped.`;
      if (!file && !busy()) renderDrop();
    }
  }).catch(() => {});
  let file = null;
  let phase = { kind: "idle" };
  let startedAt = 0;
  let controller = null;

  const dropHost = el("div");
  const messageHost = el("div", { "aria-live": "polite" });
  const progressHost = el("div", { "aria-live": "polite" });
  const actionHost = el("div", { class: "actions" });
  const input = el("input", { type: "file", accept: ".zip,application/zip,application/x-zip-compressed", hidden: true });

  const busy = () => phase.kind === "uploading" || phase.kind === "analyzing";

  // ---- selection -----------------------------------------------------------

  function choose(candidate) {
    if (!candidate) return;
    if (!candidate.name.toLowerCase().endsWith(".zip")) {
      file = null;
      showError("Not a ZIP file", `"${candidate.name}" is not a .zip archive. Compress the project folder into a ZIP and choose that.`);
      return;
    }
    file = candidate;
    phase = { kind: "idle" };
    renderAll();
  }

  input.addEventListener("change", () => {
    choose(input.files[0]);
    input.value = "";
  });

  // ---- running -------------------------------------------------------------

  async function run() {
    if (busy()) return;
    if (!file) {
      showError("No file selected", "Choose a project ZIP first, then run the analysis.");
      return;
    }

    controller = new AbortController();
    startedAt = performance.now();
    phase = { kind: "uploading", fraction: 0 };
    renderAll();

    try {
      const raw = await uploadProject(file, {
        signal: controller.signal,
        onProgress: (fraction) => {
          if (fraction >= 1) beginAnalyzing();
          else {
            phase = { kind: "uploading", fraction };
            renderProgress();
          }
        },
      });

      renderProgress();

      try {
        setScan(raw, { scannedAt: new Date().toISOString(), elapsedMs: Math.round(performance.now() - startedAt) });
      } catch (readError) {
        throw new AnalysisError(`The analyzer responded, but TraceGap could not read the result. ${readError.message}`, "server");
      }
      navigate("#/overview");
    } catch (error) {
      if (error instanceof DOMException && error.name === "AbortError") {
        phase = { kind: "idle" };
        renderAll();
        return;
      }
      const title =
        error.kind === "network" ? "Analyzer unreachable" : error.kind === "rejected" ? "The upload was rejected" : "Analysis failed";
      showError(title, error.message ?? "Something went wrong while analyzing the project.");
    }
  }

  function beginAnalyzing() {
    if (phase.kind === "analyzing") return;
    phase = { kind: "analyzing" };
    renderAll();
  }

  function showError(title, text) {
    phase = { kind: "error", title, text };
    renderAll();
  }

  // ---- rendering -----------------------------------------------------------

  function renderDrop() {
    clear(dropHost);
    const zone = el(
      "div",
      {
        class: `dropzone${file ? " dropzone--file" : ""}`,
        role: "button",
        tabindex: busy() ? "-1" : "0",
        "aria-disabled": busy() ? "true" : null,
        "aria-label": "Choose a project ZIP file",
      },
      el("span", { class: "dropzone__icon" }, icon(file ? "file" : "upload", 22)),
      file
        ? [el("strong", null, file.name), el("span", { class: "muted" }, `${formatBytes(file.size)} · choose another file to replace it`)]
        : [
            el("strong", null, "Drop a project ZIP here, or choose a file"),
            el("span", { class: "muted" }, limitText),
          ],
    );

    const open = () => !busy() && input.click();
    zone.addEventListener("click", open);
    zone.addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        open();
      }
    });
    zone.addEventListener("dragover", (e) => {
      e.preventDefault();
      if (!busy()) zone.classList.add("dropzone--over");
    });
    zone.addEventListener("dragleave", () => zone.classList.remove("dropzone--over"));
    zone.addEventListener("drop", (e) => {
      e.preventDefault();
      zone.classList.remove("dropzone--over");
      if (!busy()) choose(e.dataTransfer.files[0]);
    });

    dropHost.append(zone);
  }

  function renderMessage() {
    clear(messageHost);
    if (phase.kind === "error") messageHost.append(notice("danger", phase.title, phase.text));
  }

  function renderProgress() {
    clear(progressHost);
    if (!busy()) return;

    if (phase.kind === "uploading") {
      const pct = Math.round(phase.fraction * 100);
      progressHost.append(
        el("section", { class: "scan-booster scan-booster--upload", role: "status" },
          el("div", { class: "booster-visual", style: { "--progress": String(pct) } },
            el("div", { class: "booster-ring" }),
            el("div", { class: "booster-ring booster-ring--inner" }),
            el("div", { class: "booster-center" }, el("strong", null, `${pct}%`), el("span", null, "upload")),
          ),
          el("div", { class: "booster-copy" },
            el("span", { class: "eyebrow" }, "PROJECT INTAKE"),
            el("h3", null, pct >= 100 ? "Source received." : "Loading source archive…"),
            el("p", null, "TraceGap validates the ZIP before any source analysis begins."),
            el("div", { class: "progress progress--boost" },
              el("div", { class: "progress__bar", role: "progressbar", "aria-valuemin": "0", "aria-valuemax": "100", "aria-valuenow": String(pct) }, el("span", { style: { width: `${pct}%` } })),
            ),
          ),
        ),
      );
      return;
    }

    progressHost.append(
      el("section", { class: "scan-booster scan-booster--analyze", role: "status" },
        el("div", { class: "booster-visual booster-visual--active" },
          el("div", { class: "booster-ring booster-ring--spin" }),
          el("div", { class: "booster-ring booster-ring--inner booster-ring--counter" }),
          el("div", { class: "booster-sweep" }),
          el("div", { class: "booster-center" }, el("strong", null, "100%"), el("span", null, "uploaded")),
        ),
        el("div", { class: "booster-copy" },
          el("span", { class: "eyebrow" }, "INTEGRITY PASS"),
          el("h3", null, "Analyzing application relationships…"),
          el("p", null, "One server pass is extracting supported calls, resolving routes and handlers, building the Digital Twin, and evaluating integrity checks."),
          el("div", { class: "analysis-pipeline" },
            el("span", null, "Source"), el("i"),
            el("span", null, "Relationships"), el("i"),
            el("span", null, "Evidence"), el("i"),
            el("span", null, "Findings"),
          ),
        ),
      ),
    );
  }

  function renderActions() {
    clear(actionHost);
    actionHost.append(
      button(busy() ? "Analyzing…" : "Run Analysis", { variant: "primary", disabled: busy(), onClick: run }),
    );
    if (busy()) {
      actionHost.append(button("Cancel", { variant: "ghost", onClick: () => controller?.abort() }));
    } else {
      actionHost.append(el("span", { class: "muted" }, phase.kind === "error" ? "Check the message above." : file ? "Ready to analyze." : "No file selected."));
    }
  }

  function renderAll() {
    renderDrop();
    renderMessage();
    renderProgress();
    renderActions();
  }

  // ---- layout --------------------------------------------------------------

  const form = el(
    "section",
    { class: "panel panel--pad scan-form", "aria-label": "Upload a project" },
    dropHost,
    messageHost,
    progressHost,
    actionHost,
    el("details", {class:"zip-help"},
      el("summary", null, "ZIP limits and what to include"),
      el("p", null, "Include frontend and backend source. Leave out node_modules, .git, build output, .env files and private keys."),
      budget,
      el("p", null, "TraceGap skips dependency folders. Use actual files in source folders. Symbolic links there and unsafe paths cause rejection.")),
    input,
  );

  const profile = el(
    "aside",
    { class: "panel panel--pad profile", "aria-labelledby": "profile-title" },
    el("h2", { id: "profile-title" }, "Current analysis profile"),
    el(
      "ul",
      { class: "profile__list" },
      ...ANALYSIS_PROFILE.map((item) =>
        el("li", null, el("span", null, item.name), chip(PROFILE_LABEL[item.status], PROFILE_TONE[item.status])),
      ),
    ),
    el(
      "p",
      { class: "muted profile__foot" },
      "Static analysis only. Uploaded source code is read, never executed. Planned checks are listed under About Analysis.",
    ),
  );

  const node = el(
    "div",
    { class: "view" },
    pageHeader(
      "Analyze a full-stack project",
      "Upload a ZIP containing supported source code. TraceGap reconstructs supported frontend/backend API relationships and identifies implementation gaps with source evidence.",
    ),
    el("div", { class: "scan-grid" }, form, profile),
  );

  renderAll();

  return {
    node,
    destroy() {
      controller?.abort();
    },
  };
}
