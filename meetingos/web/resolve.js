"use strict";
const $ = id => document.getElementById(id);
const put = (id, text) => { $(id).textContent = text; };
const node = (tag, text, cls) => {
  const element = document.createElement(tag);
  if (text != null) element.textContent = text;
  if (cls) element.className = cls;
  return element;
};
const date = value => new Date(value).toLocaleDateString("en-US", {dateStyle:"medium",timeZone:"UTC"});
const statuses = {ambiguous:"Needs clarification",needs_confirmation:"Choose a deal",confirmed:"Confirmed",linked:"Verified link",blocked:"Blocked"};
let current, selected, busy = false;
function choice() {
  const correct = selected && (!current.reply_ref || selected.order_ref === current.reply_ref);
  $("match-check").dataset.error = String(!!selected && !correct);
  put("match-check", !selected ? "Select a verified deal above." : !correct ?
    "The order references differ. Check the other deal." : "Only the local match will be saved.");
  $("confirm").disabled = !correct || $("reason").value.trim().length < 4;
}
function card(deal) {
  const canChoose = current.status === "needs_confirmation";
  const box = node(canChoose ? "label" : "div", null, "deal");
  box.dataset.picked = String(current.target_id === deal.id);
  const top = node("div", null, "top");
  top.append(node("code",deal.id));
  if (canChoose) {
    const radio = node("input");
    radio.name = "target";
    radio.type = "radio";
    radio.value = deal.id;
    radio.setAttribute("aria-label",deal.id + " · " + deal.name);
    radio.onchange = () => {
      selected = deal;
      for (const el of $("deals").children) el.dataset.picked = String(el === box);
      if (current.reply_ref) $("reason").value = deal.order_ref === current.reply_ref ?
        "The simulated follow-up confirms order " + deal.order_ref + "." : "";
      choice();
    };
    top.append(radio);
  } else if (current.target_id === deal.id) top.append(node("small","Matched"));
  const amount=new Intl.NumberFormat("en-US",{maximumFractionDigits:0}).format(deal.amount);
  box.append(top,node("strong",deal.name),node("p",deal.currency+" "+amount,"price"));
  const details=node("dl");
  const fields=[["Stage",deal.stage],["Close date",date(deal.close_date)],["Owner",deal.owner]];
  if(deal.order_ref) fields.push(["Order reference",deal.order_ref]);
  for (const [label,value] of fields) {
    const group=node("div");
    group.append(node("dt",label),node("dd",value,label==="Order reference"?"order":null));
    details.append(group);
  }
  box.append(details);
  return box;
}
function render(match) {
  current=match;
  selected=null;
  $("reason").value="";
  $("meeting").value=match.meeting_id;
  $("to-recommend").href=$("next-step").href="/recommend?meeting="+encodeURIComponent(match.meeting_id);
  $("next-step").hidden=!match.target_id;
  put("date",date(match.date));
  put("person",match.contact ? match.contact+" · "+match.contact_id : "Contact unverified");
  put("email",match.email);
  put("company",match.account ? match.account+" · "+match.account_id : "Account unverified");
  put("linecount",match.lines.length+" lines");
  $("transcript").replaceChildren(...match.lines.map(({speaker,text},index)=>{
    const row=node("li"),body=node("div");
    body.append(node("strong",speaker),text);
    row.append(node("span","L"+(index+1),"number"),body);
    return row;
  }));
  $("dates").hidden=!match.date_mentions.length;
  $("mentions").replaceChildren(...match.date_mentions.map(t=>node("p",t)));
  if (match.date_mentions.length>1) $("mentions").append(node("p","Multiple dates need separate review."));
  put("state",statuses[match.status]);
  $("state").dataset.status=match.status;
  const n=match.candidates.length;
  put("scope",match.status==="linked" ? "One verified meeting link · Account and contact matched" :
    n ? n+" eligible "+(n===1?"deal":"deals")+" · Same account and primary contact" : "No eligible target for this meeting");
  put("access",n ? "Open and writable · CloseDate "+(match.date_access?"is editable":"is restricted")+" · Selection cannot change it" : "Matching stops here. Check the source relationship and permissions.");
  $("deals").replaceChildren(...match.candidates.map(card));
  $("reply").hidden=!match.reply;
  put("answer",match.reply||"");
  $("outdated").hidden=!match.prior_context;
  const target=match.candidates.find(d=>d.id===match.target_id);
  put("decision-title",target ? "Matched to "+target.name+" · "+target.id :
    match.can_clarify ? "Which order did legal confirm?" :
    match.status==="blocked" ? "Matching stopped" : "Confirm the opportunity");
  put("explanation",match.explanation);
  $("clarification").hidden=!match.can_clarify;
  $("confirming").hidden=match.status!=="needs_confirmation";
  choice();
  $("history-block").hidden=!match.events.length;
  $("history").replaceChildren(...match.events.map(e=>{
    const item=node("li");
    const where=e.opportunity_id ? e.opportunity_id+" · Version "+e.record_version : "Simulated reply";
    item.append(node("strong",where+" · "+e.actor+" · "+new Date(e.at).toLocaleString()),e.reason);
    return item;
  }));
  $("content").hidden=false;
}
async function fetchJSON(path,body) {
  const result=await fetch("/api/matches"+path,body ? {
    method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)
  } : {});
  const data=await result.json();
  if (!result.ok) throw new Error(data.detail || "Unable to load this meeting.");
  return data;
}
async function show(action="") {
  if (busy) return;
  busy=true;
  $("meeting").disabled=true;
  $("content").inert=true;
  $("problem").hidden=true;
  put("message",action?"Checking the latest records…":"Looking up the meeting…");
  try {
    if (!$("meeting").options.length) {
      const meetings=await fetchJSON("");
      for (const m of meetings) $("meeting").add(new Option(m.id+" · "+m.title,m.id));
      const requested=new URLSearchParams(location.search).get("meeting");
      $("meeting").value=meetings.some(m=>m.id===requested)?requested:"M03";
    }
    const body=action ? {revision:current.revision} : undefined;
    if(action==="confirm") Object.assign(body,{opportunity_id:selected.id,reason:$("reason").value.trim()});
    const path="/"+encodeURIComponent($("meeting").value)+(action?"/"+action:"");
    const match=await fetchJSON(path,body);
    render(match);
    history.replaceState(null,"","/resolve?meeting="+encodeURIComponent(match.meeting_id));
  } catch(exc) {
    $("content").hidden=true;
    $("problem").hidden=false;
    put("error",exc instanceof TypeError ? "The local server could not be reached." : exc.message);
  } finally {
    $("content").inert=false;
    $("meeting").disabled=false;
    put("message","");
    busy=false;
    if(action==="clarify") $("deals").querySelector("input")?.focus();
  }
}
$("meeting").onchange=()=>show();
$("reload").onclick=()=>show();
$("reason").oninput=choice;
$("clarify").onclick=()=>show("clarify");
$("choice").onsubmit=e=>{e.preventDefault();if (!$("confirm").disabled) show("confirm");};
show();
