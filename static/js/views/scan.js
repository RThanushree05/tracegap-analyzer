import { AnalysisError, uploadProject } from "../api.js";
import { ANALYSIS_PROFILE, STAGES } from "../config.js";
import { clear, el, icon } from "../dom.js";
import { formatBytes } from "../format.js";
import { setScan } from "../store.js";
import { button, chip, notice, pageHeader } from "./parts.js";

const PROFILE_LABEL = { supported: "Supported", experimental: "Experimental" };
const PROFILE_TONE = { supported: "ok", experimental: "warn" };

export function scanView({ navigate }) {
  let file = null;
  let phase = { kind: "idle" };
  let stage = 0;
  let stageTimer = null;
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
    stage = 0;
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

      stopStages();
      stage = STAGES.length;
      renderProgress();

      try {
        setScan(raw, { scannedAt: new Date().toISOString(), elapsedMs: Math.round(performance.now() - startedAt) });
      } catch (readError) {
        throw new AnalysisError(`The analyzer responded, but TraceGap could not read the result. ${readError.message}`, "server");
      }
      navigate("#/overview");
    } catch (error) {
      stopStages();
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
    stage = 0;
    stopStages();
    stageTimer = window.setInterval(() => {
      if (stage < STAGES.length - 1) {
        stage += 1;
        renderProgress();
      }
    }, 900);
    renderAll();
  }

  function stopStages() {
    if (stageTimer) window.clearInterval(stageTimer);
    stageTimer = null;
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
            el("span", { class: "muted" }, "Accepted: .zip. Dependency and build folders such as node_modules are skipped."),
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
        el(
          "div",
          { class: "progress" },
          el("div", { class: "progress__bar", role: "progressbar", "aria-valuemin": "0", "aria-valuemax": "100", "aria-valuenow": String(pct) }, el("span", { style: { width: `${pct}%` } })),
          el("span", { class: "muted" }, `Uploading project… ${pct}%`),
        ),
      );
      return;
    }

    progressHost.append(
      el(
        "ol",
        { class: "stages" },
        ...STAGES.map((label, i) => {
          const state = i < stage ? "done" : i === stage ? "active" : "pending";
          return el(
            "li",
            { class: `stage stage--${state}`, "aria-current": state === "active" ? "step" : null },
            el("span", { class: "stage__mark" }, state === "done" ? icon("check", 14) : null),
            `${label}${state === "active" ? "…" : ""}`,
          );
        }),
      ),
      el(
        "p",
        { class: "muted stages__note" },
        "These labels follow the request as it runs. The analysis itself is a single server request, so no per-stage timings are claimed.",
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
      actionHost.append(el("span", { class: "muted" }, file ? "Ready to analyze." : "No file selected."));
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
      stopStages();
      controller?.abort();
    },
  };
}
