"use strict";

const $ = id => document.getElementById(id);
const esc = text => String(text ?? "").replace(/[&<>"']/g, char => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[char]));
const paths = {
  inbox:"M4 4h16l2 10v6H2v-6L4 4ZM2 14h6l2 3h4l2-3h6",
  meetings:"M5 5h14a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2Zm2-3v6m10-6v6M3 11h18M7 15h2m4 0h2",
  tasks:"M20 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h10M8 11l4 4L22 4",
  activity:"M3 10a9 9 0 1 1 1.4 7M3 4v6h6m3-3v6l3 2",
  right:"m9 6 6 6-6 6", arrow:"M4 12h16m-6-6 6 6-6 6",back:"M20 12H4m6 6-6-6 6-6",
  refresh:"M4 10a8.5 8.5 0 0 1 15-4l2 3M21 4v5h-5m4 5a8.5 8.5 0 0 1-15 4l-2-3m0 5v-5h5",
  check:"m4 12 5 5L20 6",
  message:"M5 4h14a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2h-9l-6 4v-4a2 2 0 0 1-1-2V6a2 2 0 0 1 2-2Z",
  search:"M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0Zm-2 5 6 6",
  document:"M5 3h9l5 5v13H5ZM14 3v5h5M9 12h6M9 16h5",
  video:"M5 6h9a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2ZM16 10l6-4v12l-6-4",
  copy:"M8 8h12v13H8ZM4 16H3V3h12v1",close:"m6 6 12 12M6 18 18 6",
  person:"M16 8a4 4 0 1 1-8 0 4 4 0 1 1 8 0ZM4 21a8 7 0 0 1 16 0",
  northbank:"M4 19V5l8 8V5l8 8v6l-8-8v8L4 11",
  acme:"M3 19 12 4l9 15h-5l-4-7-4 7H3Z",service:"m12 3 9 5v9l-9 5-9-5V8Zm0 10 9-5m-9 5L3 8m9 5v9",
  logistics:"M5 3v13h14v5H5a4 4 0 0 1-4-4V3Zm5 0v8h10",
  juniper:"M12 2v20M2 12h20M5 5l14 14M5 19 19 5",
};
const icon = (name,size=17) => `<svg aria-hidden="true" viewBox="0 0 24 24" width="${size}" height="${size}" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="${paths[name]}"/></svg>`;
const dot = '<i aria-hidden="true"></i>';
const labels = {CloseDate:"Close date",Amount:"Amount",Budget_Confirmed__c:"Budget confirmed"};
const pages = {inbox:"Inbox",meetings:"Meetings",tasks:"Action items",activity:"Activity"};
const events = {approve:"Approved",reject:"Rejected",edit:"Edited",clarify:"Drafted a question about",reopen:"Reopened"};
const date = (s,year=false) => new Date(s+"T12:00:00Z").toLocaleDateString("en-US",{month:"short",day:"numeric",...(year?{year:"numeric"}:{}),timeZone:"UTC"});
const time = s => new Date("2000-01-01T"+s+":00Z").toLocaleTimeString("en-US",{hour:"numeric",minute:"2-digit",timeZone:"UTC"});
const stamp = s => new Date(s).toLocaleString("en-US",{month:"short",day:"numeric",hour:"numeric",minute:"2-digit"});
const num = (n,unit) => n+" "+unit+(n===1?"":"s");
const tag = (s,color="") => `<span class="tag ${color}">${esc(s)}</span>`;
const empty = (title,hint="") => `<div class="panel empty"><h2>${esc(title)}</h2>${esc(hint)}</div>`;
const title = (heading,desc) => `<div class="heading"><div><h1>${esc(heading)}</h1><p class="sub">${esc(desc)}</p></div></div>`;
const navlink = (href,label) => `<a class="go" href="#${href}">${esc(label)} ${icon("arrow",15)}</a>`;
const section = (name,link="") => `<div class="section between"><h2>${esc(name)}</h2>${link}</div>`;
const btn = (action,label,css="",extra="") => `<button type="button" class="btn ${css}" data-do="${action}" ${extra}>${label}</button>`;
const mark = m => {
  const kind=m.account.startsWith("Northbank")?"northbank":m.account.includes("Logistics")?"logistics":m.account.includes("Juniper")?"juniper":m.contact==="Mateo Ross"?"service":"acme";
  return `<span class="mark ${kind}">${icon(kind,23)}</span>`;
};
function value(m,f,v){
  if(f==="CloseDate")return date(v,true);
  if(f==="Amount")return m.review.deal.currency+" "+Number(v).toLocaleString("en-US");
  return v?"Yes":"No";
}
const pair = (m,f,from,to) => `<div class="value-pair"><span>${esc(value(m,f,from))}</span>${icon("arrow")}<strong>${esc(value(m,f,to))}</strong></div>`;
let meetings=[], seller="", current, today, busy=false, initialized=false, toastTimer;
let search="",filter="all",taskFilter="open";
const modal=$("editor"), page=$("page");
$("refresh").innerHTML=icon("refresh");
const route=()=>location.hash.slice(1).split("/");
const href=m=>"#meeting/"+m.id;
const approved = m => m.review?.plans[0]?.changes||[];
const saved = m => (m.review?.operations||[]).filter(o=>o.status==="applied");
const tasks = () => meetings.flatMap(m=>m.followups.map(t=>({...t,m}))).sort((a,b)=>(a.due||"z").localeCompare(b.due||"z"));
const active = m => !["Done","Recap only"].includes(status(m)[0]);
function status(m){
  if(m.pending_operation)return ["Check save","gold"];
  if(m.error)return ["Review paused","red"];
  if(!m.fields.length)return ["Recap only",""];
  if(!m.review)return m.match.candidates.length>1?["Confirm deal","gold"]:["To review","blue"];
  if(approved(m).length)return ["Ready to apply","green"];
  if(m.review.items.some(i=>i.state==="unsupported"||i.state==="question"))return ["Needs follow-up","gold"];
  if(m.review.items.some(i=>i.state==="pending"))return [saved(m).length?"Partly reviewed":"To review","blue"];
  return ["Done","green"];
}
function sidebar(view){
  const counts={inbox:meetings.filter(active).length,tasks:tasks().filter(t=>!t.completed).length};
  $("menu").innerHTML=Object.entries(pages).map(([k,v])=>`<a href="#${k}" ${view===k?'aria-current="page"':""}>${icon(k,18)}${v}${counts[k]?`<span class="badge">${counts[k]}</span>`:""}</a>`).join("");
  $("crumb").innerHTML=current?`<a href="#meetings">Meetings</a>${icon("right",13)}Review`:esc(pages[view]);
  document.title=(current?.title||pages[view])+" · MeetingOS";
}
function meetingRow(m){
  return `<a class="row" href="${href(m)}">${mark(m)}
    <div class="grow"><b>${esc(m.title)}</b><div class="dim">${esc(m.account)} · ${esc(m.contact||"Verify access")}</div></div>
    <div class="tail">${tag(...status(m))}<small>${date(m.date)} · ${time(m.ended)}</small></div>
    <span class="go">${icon("right")}</span></a>`;
}
function checklist(t,compact=false){
  const due=t.due?(t.due===today?"Today":date(t.due)):"";
  const text=t.text.replace(/^(I'll |I will |Please )/i,"").replace(/ by [A-Za-z]+ \d{1,2}, \d{4}\.$/,"").replace(/\.$/,"");
  const task=esc(text.charAt(0).toUpperCase()+text.slice(1));
  const when=`<span class="due ${t.due===today&&!t.completed?"today":""}">${t.completed?"Completed":esc(due)}</span>`;
  const name=`<span class="taskname">${task}</span>`;
  return `<div class="taskrow ${t.completed?"done":""}">
    <input type="checkbox" data-key="${t.m.id}" data-line="${t.line}" aria-label="${task}" ${t.completed?"checked":""}>
    <div class="grow">${compact?`<button class="source-link" data-do="source" data-line="${t.line}">${task}</button><small>${t.kind==="commitment"?"Your commitment":"Customer request"} · ${when}</small>`:`<a href="${href(t.m)}">${name}<small>${esc(t.m.account)} · ${t.kind==="commitment"?"Your commitment":"Customer request"}</small></a>`}</div>
    ${compact?"":when}</div>`;
}
function wave(){
  let bars="";
  for(let x=0;x<390;x+=6){
    const bell=(center,spread)=>Math.exp(-(((x-center)/spread)**2));
    const h=(3+80*bell(96,30)+26*bell(139,12)+158*bell(202,35)+87*bell(273,23)+41*bell(332,22))*(0.29+0.71*Math.abs(Math.sin(x*0.8)));
    bars+=`<path d="M${x} ${112-h/2}v${h}" opacity="${Math.min(x/210,0.55)}"/>`;
  }
  return `<svg class="wave" aria-hidden="true" viewBox="0 0 390 224" fill="none" stroke="#2a9985" stroke-linecap="round" stroke-width="2.7">${bars}</svg>`;
}
function home(){
  const queue=meetings.filter(active).sort((a,b)=>Number(!!b.pending_operation)-Number(!!a.pending_operation));
  const [m,...others]=queue, open=tasks().filter(t=>!t.completed);
  const day=new Date(today+"T12:00:00Z").toLocaleDateString("en-US",{weekday:"long",month:"long",day:"numeric",year:"numeric",timeZone:"UTC"});
  return `<div class="heading"><div><h1>Good morning, ${esc(seller.split(" ")[0])}</h1><p class="sub">${queue.length?`${num(queue.length,"meeting")} to review · ${num(open.length,"open action item")}`:"You're caught up on meeting reviews."}</p></div>
    <span class="subline">${icon("meetings",16)} ${day}</span></div>
    ${m?`<section class="panel feature">${wave()}
      <div class="flag">${icon("video",17)} ${m.pending_operation?"Check save status":m===meetings[0]?"Latest meeting":"Next review"} <span class="light">· Ended ${m.date===today?"":date(m.date)+" "}at ${time(m.ended)} CT</span></div>
      <div class="customer">${mark(m)}<div><h2>${esc(m.title)}</h2><p>${esc(m.account)} · ${esc(m.contact||"Check access")}</p></div></div>
      <div class="subline">${icon("document",16)} ${m.review||m.error?status(m)[0]:num(m.fields.length,"potential update")} ${dot} ${num(m.followups.filter(t=>!t.completed).length,"open action item")}</div>
      <a class="btn primary" href="${href(m)}">${m.pending_operation?"Check outcome":m.review?"Continue review":"Review meeting"} ${icon("arrow")}</a></section>`:empty("Reviews complete","Revisit your decisions in Activity.")}
    ${others.length?`${section("Also awaiting review",navlink("meetings","All meetings"))}<div class="panel list">${others.map(meetingRow).join("")}</div>`:""}
    ${section("My action items",navlink("tasks","View all"))}
    ${open.length?`<div class="panel list">${open.slice(0,3).map(t=>checklist(t)).join("")}</div>`:empty("No open action items")}
  `;
}
function meetingList(){
  const list=meetings.filter(m=>(filter==="all"||active(m)===(filter==="open")) &&
    [m.account,m.title,m.contact,m.order,m.review?.deal.name].join(" ").toLowerCase().includes(search.toLowerCase().trim()));
  $("results").innerHTML=list.length?list.map(meetingRow).join(""):empty("No meetings found","Try another name or status.");
}
function library(){
  page.innerHTML=title("Meetings","Find a customer conversation, review its evidence or revisit a decision.")+`
    <div class="filters"><label class="search">${icon("search")}<input type="search" id="search" aria-label="Search meetings" placeholder="Search meetings, accounts or people" value="${esc(search)}"></label>
    <select id="filter" aria-label="Filter meetings"><option value="all">All meetings</option><option value="open">Needs review</option><option value="closed">No review needed</option></select></div>
    <div class="panel list" id="results" aria-live="polite"></div>`;
  $("filter").value=filter;
  $("search").oninput=e=>{search=e.target.value;meetingList()};
  $("filter").onchange=e=>{filter=e.target.value;meetingList()};
  meetingList();
}
function actions(){
  const all=tasks(),open=all.filter(t=>!t.completed);
  const list=taskFilter==="open"?open:all.filter(t=>t.completed);
  return title("Action items","Your commitments and customer requests. Checking an item only updates this list.")+
    `<div class="filters">${["open","completed"].map((k,i)=>btn(k,i?"Completed ("+(all.length-open.length)+")":"Open ("+open.length+")","",`aria-pressed="${taskFilter===k}"`)).join("")}</div>
     ${list.length?`<div class="panel list">${list.map(t=>checklist(t)).join("")}</div>`:empty(taskFilter==="open"?"All caught up":"No completed items yet")}`;
}
function historyPage(){
  const all=[];
  for(const m of meetings){
    for(const event of m.decisions||[]){
      all.push({m,at:event.at,icon:"document",name:events[event.action]+" "+labels[event.field].toLowerCase(),detail:value(m,event.field,event.value)+(event.note?" · "+event.note:"")});
    }
    for(const op of m.review?.operations||[]){
      const name={applied:"Salesforce updated",blocked:"Save stopped",unknown:"Save unconfirmed",retryable:"Retry available"}[op.status];
      const detail=op.plan.changes.map(c=>labels[c.field]+" → "+value(m,c.field,c.proposed)).join(" · ");
      all.push({m,at:op.history.at(-1).at,icon:"activity",name,detail:detail+(op.receipt?" · "+op.receipt.receipt_id:"")+(op.receipt?.task_id?" · Reminder created":"")});
    }
    for(const t of m.followups.filter(i=>i.completed))all.push({m,at:t.completed,icon:"tasks",name:"Follow-up completed",detail:t.text});
  }
  return title("Activity","Field decisions, saved updates and completed follow-ups. Times reflect your local activity.")+
    (all.length?`<div class="panel list">${all.sort((a,b)=>b.at.localeCompare(a.at)).map(e=>`
      <a class="history-row" href="${href(e.m)}"><span class="circle">${icon(e.icon,16)}</span><div class="grow"><b>${esc(e.name)}</b>
      <small>${esc(e.m.account)} · ${esc(e.m.title)}</small><div class="dim">${esc(e.detail)}</div></div><time>${stamp(e.at)}</time></a>`).join("")}</div>`:empty("No activity yet","Your decisions will appear here as you review meetings.")+`<p class="section">${navlink("inbox","Go to inbox")}</p>`);
}

function sources(m){
  return `<details id="transcript" class="panel transcript"><summary>Transcript · ${num(m.lines.length,"line")}</summary>
    ${m.lines.map((l,i)=>`<div class="speech" id="line-${i+1}" tabindex="-1"><small>${i+1} · ${esc(l.speaker)}</small>${esc(l.text)}</div>`).join("")}</details>`;
}
function matchView(m){
  const deals=m.match.candidates;
  const eligible=deals.filter(d=>m.order?d.order_ref===m.order:!d.order_ref&&deals.length===1);
  return `<section class="panel padded"><h2>Confirm the opportunity</h2>
    <p class="caption">${deals.length>1?"Several deals are open for this contact. ":""}${m.order?`The meeting invitation references order <b>${esc(m.order)}</b>.`:"Check this deal against the meeting invitation."} Confirming a match leaves Salesforce unchanged.</p>
    ${deals.slice().sort((a,b)=>Number(eligible.includes(b))-Number(eligible.includes(a))).map(d=>{
      const match=eligible.length===1&&eligible.includes(d);
      return `<div class="choice ${match?"active":""}">
        <div class="between"><b>${esc(d.name)}</b>${match?tag(m.order?"Order matches":"Contact matches","green"):""}</div>
        <p class="dim">${esc([d.id,d.order_ref,d.stage,d.currency+" "+d.amount.toLocaleString("en-US")].filter(Boolean).join(" · "))}</p>
        ${match?btn("match","Confirm opportunity "+icon("arrow",15),"primary",`data-target="${esc(d.id)}"`):""}
        </div>`;
    }).join("")}
    ${eligible.length!==1?'<div class="notice caution">No unique match. Verify the order with the customer before proceeding.</div>':""}</section>`;
}
function fieldRow(m,i){
  const c=i.change, f=c.field, closed=["question","rejected"].includes(i.state);
  const names={pending:i.renewal?"Renew approval":"Pending",approved:"Approved",question:"Clarification",rejected:"Rejected",unsupported:"Needs evidence",unchanged:"No change"};
  const colors={approved:"green",pending:"blue",question:"gold",unsupported:"gold"};
  const note=i.history.at(-1)?.note;
  const label=i.renewal?"Renew approval":"Approve";
  const explain=f==="CloseDate"?"Meridian uses final signature as the expected close. If a purchase order or another condition is outstanding, ask for clarification.":c.explanation;
  return `<article class="item" data-field="${f}" aria-label="${labels[f]}">
    <div class="between"><h3>${labels[f]}</h3>${tag(names[i.state],colors[i.state])}</div>
    ${pair(m,f,c.original,i.value)}
    <blockquote>“${esc(c.excerpt)}”</blockquote>
    <button class="source-link" data-do="source" data-line="${c.line}">${esc(c.speaker)} · View line ${c.line}</button>
    ${f==="CloseDate"&&!closed?`<p class="notice caution">Confirm final signature sets the close date.${m.review.deal.stage==="Qualification"?" This opportunity is still in Qualification.":""}</p>`:""}
    ${i.stale&&i.state!=="rejected"?`<p class="notice caution">${closed?"The record changed. Reopen and verify this question before using it in a new draft.":"The record or evidence changed. Check the current values before approving."}</p>`:""}
    ${i.state==="unsupported"?'<p class="notice caution">The edit differs from the evidence. Request clarification or restore the supported value before approval.</p>':""}
    ${note?`<p class="caption">${i.state==="question"?"Question":"Private note"} · ${esc(note)}</p>`:""}
    <details><summary>${esc(c.risk[0].toUpperCase()+c.risk.slice(1))} risk · Why this change?</summary>
      <p class="note">${esc(explain)} ${esc(c.uncertainty)}</p>
      ${i.history.slice().reverse().map(e=>`<p class="note">${esc(stamp(e.at))} · ${events[e.action]} · ${esc(value(m,f,e.value))} ${e.note?"· "+esc(e.note):""}</p>`).join("")}</details>
    <div class="actions">${closed?btn("reopen","Reopen"):
      (i.state==="pending"?btn("approve",icon("check",15)+" "+label,"primary"):"")+
      btn("edit","Edit")+btn("clarify","Ask for clarification")+
      '<button class="quiet" data-do="reject">Reject</button>'}</div>
  </article>`;
}
function receipts(m){
  return saved(m).map(op=>`<section class="panel padded outcome">
      <h2 class="inline">${icon("check",19)} Salesforce updated</h2>
      <p class="caption">${esc(m.review.deal.name)} · ${num(op.plan.changes.length,"field")} saved in the simulation.</p>
      ${op.plan.changes.map(c=>`<small>${labels[c.field]}</small>${pair(m,c.field,c.original,c.proposed)}`).join("")}
      ${op.receipt.task_id?`<p class="caption">Task created · ${esc(op.plan.task.subject)} · Due ${date(op.plan.task.due_date)}</p>`:""}
      <span class="small">Receipt ${esc(op.receipt.receipt_id)} · ${esc(op.plan.opportunity_id)} · v${op.plan.version} → v${op.receipt.after_version}</span>
      ${navlink("activity","View activity")}</section>`).join("");
}
function dealBox(m){
  const d=m.review.deal;
  return `<section class="panel well"><span class="section-label">Salesforce opportunity</span><h3>${esc(d.name)}</h3>
    <p class="dim">${esc(d.id)}${d.order_ref?" · "+esc(d.order_ref):""} · v${d.version}</p>
    <div class="data">${[["Stage",d.stage],["Owner",d.owner],["Close date",date(d.close_date,true)],["Amount",value(m,"Amount",d.amount)]].map(([k,v])=>`<div><small>${k}</small><b>${esc(v)}</b></div>`).join("")}</div>
  </section>`;
}
function reviewView(m){
  const v=m.review, n=approved(m).length, complete=!active(m);
  const latest=v.operations[0];
  const state=latest?.status;
  const info={blocked:"The save stopped because the record or approval changed. Review current values before continuing.",retryable:"No updates were saved. Review the details before trying again."};
  const excluded=Object.entries(v.reasons).filter(([f])=>m.fields.includes(f==="Budget_Confirmed__c"?"Budget":f));
  return `${receipts(m)}
    ${info[state]?`<p class="notice caution">${info[state]}</p>`:""}
    ${v.items.length?`<section class="panel"><div class="panel-title">
    ${complete?"<h2>Excluded fields</h2>":`<div class="between"><h2>Salesforce updates</h2>${tag(n+" of "+v.items.length+" approved",n?"green":"")}</div>
    <p class="dim">Current → proposed. Only approved fields will be included in the final review.</p>`}</div>
    ${v.items.map(i=>fieldRow(m,i)).join("")}</section>`:""}
    ${excluded.length?`<section class="panel well"><h3>Left unchanged</h3>${excluded.map(([f,why])=>`<p class="caption">${labels[f]} · ${esc(why)}</p>`).join("")}</section>`:""}
    ${complete?`<section class="panel padded between"><div><h3>Review complete</h3><p class="dim">${saved(m).length?"Your decisions are saved.":"No changes were applied."}</p></div>${navlink("inbox","Back to inbox")}</section>`:""}
    ${n?`<div class="sticky"><div><b>${num(n,"field")} approved</b><small>Salesforce is unchanged until you apply.</small></div>${btn("preview","Review &amp; apply "+icon("arrow",15),"primary")}</div>`:""}`;
}
function detail(m){
  const header=`<a class="go back" href="#inbox">${icon("back",15)} Inbox</a><div class="heading">
    <div class="company">${mark(m)}<div><h1>${esc(m.title)}</h1>
      <div class="subline">${esc(m.account)} ${dot} ${date(m.date,true)} ${dot} ${m.minutes} min</div></div></div>
      ${tag(...status(m))}</div>`;
  if(m.pending_operation)return header+`<section class="panel padded"><h2>Did the changes save?</h2><p class="sub">The result is unconfirmed. Check the existing request before making further changes.</p><div class="section">${btn("check","Check outcome","primary")}</div></section>`;
  if(m.error)return header+empty("Review paused",m.error);
  const recap=`<section class="panel well"><h3>Meeting recap</h3><p class="caption">${esc(m.summary)}</p><p class="subline">${icon("person",14)} ${esc(m.contact)} and you</p></section>`;
  const todos=m.followups.length?`<section class="panel well"><h3>Action items</h3><div class="list actionlist">${m.followups.map(t=>checklist({...t,m},true)).join("")}</div></section>`:"";
  const questions=openQuestions(m).length;
  const draft=`<section class="panel well"><h3>Follow-up draft</h3><p class="caption">${questions?num(questions,"open question")+" included. ":""}Edit and copy your note. Nothing is sent.</p>
    ${btn("draft",icon("message",15)+" Open draft")}</section>`;
  const content=m.review?reviewView(m):m.fields.length?matchView(m):empty("No Salesforce changes","This conversation is available for reference.");
  return header+`<div class="layout"><div class="stack">${content}</div>
    <div class="stack">${m.review?dealBox(m):""}${recap}${sources(m)}${todos}${draft}</div></div>`;
}

function render(){
  const [tab,key]=route();
  current=tab==="meeting"?meetings.find(m=>m.id===key):undefined;
  const view=current?"meetings":Object.hasOwn(pages,tab)?tab:"inbox";
  sidebar(view);
  if(current)page.innerHTML=detail(current);
  else if(tab==="meeting")page.innerHTML=empty("Meeting unavailable","Return to your inbox to find an available meeting.");
  else if(view==="meetings")library();
  else page.innerHTML=view==="tasks"?actions():view==="activity"?historyPage():home();
}
function notify(text){
  clearTimeout(toastTimer);
  $("notice").textContent=text;
  toastTimer=setTimeout(()=>$("notice").textContent="",3200);
}
function showDialog(heading,content,action,submit,kind="primary"){
  notify("");
  modal.innerHTML=`<form><div class="between"><h2 id="dialog-title">${esc(heading)}</h2>
    <button type="button" class="quiet" data-dismiss aria-label="Close">${icon("close")}</button></div>
    ${content}<p role="alert"></p>
    <div class="actions"><button class="btn" type="button" data-dismiss>Cancel</button><button class="btn ${kind}" type="submit">${action}</button></div></form>`;
  modal.querySelectorAll("[data-dismiss]").forEach(b=>b.onclick=()=>modal.close());
  modal.querySelector("form").onsubmit=e=>{e.preventDefault();if(!busy)submit(new FormData(e.target))};
  modal.showModal();
}
function fieldDialog(i,action){
  const c=i.change, f=c.field, editing=action==="edit";
  const input=f==="Budget_Confirmed__c"?`<select name="value"><option value="true">Yes</option><option value="false">No</option></select>`:
    `<input name="value" type="${f==="Amount"?"number":"date"}" ${f==="Amount"?'min="1" max="999999999" step="1"':`min="${current.date}"`} required value="${esc(i.value)}">`;
  const [heading,caption,tip,save]={
    edit:["Edit "+labels[f].toLowerCase(),"Reason for correction","An edit cancels approval. A value outside the quoted evidence needs clarification.","Save edit"],
    clarify:["Ask for clarification","Question for "+current.contact,"This field stays out of the update. Your question goes into the unsent draft.","Save question"],
    reject:["Reject "+labels[f].toLowerCase(),"Reason for rejection","Only this field is excluded. This note stays private.","Reject field"]
  }[action];
  showDialog(heading,`<div class="notice">${esc(c.excerpt)}</div>
    ${editing?`<label>New value ${f==="Amount"?"("+esc(current.review.deal.currency)+")":""}${input}</label>`:""}
    <label>${esc(caption)}<textarea name="note" minlength="4" maxlength="320" required rows="3"></textarea></label>
    <p class="note">${tip}</p>`,save,form=>{
      const extra={note:form.get("note").trim()};
      if(extra.note.length<4){modal.querySelector("[role=alert]").textContent="Enter at least four characters.";return}
      if(editing){
        const raw=form.get("value");
        extra.value=f==="Amount"?Number(raw):f==="CloseDate"?raw:raw==="true";
        if(extra.value===i.value){modal.querySelector("[role=alert]").textContent="Change the value or cancel to keep it.";return}
      }
      decide(i,action,extra);
    },action==="reject"?"danger":"primary");
  const field=modal.querySelector(editing?"[name=value]":"textarea");
  if(editing)field.value=String(i.value);
  field.focus();
}
function preview(m){
  const [plan,withTask]=m.review.plans;
  if(!plan)return;
  const left=m.review.items.filter(i=>!plan.changes.some(c=>c.field===i.change.field)).map(i=>labels[i.change.field]);
  const retry=m.review.operations.find(o=>o.status==="retryable"&&m.review.plans.some(p=>p.id===o.plan.id));
  const details=plan.changes.map(c=>`<div class="review-changes"><b>${labels[c.field]}</b>${pair(m,c.field,c.original,c.proposed)}</div>`).join("");
  showDialog("Review Salesforce update",`<p class="caption">${esc(m.account)} · ${esc(m.review.deal.name)} (${esc(plan.opportunity_id)})</p>
    ${details}${left.length?`<p class="note">Excluded · ${esc(left.join(", "))}</p>`:""}
    ${withTask?`<label class="check"><input name="task" type="checkbox" ${retry?.plan.task?"checked":""}><span>Also create a Salesforce task<small>${esc(withTask.task.subject)} · Due ${date(withTask.task.due_date,true)}</small></span></label>`:""}
    <p class="notice">Local Salesforce simulation. Only the changes above will be saved. No email will be sent.</p>`,
    retry?"Retry update":"Apply to Salesforce",form=>{
      const selected=form.has("task")?withTask:plan;
      const payload={id:selected.id};
      if(retry?.plan.id===selected.id)payload.retry_attempt=retry.attempt;
      request(m.id,"apply",payload);
    });
}
const draftEdits=new Map();
const openQuestions=m=>(m.review?.items||[]).filter(i=>i.state==="question"&&!i.stale).map(i=>i.history.at(-1).note);
function draft(m){
  // A customer's request is not a promise made by the seller.
  const promises=m.followups.filter(t=>!t.completed&&t.kind==="commitment").map(t=>t.text);
  const base=[
    `Hi ${m.contact.split(" ")[0]},`,
    `Thanks for meeting with me about the ${m.title.toLowerCase()}.`,
    ...promises,
    ...openQuestions(m),
    `Best,\n${seller}`
  ].join("\n\n");
  const previous=draftEdits.get(m.id);
  const text=previous?.base===base?previous.text:base;
  showDialog("Follow-up draft",`<label>Message for ${esc(m.contact)}<textarea name="draft" maxlength="4000" rows="10">${esc(text)}</textarea></label>
    <p class="note">Unsent. Edits stay in this tab until reload or a change to the source draft.</p>`,icon("copy",15)+" Copy draft",async form=>{
      try{
        await navigator.clipboard.writeText(form.get("draft"));
        modal.close();notify("Draft copied. Nothing was sent.");
      }catch{
        modal.querySelector("textarea").select();
        modal.querySelector("[role=alert]").textContent="Copy the selected text with your keyboard.";
      }
    });
  const area=modal.querySelector("textarea");
  area.oninput=()=>draftEdits.set(m.id,{base,text:area.value});
  area.focus();
}

function decide(item,action,extra={}){
  return request(current.id,"decide",{field:item.change.field,token:item.token,action,...extra});
}
function jump(){
  if(modal.open)modal.close();
  notify("");
  if(!initialized)return;
  render();
  window.scrollTo(0,0);
  $("main").focus({preventScroll:true});
}
async function request(key,action,payload){
  if(busy)return;
  const previous=location.hash;
  busy=true;
  page.inert=modal.inert=$("refresh").disabled=true;
  $("main").setAttribute("aria-busy","true");
  $("alert").hidden=true;
  notify(action==="apply"?"Saving approved changes…":"");
  try{
    const response=await fetch("/api/workday"+(action?"/"+encodeURIComponent(key)+"/"+action:""),
      action?{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(payload)}:{});
    const data=await response.json();
    if(!response.ok){
      if(response.status===422&&modal.open){modal.querySelector("[role=alert]").textContent=data.detail;return}
      throw new Error(data.detail);
    }
    if(modal.open)modal.close();
    meetings=data.meetings;
    seller=data.seller;
    today=meetings[0].date;
    initialized=true;
    render();
    if(previous!==location.hash)return;
    if(action==="decide"){
      const f=payload.field;
      const item=page.querySelector(`[data-field="${f}"]`);
      item?.scrollIntoView({block:"nearest"});
      notify({approve:labels[f]+" approved. Review before applying.",edit:"Edit saved. Check the evidence before approving.",clarify:"Question saved in your unsent draft.",reject:"Field excluded from this update.",reopen:"Field reopened for review."}[payload.action]);
    }else if(action==="followup"){
      notify(payload.completed?"Action item completed":"Action item reopened");
    }else if(action){
      window.scrollTo(0,0);
      if(action==="apply"||action==="check")notify("");
    }
  }catch(e){
    if(modal.open)modal.close();
    notify("");
    const message=e instanceof TypeError||e instanceof SyntaxError?
      "Connection interrupted. Refresh to check what was saved before continuing.":e.message;
    page.innerHTML="";
    $("alert").innerHTML=esc(message)+' <button type="button">Refresh workspace</button>';
    $("alert").hidden=false;
    $("alert").querySelector("button").onclick=()=>request();
    initialized=false;
    window.scrollTo(0,0);
  }finally{
    busy=false;
    $("main").removeAttribute("aria-busy");
    page.inert=modal.inert=$("refresh").disabled=false;
    if(action&&!modal.open&&previous===location.hash){
      const focus=action==="decide"?page.querySelector(`[data-field="${payload.field}"] .btn`):
        action==="followup"?page.querySelector(`[data-key="${key}"][data-line="${payload.line}"]`):null;
      (focus||$("main")).focus({preventScroll:true});
    }
  }
}
page.addEventListener("change",e=>{
  const input=e.target;
  if(input.matches("input[data-key]"))request(input.dataset.key,"followup",{line:Number(input.dataset.line),completed:input.checked});
});
page.addEventListener("click",e=>{
  const b=e.target.closest("[data-do]");
  if(!b||busy)return;
  const cmd=b.dataset.do;
  if(cmd==="open"||cmd==="completed"){taskFilter=cmd;page.innerHTML=actions();page.querySelector("[aria-pressed=true]").focus();return}
  if(cmd==="source"){
    $("transcript").open=true;
    page.querySelectorAll(".speech").forEach(l=>l.classList.remove("active"));
    const line=$("line-"+b.dataset.line);
    line.classList.add("active");
    line.focus({preventScroll:true});line.scrollIntoView({block:"center"});return;
  }
  if(cmd==="match"){request(current.id,"confirm",{opportunity_id:b.dataset.target,revision:current.match.revision});return}
  if(cmd==="draft"){draft(current);return}
  if(cmd==="preview"){preview(current);return}
  if(cmd==="check"){request(current.id,"check",current.pending_operation);return}
  const f=b.closest("[data-field]").dataset.field;
  const item=current.review.items.find(i=>i.change.field===f);
  if(cmd==="approve"||cmd==="reopen")decide(item,cmd);
  else fieldDialog(item,cmd);
});
modal.addEventListener("cancel",e=>{if(busy)e.preventDefault()});
window.addEventListener("hashchange",jump);
$("refresh").onclick=()=>request();
window.addEventListener("pageshow",e=>{if(e.persisted)request()});
request();
