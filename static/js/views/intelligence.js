import { journey } from "./guide.js";
import { scanAction } from "../api.js";
import { el, icon } from "../dom.js";
import { location, statusLabel } from "../model.js";
import { saveCurrentScan } from "../store.js";
import { noScanState } from "./overview.js";
import { button, evidenceBlock, notice, pageHeader } from "./parts.js";

function workingState(title, copy) {
  return el("section", { class: "intel-working", role: "status" },
    el("div", { class: "intel-working__orb" }, el("i"), el("i"), el("span")),
    el("div", null, el("strong", null, title), el("p", null, copy)),
  );
}

export function contextView(context) {
  const evidence = context.evidence ?? [];
  const channels = [...new Set(evidence.map(item => item.retrieval).filter(Boolean))];
  return el("details", { class: "trace-context" },
    el("summary", null,
      el("span", { class: "context-summary__main" },
        el("span", { class: "context-summary__icon" }, icon("evidence", 16)),
        el("span", null, "Evidence Trace"),
      ),
      el("span", { class: "context-summary__meta" }, `${evidence.length} items · ${channels.join(" + ") || "exact"}`),
    ),
    el("div", { class: "context-intro" },
      el("strong", null, "Why these files?"),
      el("p", null, "TraceGap retrieved only the source evidence connected to this finding or question. Expand the items below to inspect the exact context given to AI."),
    ),
    el("div", { class: "context-grid" },
      ...evidence.map(item => evidenceBlock({
        label: `${item.citation} · ${item.retrieval}`,
        title: item.name ?? item.role ?? item.type,
        where: location(item),
        snippet: item.snippet,
      })),
    ),
  );
}

function analysisField(label, value, tone = "neutral") {
  return el("article", { class: `analysis-field analysis-field--${tone}` },
    el("span", null, label),
    el("p", null, value || "Not provided."),
  );
}

export function explanationView(result) {
  return el("section", { class: "ai-analysis" },
    el("header", { class: "ai-analysis__head" },
      el("div", { class: "ai-analysis__mark" }, icon("spark", 20)),
      el("div", null, el("span", { class: "eyebrow" }, "EVIDENCE-GROUNDED AI"), el("h4", null, "TraceGap explanation")),
      el("span", { class: "ai-analysis__badge" }, "Grounded"),
    ),
    el("article", { class: "analysis-summary" },
      el("span", null, "SUMMARY"),
      el("p", null, result.summary),
    ),
    el("div", { class: "analysis-grid" },
      analysisField("Root cause", result.rootCause, "root"),
      analysisField("Impact", result.impact, "impact"),
      analysisField("Recommended action", result.recommendedAction, "action"),
      analysisField("Candidate fix", result.candidateFix, "fix"),
    ),
    el("div", { class: "analysis-confidence" },
      el("span", null, "UNCERTAINTY"),
      el("p", null, result.uncertainty),
      el("small", null, `Evidence cited · ${result.evidenceUsed.join(", ") || "None"}`),
    ),
    contextView(result.context),
  );
}

async function run(control, output, task, busyTitle = "Working…", busyCopy = "TraceGap is processing this request.") {
  control.disabled = true;
  output.replaceChildren(workingState(busyTitle, busyCopy));
  try {
    const node = await task();
    output.replaceChildren(node);
    output.firstElementChild?.classList.add("result-enter");
  } catch (error) {
    output.replaceChildren(notice("warn", "Request unavailable", error.message));
  } finally {
    control.disabled = false;
  }
}

function toolCard({ title, copy, iconName, accent, onClick, disabled = false }) {
  return el("button", {
    type: "button",
    class: `intel-tool intel-tool--${accent}`,
    disabled,
    onClick,
  },
    el("span", { class: "intel-tool__icon" }, icon(iconName, 18)),
    el("span", { class: "intel-tool__copy" }, el("strong", null, title), el("small", null, copy)),
    el("span", { class: "intel-tool__arrow" }, "↗"),
  );
}

function verificationView(status) {
  const resolved = status === "STRUCTURALLY_RESOLVED";
  return el("div", { class: `verification-result${resolved ? " verification-result--ok" : ""}` },
    el("span", { class: "verification-result__icon" }, resolved ? icon("check", 17) : icon("alert", 17)),
    el("div", null,
      el("strong", null, statusLabel(status)),
      el("p", null, resolved
        ? "The candidate was applied to a temporary copy and the supported structural mismatch no longer appears."
        : "The temporary-copy analysis still found an unresolved structural issue."),
    ),
  );
}

