import {el} from "../dom.js";
import {ROADMAP} from "../config.js";
import {pageHeader} from "./parts.js";

export function aboutView({scan}) {
  const stages=[
    ["Read the source","TraceGap filters dependencies and build output, then searches JavaScript and TypeScript for axios and fetch. It also reads HTML forms, Express routes and selected Django, Flask and FastAPI declarations."],
    ["Compare both sides","It combines supported route prefixes, then compares the HTTP method and address. A similar address is a clue for review."],
    ["Follow the code","Digital Twin follows named handlers, services and model calls where the source shows a connection. A missing link may reflect a pattern the scanner cannot read."],
    ["Review and retest","Evidence shows the source lines. For supported axios edits, TraceGap checks a temporary copy for route alignment. Your original ZIP stays unchanged."]
  ];
  return el("div",{class:"view"},
    pageHeader("How the analysis works","What a scan can tell you and where human testing begins."),
    el("section",{class:"method-banner"},el("span",{class:"eyebrow"},"Reading the result"),
      el("h2",null,"Does the page call the right server address?"),
      el("p",null,"The route match percentage counts requests with a matching address and method among the requests TraceGap could compare. A matching route can still return the wrong data."),
      scan?el("a",{href:"#/report"},"Open your health report →"):el("a",{href:"#/scan"},"Start a scan →")),
    el("div",{class:"method-grid"},stages.map(([title,body],i)=>el("section",{class:"panel panel--pad"},
      el("span",{class:"caption"},"0"+(i+1)),el("h2",null,title),el("p",null,body)))),
    el("section",{class:"panel panel--pad directory"},el("h2",null,"How to interpret findings"),
      [["API-001","Address mismatch","No supported server route matched. Check prefixes, proxy settings and separately hosted APIs."],
       ["API-002","Different method","The page and server use different actions at the same address. Check which one the API expects."],
       ["MOCK-001","Possible fixed reply","A success response may be hard-coded. Confirm that the intended work actually happens."],
       ["AI","What Gemini sees","Rules produce the findings. For AI actions, TraceGap retrieves relevant text and connected code from this scan. Optional semantic search uses embeddings. Gemini may receive code snippets. Check its answers against Evidence."],
       ["Scope","What remains untested","This scan reads source patterns without executing code. Unsupported frameworks, dynamic routes and generated requests may be missed. Test authentication, business behavior and database changes separately."],
       ["Data","Where the code goes","The server holds up to eight recent scans and relevant source in memory. A restart or eviction clears them. This tab can retain results until sign-out. Use sample projects without secrets."],
       ["Planned","Future work",ROADMAP.join(" · ")]].map(([id,title,body])=>el("details",null,
          el("summary",null,el("span",{class:"caption"},id),title),el("p",null,body)))));
}
