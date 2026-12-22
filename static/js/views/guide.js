import { el } from "../dom.js";
import { location, routeLabel } from "../model.js";
import { chip } from "./parts.js";

export function explain(f) {
  if (f.ruleId === "MOCK-001") return ["Success may be hard-coded", "This handler sends a fixed success reply. The line alone cannot tell us whether the app saved anything."];
  if (f.otherMethodRoute) return ["Same address, different action", "The page sends "+f.call.method+" but the route shown accepts "+f.otherMethodRoute.method+". The server may reject this request."];
  if (f.related) return ["The addresses differ", "The closest server address is shown for comparison. Confirm that it handles the intended action before changing the page."];
  return ["No matching address found", "TraceGap found the request but could not identify a matching route in the scanned files. The server might live elsewhere."];
}

function difference(item,other) {
  const text=routeLabel(item);
  if (!other || text===routeLabel(other)) return text;
  const compare=routeLabel(other);
  let i=0, j=0;
  const limit=Math.min(text.length,compare.length);
  while(i<limit && text[i]===compare[i]) i++;
  while(j<limit-i && text[text.length-1-j]===compare[compare.length-1-j]) j++;
  return [text.slice(0,i), text.length-j>i ? el("mark",null,text.slice(i,text.length-j)) : "",text.slice(text.length-j)];
}

function source(label, item, ref,other) {
  return el("article",{class:"source-card"},
    el("span",{class:"caption"},label),
    el("h3",null,difference(item,other)),
    el("p",null,location(item)),
    item.mountPrefix ? el("p",null,"The server adds "+item.mountPrefix+" in "+item.mountFile+" at line "+item.mountLine+".") : null,
    item.snippet ? el("pre",null,item.snippet) : null,
    ref ? el("a",{href:"#/twin?request="+encodeURIComponent(ref)},"Follow this request →") : null);
}

export function proof(scan) {
  const items = [...scan.findings, ...(scan.matches ?? [])];
  if (!items.length) return el("div",{class:"panel panel--pad"},scan.raw.assessment?.detail || "No requests to compare.");
  const refs = new Map((scan.raw.analysis.digitalTwin?.artifacts ?? []).filter(n=>n.type==="FRONTEND_REQUEST").map(n=>[JSON.stringify([n.file,n.line,n.method,n.path]),n.id]));
  const picker = el("select",{"aria-label":"Choose evidence",class:"choice"},items.map((f,i)=>el("option",{value:i},
    (f.call ? f.id : "Match")+" · "+routeLabel(f.call ?? f.frontend))));
  const out = el("div",{"aria-live":"polite"});
  function render() {
    const f=items[picker.selectedIndex], a=f.call ?? f.frontend;
    const b=f.backend ?? f.otherMethodRoute ?? f.related?.route;
    const hollow=f.ruleId==="MOCK-001";
    const [title,copy]=f.call ? explain(f) : ["The request has a matching route","The server accepts this method and address according to the code. Test the response in the running app."];
    const id=refs.get(JSON.stringify([a.file,a.line,a.method,a.path]));
    out.replaceChildren(el("div",{class:"proof-body"},
      chip(f.call ? hollow ? "Possible issue" : "Needs review" : "Matched",f.call?"warn":"ok"),
      el("h2",null,title),el("p",null,copy),
      el("div",{class:"compare"},source(hollow?"Handler response":"What the page requests",a,hollow?null:id,b),
        b ? source(f.related?"Possible server route":"What the server accepts",b,null,a) :
        el("article",{class:"source-card"},el("span",{class:"caption"},"What to verify"),el("p",null,f.nextStep))),
      b && f.nextStep ? el("p",null,el("strong",null,"Next step  "),f.nextStep) : null));
  }
  picker.onchange=render;
  const index=items.findIndex(f=>f.id && f.id===new URLSearchParams(locationQuery()).get("finding"));
  picker.selectedIndex=Math.max(0,index);
  render();
  return el("section",{class:"panel panel--pad"},el("label",{class:"choice-label"},"Choose a finding or a matched request",picker),out);
}
function locationQuery(){return window.location.hash.split("?")[1] || "";}

const stages=[
  ["Page request","The page asks the server to do something."],
  ["Server route","The server recognizes the address and action."],
  ["Handler","This function receives the request."],
  ["Service","This function handles the work."],
  ["Data model","The code calls this model. A database change still needs a live test."]
];
const kinds=["ROUTES_TO","HANDLED_BY","CALLS_SERVICE","PERSISTS_TO"];

export function journey(scan,twin,nodes,select) {
  const requests=twin.artifacts.filter(n=>n.type==="FRONTEND_REQUEST");
  if (!requests.length) return el("div",{class:"panel panel--pad"},"No supported page requests were found. Explore the individual files and connections below.");
  const edges=new Map();
  for (const e of twin.relationships) {
    if (!e.targetId || e.confidence!=="VERIFIED" || !nodes.has(e.targetId)) continue;
    const key=e.sourceId+e.type;
    if (!edges.has(key)) edges.set(key, new Set());
    edges.get(key).add(e.targetId);
  }
  function levels(n) {
    const result=[[n]];
    for (const kind of kinds) {
      const targets=new Set(result.at(-1).flatMap(a=>Array.from(edges.get(a.id+kind)??[])));
      if (!targets.size) break;
      result.push([...targets].map(id=>nodes.get(id)));
    }
    return result;
  }
  const picker=el("select",{class:"choice","aria-label":"Follow a request"},requests.map(n=>el("option",{value:n.id},n.name+" · "+location(n))));
  const wanted=new URLSearchParams(locationQuery()).get("request");
  picker.value=requests.find(n=>n.id===wanted)?.id ?? requests.find(n=>levels(n).length===5)?.id ?? requests[0].id;
  const body=el("div",{"aria-live":"polite"});
  function draw() {
    const start=nodes.get(picker.value), steps=levels(start);
    const issue=scan.findings.find(f=>f.ruleId!=="MOCK-001" && f.call.file===start.file && f.call.line===start.line && f.call.method===start.method && f.call.path===start.path);
    const end=steps.length===5 ? "The code reaches a data model" : issue ? explain(issue)[0] : start.scope==="EXTERNAL" ? "The server address is outside this comparison" : "The map stops at the "+stages[steps.length-1][0].toLowerCase();
    const copy=issue ? explain(issue)[1] : steps.length===5 ? "TraceGap found all five steps in the source. Select any step to inspect its code and direct connections." : "TraceGap could not trace the next step. Some apps handle work directly or use patterns outside this scan.";
    body.replaceChildren(el("div",{class:"proof-body"},el("h2",null,end),el("p",null,copy),
      issue ? el("a",{href:"#/evidence?finding="+issue.id},"See the comparison for "+issue.id+" →") : null,
      el("ol",{class:"journey"},stages.map(([title,desc],i)=>el("li",{class:steps[i]?"reached":"unknown",style:"--i:"+i},
        el("span",{class:"step-id"},"0"+(i+1)),el("h3",null,title),
        steps[i] ? steps[i].map(n=>el("button",{type:"button",onClick:()=>{select(n.id);document.querySelector(".twin-detail").scrollIntoView({block:"center"});}},n.name)) :
          el("small",null,i===steps.length?"Trace stops here":"Unconfirmed"),
        el("p",null,steps[i]?desc:i===steps.length?"No confirmed link to this step.":""))))));
    select(start.id);
  }
  picker.onchange=draw;
  draw();
  return el("section",{class:"panel panel--pad"},el("label",{class:"choice-label"},"Follow a request from the page to the server",picker),body);
}
