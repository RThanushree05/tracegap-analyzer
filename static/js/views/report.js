import {el,icon} from "../dom.js";
import {formatDate} from "../format.js";
import {location,routeLabel} from "../model.js";
import {downloadJson} from "../export.js";
import {button,chip} from "./parts.js";
import {noScanState} from "./overview.js";
import {explain} from "./guide.js";
import {explanationView} from "./intelligence.js";

export function reportView({scan,navigate}){
  if(!scan) return noScanState(navigate);
  const a=scan.raw.assessment, s=scan.stats, stack=scan.raw.compatibility ?? {};
  const checks=s.matched+s.mismatched;
  const scope=[stack.frontend,stack.backend,...(stack.languages??[])].filter(Boolean).join(" · ");
  const notes=Object.entries(scan.raw.aiAnalysis??{});
  return el("div",{class:"view report"},
    el("div",{class:"report__toolbar no-print"},
      button("Back to overview",{onClick:()=>navigate("#/overview")}),
      button("Print / Save as PDF",{variant:"primary",icon:icon("print",17),onClick:()=>window.print()})),
    el("article",{class:"paper"},
      el("header",null,el("span",{class:"caption"},"TraceGap   /   Application health report"),
        el("h1",null,scan.projectName),el("p",null,[formatDate(scan.scannedAt),scope].filter(Boolean).join("   ·   "))),
      el("section",{class:"verdict"},el("h2",null,a?.title??"API check"),el("p",null,a?.detail),
        el("div",{class:"report-stats"},[
          [checks?s.matched+" / "+checks:"—","Requests matched"],
          [checks?s.mismatched:"—","Request mismatches"],
          [scan.findings.filter(f=>f.ruleId==="MOCK-001").length,"Possible fixed replies"],
          [s.calls-checks,"Requests outside check"]
        ].map(([n,label])=>el("div",null,el("strong",null,String(n)),label)))),
      scan.routes.length ? el("section",null,el("h2",null,"Server map"),
        scan.routes.slice(0,5).map(r=>el("p",null,(r.method==="UNKNOWN"?"Method unknown":r.method)+" "+r.path+(r.handler?" → "+r.handler:"")+" · "+location(r))),
        scan.routes.length>5?el("small",null,"First five routes shown. See Evidence for all routes."):null):null,
      scan.calls.filter(c=>c.scope!=="LOCAL").slice(0,5).map(c=>el("p",null,routeLabel(c)+" · "+c.reason)),
      el("h2",null,"What matched"),
      scan.matches?.length ? el("p",null,scan.matches.slice(0,3).map(m=>routeLabel(m.frontend)).join(", ")+(s.matched>3?" and "+(s.matched-3)+" more":"")+". The page and server agree on the action and address.") :
        el("p",null,checks?"None of the compared requests matched.":"There was no comparable set of requests and routes."),
      el("h2",null,"What to check next"),
      scan.findings.length ? scan.findings.map((f,i)=>el("section",{class:"report-item"},
        el("div",null,chip(i===0?"Review first":f.ruleId==="MOCK-001"?"Verify manually":"Review", "warn"),el("small",null," "+f.id+" · "+f.ruleId)),
        el("h3",null,explain(f)[0]+" · "+routeLabel(f.call)),
        el("p",null,f.impact || f.message),el("p",null,el("strong",null,"Action  "),f.nextStep),
        el("small",null,location(f.call)),el("a",{class:"no-print",href:"#/evidence?finding="+f.id},"View source comparison →"))) :
        el("p",null,checks?"Try each matched action in the app and verify the response. Reload after saving to check that changes persist.":"Check the server map and any runtime addresses. Test the affected pages in the running project."),
      el("section",{class:"scope-note"},el("h3",null,"Scope of this check"),
        el("p",null,s.filesScanned+" files inspected · "+s.calls+" page requests · "+s.routes+" server routes."),
        el("p",null,"TraceGap reads selected patterns in JavaScript, TypeScript, HTML and Python. It does not run the app or test security, stored data or business rules. Re-scan after editing and test the affected action."),
        Object.keys(scan.ignored).length?el("p",null,"Excluded groups · "+Object.entries(scan.ignored).map(([k,v])=>k+" ("+v+")").join(", ")):null),
      notes.length ? el("details",{class:"directory"},el("summary",null,"Optional AI notes · expand to include in print"),notes.map(([id,n])=>el("section",null,el("h3",null,id),explanationView(n)))) : null),
    el("details",{class:"panel panel--pad directory no-print"},el("summary",null,"Developer export · JSON"),
      el("p",null,"JSON is structured data for scripts, dashboards or comparing scans. TraceGap does not import JSON. It can include source snippets, filenames and AI notes. Review it before sharing."),
      button("Download JSON",{onClick:()=>downloadJson(scan)})));
}