export function findingActions(scan, finding) {
  const prefix = `findings/${encodeURIComponent(finding.id)}`;
  const previous = scan.raw.aiAnalysis?.[finding.id];
  const output = el("div", { class: "intel-output", "aria-live": "polite" }, previous ? explanationView(previous) : null);
  const contextOutput = el("div", { class: "intel-output", "aria-live": "polite" });
  const repairOutput = el("div", { class: "intel-output", "aria-live": "polite" });

  let inspect;
  inspect = toolCard({
    title: "Inspect evidence",
    copy: "See the exact source context TraceGap retrieved.",
    iconName: "evidence",
    accent: "cyan",
    onClick: () => run(inspect, contextOutput, async () => {
      const details = contextView(await scanAction(scan, `${prefix}/context`));
      details.open = true;
      return details;
    }, "Retrieving evidence…", "Following the finding into its connected source files and graph relationships."),
  });

  let explain;
  explain = toolCard({
    title: "Explain with AI",
    copy: "Turn evidence into root cause, impact, and action.",
    iconName: "spark",
    accent: "violet",
    onClick: () => run(explain, output, async () => {
      const result = await scanAction(scan, `${prefix}/explain`);
      (scan.raw.aiAnalysis ??= {})[finding.id] = result;
      saveCurrentScan(scan);
      return explanationView(result);
    }, "Reasoning over evidence…", "Gemini is receiving only the retrieved TraceGap context, not the entire project."),
  });

  let repair;
  repair = toolCard({
    title: "Generate candidate",
    copy: "Propose one bounded edit TraceGap can re-check.",
    iconName: "check",
    accent: "coral",
    disabled: !finding.repairSupported,
    onClick: () => run(repair, repairOutput, async () => {
      const result = await scanAction(scan, `${prefix}/candidate`);
      const verification = el("div", { "aria-live": "polite" });
      let recheck;
      recheck = button("Re-verify candidate", {
        variant: "primary",
        icon: icon("check", 16),
        onClick: () => run(recheck, verification, async () => {
          const checked = await scanAction(scan, `${prefix}/verify`, { candidateId: result.candidateId });
          return verificationView(checked.status);
        }, "Re-running deterministic checks…", "The proposed edit is being applied only to a temporary copy of the analyzed source."),
      });
      return el("section", { class: "repair-card" },
        el("header", null,
          el("div", { class: "repair-card__icon" }, icon("check", 18)),
          el("div", null, el("span", { class: "eyebrow" }, "BOUNDED REMEDIATION"), el("h4", null, result.label)),
        ),
        el("div", { class: "repair-card__diff" }, el("pre", null, result.diff)),
        el("div", { class: "repair-card__actions" },
          el("p", null, "AI selected a supported candidate. TraceGap has not trusted it yet."),
          recheck,
        ),
        verification,
      );
    }, "Constructing a bounded repair…", "TraceGap is asking AI to choose only from statically supported candidate routes."),
  });

  return el("section", { class: "trace-actions no-print" },
    el("div", { class: "trace-actions__intro" },
      el("span", { class: "eyebrow" }, "INTELLIGENCE TOOLS"),
      el("p", null, "Use these only when you want to move beyond the deterministic finding itself."),
    ),
    el("div", { class: "intel-tools" }, inspect, explain, finding.repairSupported ? repair : null),
    contextOutput, output, repairOutput,
  );
}

export function assistantView({ scan, navigate }) {
  if (!scan) return noScanState(navigate);
  const input = el("textarea", {
    id: "trace-question",
    rows: 3,
    maxlength: 1000,
    required: true,
    placeholder: "Ask about a route, finding, handler, service, model, or dependency…",
  });
  const result = el("div", { class: "assistant-result", "aria-live": "polite" });
  const submit = el("button", { type: "submit", class: "assistant-send" }, icon("spark", 17), el("span", null, "Ask TraceGap"), el("b", null, "→"));

  const examples = [
    scan.findings[0] ? "Explain "+scan.findings[0].id+" in simple terms. What should I check first?" : "Describe this project's architecture and what the scan could verify.",
    scan.calls[0] ? "Where does "+scan.calls[0].method+" "+scan.calls[0].path+" go?" : "Which server routes did you find?",
  ];
  const meter=el("small",{style:"display:block;color:#d2edfa;margin:8px 0"});
  async function refreshUsage(){
    try {
      const usage=await scanAction(scan,"usage");
      meter.textContent=usage.actions+" / "+usage.limit+" AI actions in this scan · "+usage.reportedTokens+" reported tokens"+(usage.unmetered?" · "+usage.unmetered+" unmetered responses":"");
    } catch { meter.textContent="Usage unavailable. Re-scan if this session expired."; }
  }
  if(scan.raw.services?.ai) refreshUsage();
  const form = el("form", { class: "assistant-composer" },meter,
    el("p", {class:"assistant-lede"}, "Gemini receives your question and selected scan evidence, which may include code. Check answers against the source."),
    el("div", { class: "assistant-suggestions" },
      ...examples.map(example => el("button", { type: "button", onClick: () => { input.value = example; input.focus(); } }, example)),
    ),
    el("div", { class: "assistant-input" }, input, submit),
  );

  form.addEventListener("submit", event => {
    event.preventDefault();
    const question = input.value.trim();
    if (!question) return;
    if (submit.disabled) return;
    run(submit, result, async () => {
      const reply = await scanAction(scan, "ask", { question });
      return el("section", { class: "assistant-answer" },
        el("div", { class: "assistant-question" }, el("span", null, "You"), el("p", null, question)),
        el("div", { class: "assistant-response" },
          el("div", { class: "assistant-response__mark" }, icon("spark", 18)),
          el("div", null,
            el("span", { class: "eyebrow" }, "TRACEGAP"),
            el("p", { class: "assistant-response__text" }, reply.answer),
            el("p", { class: "assistant-response__uncertainty" }, reply.uncertainty),
            el("small", null, `Evidence cited · ${reply.evidenceUsed.join(", ") || "None"}`),
          ),
        ),
        contextView(reply),
      );
    }, "Retrieving the answer…", "Finding relevant source lines and connections.").then(()=>{
      refreshUsage();
      const panel=result.closest(".ask-window");
      if(panel && !panel.hidden) panel.scrollTop=result.offsetTop-76;
    });
  });

  if (!scan.raw.services?.ai) return el("div",{class:"proof-body"},
    el("h3",null,"AI is offline"),
    el("p",null,"Configure Gemini on the server and scan again to ask questions."),
    el("strong",null,"From your scan"), el("p",null,scan.raw.assessment?.detail),
    el("p",null,scan.findings[0]?.nextStep),el("a",{href:"#/evidence"},"Review source evidence →"));
  const box=el("div", {class:"ask-body"},form,result);
  box.addEventListener("refresh-usage",refreshUsage);
  return box;
}

