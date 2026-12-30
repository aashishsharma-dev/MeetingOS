"use strict";
const $ = id => document.getElementById(id);
const fields = { Amount:"Amount", CloseDate:"Close date", Action:"Action", DueDate:"Due date", Budget:"Budget" };
const methods = { rules:"Rules", qwen:"Local Qwen" };
let samples = [], report, configured = false, busy = false, runs = {};
const time = ms => ms < 1000 ? ms.toFixed(2) + " ms" : (ms/1000).toFixed(2) + " s";
const title = s => s[0].toUpperCase() + s.slice(1);
const pct = v => v == null ? "—" : v.toFixed(1) + "%";
const el = (tag, text, cls) => {
  const node = document.createElement(tag);
  if (text != null) node.textContent = text;
  if (cls) node.className = cls;
  return node;
};
function error(message="") {
  $("error").hidden = !message;
  $("error").textContent = message;
}
async function json(path, body) {
  const options = body ? {method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)} : {};
  const response = await fetch("/api/extraction/" + path,options);
  if (!response.ok) {
    const failure = await response.json().catch(()=>({}));
    throw new Error(failure.detail || "Local extraction failed. Please retry.");
  }
  return response.json();
}
function value(f) {
  if (f.field==="Amount") return (f.currency ? f.currency+" " : "$") + Number(f.value).toLocaleString("en-US");
  if (f.field==="Budget") return f.value ? "Approved" : "Declined";
  return f.value ?? (f.span + " · clarify");
}
function selectEvidence(f, button) {
  for (const row of $("mentions").children) row.setAttribute("aria-pressed", String(row===button));
  $("byline").textContent = f.speaker+" · Line "+f.line+" · "+fields[f.field];
  $("quote").replaceChildren(f.excerpt.slice(0,f.start),el("mark",f.span),f.excerpt.slice(f.end));
  $("caution").textContent = f.caution || "";
}
function display(method) {
  const r=runs[method];
  $("switch").hidden = !runs.qwen;
  for (const key of Object.keys(methods)) {
    const tab=$(key+"-tab");
    tab.setAttribute("aria-pressed",String(key===method));
    if (runs[key]) tab.textContent=methods[key]+" · "+runs[key].items.length+" mentions";
  }
  $("output").hidden=false;
  $("empty").hidden=true;
  $("total").textContent=methods[method]+" · "+r.items.length+" found · "+time(r.elapsed_ms);
  $("mentions").replaceChildren();
  $("evidence").hidden=!r.items.length;
  document.querySelector(".table-head").hidden=!r.items.length;
  for (const f of r.items) {
    const button=el("button",null,"mention");
    const name=el("span"),kind=el("small",title(f.kind),"kind");
    kind.dataset.kind=f.kind;
    name.append(el("strong",fields[f.field]),kind);
    const what=el("span",value(f));
    const ref=el("span","L"+f.line,"ref");
    button.append(name,what,ref);
    button.onclick=button.onfocus=()=>selectEvidence(f,button);
    $("mentions").append(button);
  }
  if (r.items.length) selectEvidence(r.items[0],$("mentions").firstElementChild);
  const notes=[...r.warnings];
  if (method==="qwen") notes.push("Source checks cannot verify meaning. Check the speaker’s words before relying on a claim.");
  if (!r.items.length) notes.unshift("No mentions passed the checks. Read the source before deciding.");
  $("notes").replaceChildren(...notes.map(n=>el("p",n)));
  $("summary").replaceChildren(...r.summary.split("\n").map(s=>el("p",s)));
  $("rejects").hidden=!r.rejected.length;
  $("rejected-count").textContent = r.rejected.length+" excluded by evidence checks";
  $("rejected").replaceChildren(...r.rejected.map(({item,reason})=>
    el("p","L"+item.line+" · "+fields[item.field]+" · "+item.kind+" · “"+item.span+"” — "+reason)));
}
function buttons(lock) {
  busy=lock;
  for (const key of ["sample","date","zone","text","run","open-case"]) $(key).disabled=lock;
  $("compare").disabled=lock||!configured;
}
function clear() {
  error();
  $("length").textContent=$("text").value.length+" / 2,400";
  $("switch").hidden=$("output").hidden=true;
  $("empty").hidden=false;
  $("total").textContent="";
  $("runtime").textContent=configured ? "Qwen runs locally on demand. Allow up to a minute." : "Qwen files unavailable. Rules and recorded results still work.";
  runs={};
}
async function run(compare) {
  if (busy) return;
  clear(); buttons(true);
  const payload={date:$("date").value,timezone:$("zone").value.trim(),text:$("text").value};
  $("runtime").textContent="Reading the speaker turns…";
  try {
    runs.rules=await json("rules",payload);
    display("rules");
    if (compare) {
      $("runtime").textContent="Rules finished. Running Qwen on this Mac…";
      runs.qwen=await json("qwen",payload);
      display("qwen");
      $("runtime").textContent="Both runs complete. Select Rules or Local Qwen to compare.";
    } else {
      $("runtime").textContent=configured ? "Choose Compare with Qwen to run both on this text." : "Qwen files unavailable. View its saved benchmark instead.";
    }
  } catch (exc) {
    error(exc.message);
    $("runtime").textContent=runs.rules ? "Rules finished. No Qwen output was substituted." : "Check the input and try again.";
  } finally { buttons(false); }
}
function choose(id) {
  if (busy) return;
  const source=samples.find(s=>s.id===id);
  if (!source) { clear(); return; }
  $("sample").value=id;
  $("date").value=source.transcript.date;
  $("zone").value=source.transcript.timezone;
  $("text").value=source.transcript.text;
  run(false);
}
function showCase(id) {
  const source=samples.find(s=>s.id===id);
  for (const b of $("cases").children) b.setAttribute("aria-pressed",String(b.dataset.id===id));
  $("case-name").textContent=id+" · "+source.title;
  $("case-source").replaceChildren(...source.transcript.text.split("\n").map((line,index)=>{
    const p=el("p");
    p.append(el("strong","L"+(index+1)),line);
    return p;
  }));
  $("open-case").onclick=()=>{location.hash="extract";choose(id);};
  $("case-results").replaceChildren();
  for (const [key, data] of Object.entries(report.methods)) {
    const c=data.cases[id], section=el("section");
    section.append(el("h3",methods[key]+" · "+time(c.elapsed_ms)));
    if (c.error) section.append(el("p",c.error,"miss"));
    if (!c.correct && c.perfect) section.append(el("p","Correctly returned nothing.","hit"));
    for (const [items,label,cls] of [[c.hits,"Matched","hit"],[c.missing,"Missed","miss"],
                                       [c.unexpected,"Extra","miss"],[c.rejected,"Excluded","miss"]]) {
      for (const item of items) {
        const fact=item.reason ? item.span+" · "+item.reason :
          item.field==="Action" ? "" : value(item);
        section.append(el("p",[label+" L"+item.line,fields[item.field],item.kind,fact].filter(Boolean).join(" · "),cls));
      }
    }
    $("case-results").append(section);
  }
}
function benchmark() {
  const rows=el("tbody"),header=el("thead"),labels=el("tr");
  for (const name of ["Method","Correct","Extra","Missed","Precision","Recall","F1","Median"]) labels.append(el("th",name));
  header.append(labels);
  for (const [key, data] of Object.entries(report.methods)) {
    const s=data.summary, row=el("tr");
    row.append(el("th",methods[key]),el("td",s.correct),el("td",s.extra),el("td",s.missed),
      el("td",pct(s.precision)),el("td",pct(s.recall)),el("td",pct(s.f1),"f1"),el("td",time(s.median_ms)));
    rows.append(row);
  }
  const table=el("table");
  table.setAttribute("aria-label","Exact mention performance");
  table.append(header,rows); $("scores").replaceChildren(table);
  const model=report.methods.qwen;
  $("benchmark-note").textContent=report.count+" synthetic transcripts · "+report.targets+" labeled mentions · "+
    model.metadata.model+". A match requires the correct field, meaning, typed value, currency and exact evidence. "+
    "Extras include "+model.summary.rejected+" excluded Qwen outputs. Median time excludes model startup. Choose a case to inspect the differences.";
  $("cases").replaceChildren();
  for (const s of samples) {
    const b=el("button",null,"case");
    b.dataset.id=s.id;
    b.append(el("b",s.id+" · "+s.title,"case-label"));
    for (const [method,label] of [["rules","Rules"],["qwen","Qwen"]]) {
      const c=report.methods[method].cases[s.id];
      const number=c.correct+c.missed;
      const score=number ? c.correct+"/"+number : c.perfect ? "Pass":"Extra";
      const span=el("span",label+" ");
      span.append(el("b",score)); b.append(span);
    }
    b.onclick=()=>showCase(s.id);
    $("cases").append(b);
  }
  showCase("M01");
}
function route() {
  const onScore=location.hash==="#benchmark";
  $("lab").hidden=onScore;
  $("benchmark").hidden=!onScore;
  $("lab-link").setAttribute("aria-current",onScore?"false":"page");
  $("score-link").setAttribute("aria-current",onScore?"page":"false");
  window.scrollTo(0,0);
}
$("input-panel").onsubmit=event=>{event.preventDefault();run(event.submitter===$("compare"));};
$("rules-tab").onclick=()=>display("rules");
$("qwen-tab").onclick=()=>display("qwen");
$("sample").onchange=event=>choose(event.target.value);
for (const id of ["text","date","zone"]) $(id).oninput=()=>{$("sample").value="custom";clear();};
window.addEventListener("hashchange", route);
(async()=>{
  try {
    const data=await json("examples");
    samples=data.samples; configured=data.qwen_configured;
    for (const s of samples) $("sample").add(new Option(s.id+" · "+s.title,s.id));
    $("sample").add(new Option("Custom transcript","custom"));
    for (const zone of new Set(["UTC",...samples.map(s=>s.transcript.timezone)])) $("zones").append(new Option(zone,zone));
    route();
    choose("M01");
    report=await json("benchmark");
    benchmark();
  } catch(exc) {error("Could not load lab data. "+exc.message);}
})();
