"use strict";
const $ = id => document.getElementById(id);
const put = (id, text) => { $(id).textContent = text; };
const node = (tag, text, cls) => {
  const n = document.createElement(tag);
  if (text != null) n.textContent = text;
  if (cls) n.className = cls;
  return n;
};
const date = value => new Date(value).toLocaleDateString("en-US", {dateStyle:"medium",timeZone:"UTC"});
const quarter = value => "Q" + Math.ceil(Number(value.slice(5,7))/3) + " " + value.slice(0,4);
const amount = (value, currency) => currency+" "+new Intl.NumberFormat("en-US").format(value);
const labels = {blocked:"Matching or access required",clarify:"Clarify before changing",withhold:"Withhold the change",unchanged:"No change needed",review:"Propose for seller review"};
const rule = () => document.querySelector('input[name="rule"]:checked').value;

function quote(item) {
  const box = node("blockquote");
  box.append(node("span",item.speaker+" · L"+item.line+" · "+item.kind,"speaker"));
  // Python indexes Unicode code points. Array.from does the same for speaker text.
  const chars = Array.from(item.excerpt);
  if (item.span !== item.excerpt) {
    box.append(chars.slice(0,item.start).join(""),node("mark",item.span),chars.slice(item.end).join(""));
  } else box.append(item.excerpt);
  return box;
}

function evidence(view) {
  const d = view.deal, f = view.forecast;
  $("practice").hidden = !view.practice;
  put("mid",view.meeting_id+" · "+date(view.meeting_date));
  put("org",view.account || "Customer unverified");
  put("deal",d ? d.name : "No eligible match yet");
  put("detail",d ? [d.id,d.stage,amount(d.amount,d.currency),d.owner].join(" · ") : "Resolve the opportunity before considering changes.");
  $("numbers").hidden = !d;
  const values = [...new Set(f.evidence.map(item=>item.value).filter(Boolean))];
  put("original",d ? date(d.close_date) : "—");
  put("reported-label",values.length>1 ? "Reported dates" : "Reported date");
  put("reported",values.length>1 ? "Conflicting" : values.length ? date(values[0]) : "Unknown");
  $("impact").hidden = !f.days;
  if (f.days) {
    const delta = Math.abs(f.days)+" day"+(Math.abs(f.days)===1?"":"s")+(f.days>0?" later":" earlier");
    const period = f.quarter_shift ? quarter(d.close_date)+" → "+quarter(values[0]) : "Same calendar quarter";
    $("impact").replaceChildren(node("strong",delta+" · "+period),
      f.quarter_shift ? "High risk if changed. Check the fiscal calendar and forecast category." : "Medium risk if changed. Confirm the forecast with the owner.");
  }
  $("quotes").replaceChildren(...f.evidence.map(quote));
  if (!f.evidence.length) $("quotes").append(node("p","No validated signing date in this meeting.","small"));
  put("source",!d ? "No opportunity values have been used." :
    view.match_reference ? "Seller matched order "+view.match_reference+" to "+d.id+". That reply identifies the deal only." :
    "The meeting link, account and primary contact agree.");
  $("match-link").href=$("fix").href="/resolve?meeting="+encodeURIComponent(view.meeting_id);
  $("fix").hidden=!!d;
  $("try").hidden=!!d || view.meeting_id!=="M03";
}

function decision(view) {
  const f = view.forecast, p = f.proposal;
  $("rule").hidden = !view.deal || f.days===null || f.days===0;
  $("assumption").hidden = view.policy.milestone !== "signing";
  $("outcome").dataset.state = f.status;
  put("status-title",labels[f.status]);
  put("explanation",f.reason);
  put("action",f.next_step);
  $("proposal").hidden=!p;
  $("proposal").replaceChildren();
  if(p) $("proposal").append(node("strong",date(p.original)+" → "+date(p.proposed)),
    node("p","Validation passed · "+p.risk+" risk · Approval required"),node("p",p.uncertainty));
  $("checks").replaceChildren(...f.checks.map(c=>{
    const li=node("li");
    const icon=node("i",{pass:"✓",check:"?",stop:"!",same:"="}[c.result],c.result);
    icon.setAttribute("aria-hidden","true");
    li.append(icon,node("strong",c.label),node("span",c.detail));
    return li;
  }));
}

function signals(view) {
  const area=$("signals");
  area.replaceChildren();
  function row(title,label,quotes,notes) {
    const part=node("article"), heading=node("div"), sources=node("div"), explanation=node("div");
    heading.append(node("strong",title),node("span",label,"kind"));
    sources.append(...quotes);
    explanation.append(...notes.filter(Boolean).map(text=>node("p",text)));
    part.append(heading,sources,explanation);
    area.append(part);
  }
  for (const x of view.financials) {
    const format=value=>x.field==="Amount" ? amount(value,view.deal.currency) : (value?"Yes":"No");
    const p=x.proposal;
    row(x.field==="Amount"?"Amount":"Budget confirmed",labels[x.status],x.evidence.map(quote),
      ["Current value · "+format(x.original),x.reason,p && "Proposed · "+format(p.proposed)+" · "+p.risk+" risk · Approval required",p && p.uncertainty]);
  }
  for (const item of view.follow_ups) {
    const quotes=[quote(item.evidence)], due=item.due;
    if(item.context) quotes.unshift(node("p","L"+(item.evidence.line-1)+" · "+item.context,"small"));
    row(item.evidence.kind==="request"?"Request":"Speaker commitment",item.existing_task?"Possible duplicate":"No task created",quotes,
      [item.guidance,due && (due.value?"Date mentioned · "+date(due.value):"Date unclear · "+due.span),due && due.caution]);
  }
  $("other").hidden=!area.childElementCount;
}

let generation=0;
async function loadView() {
  const current=++generation;
  $("problem").hidden=true;
  $("content").setAttribute("aria-busy","true");
  try {
    if ($("scenario").disabled) {
      const result=await fetch("/api/matches");
      if (!result.ok) throw new Error("Could not load saved meetings.");
      for(const m of await result.json()) $("scenario").add(new Option(m.id+" · "+m.title,m.id));
      const requested=new URLSearchParams(location.search).get("meeting") || "practice";
      if ([...$("scenario").options].some(o=>o.value===requested)) $("scenario").value=requested;
      $("scenario").disabled=false;
    }
    const scenario=$("scenario").value;
    if (rule()!=="signing") $("final").checked=false;
    const query=new URLSearchParams({milestone:rule(),final:String($("final").checked)});
    const response=await fetch("/api/recommendations/"+encodeURIComponent(scenario)+"?"+query);
    const view=await response.json();
    if(current!==generation)return;
    if (!response.ok) throw new Error(typeof view.detail==="string"?view.detail:"Check the meeting and forecast rule.");
    evidence(view);
    decision(view);
    signals(view);
    $("content").hidden=false;
    history.replaceState(null,"","/recommend?meeting="+encodeURIComponent(scenario));
  } catch(error) {
    if (current!==generation) return;
    $("content").hidden=$("practice").hidden=true;
    $("problem").hidden=false;
    put("error",error.message);
  } finally {
    if(current===generation) $("content").removeAttribute("aria-busy");
  }
}
$("scenario").onchange=()=>{
  document.querySelector('[value="unknown"]').checked=true;
  $("final").checked=false;
  $("content").hidden=$("practice").hidden=true;
  loadView();
};
$("rule").onchange=loadView;
$("reload").onclick=loadView;
loadView();