function stageCard(kind, label, description, nodes, select) {
  return el("article", { class: `twin-stage twin-stage--${kind.toLowerCase()}` },
    el("div", { class: "twin-stage__top" }, el("span", null, label), el("strong", null, String(nodes.length))),
    el("p", null, description),
    el("div", { class: "twin-stage__nodes" },
      ...(nodes.length
        ? nodes.map(node => el("button", { type: "button", onClick: () => select(node.id) }, node.name))
        : [el("span", { class: "muted" }, "None detected")]),

    ),
  );
}

export function twinView({ scan, navigate }) {
  if (!scan) return noScanState(navigate);
  const twin = scan.raw.analysis.digitalTwin;
  if (!twin) return notice("info", "Digital Twin unavailable", "Upload the project again to build its graph.");
  const nodes = new Map(twin.artifacts.map(node => [node.id, node]));
  if (!nodes.size) return el("div", { class: "view" }, pageHeader("Digital Twin", scan.projectName),
    notice("info", "No supported artifacts", "Scan a project with supported JavaScript or TypeScript patterns."));

  const detail = el("section", { class: "twin-detail", "aria-live": "polite" },
    el("div", { class: "twin-detail__empty" }, icon("twin", 24), el("strong", null, "Select any artifact"), el("p", null, "TraceGap will show what it connects to and the source evidence behind that relationship.")),
  );

  const select = id => {
    const node = nodes.get(id);
    const connected = twin.relationships.filter(edge => edge.sourceId === id || edge.targetId === id);
    detail.replaceChildren(
      el("header", { class: "twin-detail__head" },
        el("div", { class: "twin-detail__icon" }, icon("twin", 20)),
        el("div", null, el("span", { class: "eyebrow" }, statusLabel(node.type)), el("h3", null, node.name)),
      ),
      evidenceBlock({ label: "Source evidence", title: node.name, where: location(node), snippet: node.snippet }),
      el("div", { class: "twin-links" },
        ...connected.map(edge => {
          const outgoing = edge.sourceId === id;
          const other = nodes.get(outgoing ? edge.targetId : edge.sourceId);
          return el("button", { type: "button", class: "twin-link", disabled: !other, onClick: () => other && select(other.id) },
            el("span", { class: `twin-link__state twin-link__state--${edge.confidence.toLowerCase()}` }),
            el("div", null,
              el("small", null, `${outgoing ? "OUTGOING" : "INCOMING"} · ${statusLabel(edge.type)}`),
              el("strong", null, other?.name ?? "Unresolved target"),
              edge.evidence?.line ? el("span", null, location(edge.evidence)) : null,
            ),
            el("b", null, outgoing ? "→" : "←"),
          );
        }),
      ),
    );
  };

  const stages = [
    ["FRONTEND_REQUEST", "1 · Request", "A frontend HTTP call starts the chain."],
    ["BACKEND_ROUTE", "2 · Route", "The backend endpoint that should receive it."],
    ["FUNCTION", "3 · Handler", "The function that handles the request."],
    ["SERVICE", "4 · Service", "Business logic called by the handler."],
    ["MODEL", "5 · Model", "Persistence/model operation reached by the chain."],
  ];

  return el("div", { class: "view" },
    pageHeader("Digital Twin", "A map of the connections TraceGap found in your source code. It shows where a request can go without running the app."),
    journey(scan,twin,nodes,select),
    detail,
    el("details", {class:"panel panel--pad directory"},
      el("summary",null,"Explore all code components · "+twin.stats.artifacts),
      el("p",null,"Grouped by role. Select a component to see only its direct connections above."),
      el("div", { class: "twin-stage-flow" },
      ...stages.flatMap(([kind, label, description], index) => {
        const card = stageCard(kind, label, description, twin.artifacts.filter(node => node.type === kind), id=>{select(id);detail.scrollIntoView({block:"center"});});
        return index === stages.length - 1 ? [card] : [card, el("span", { class: "twin-stage-arrow" }, "→")];
      }),
    )),
  );
}
