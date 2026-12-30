"use strict";

// Hand-written study materials. Only fixed strings and internal choices enter the page.
const channels = [
  {name:"MeetingOS", css:"mos", path:"M3 10v5m5-10v15m5-18v20m5-16v12m4-8v4",
    place:"Meeting inbox", entry:"A review in the post-call queue", section:"Recent calls",
    before:"Pricing discussion", after:"Onboarding call", location:"Latest meeting"},
  {name:"Salesforce", css:"sf", path:"M3 20h18M5 16v-4h3v4m3 0V8h3v8m3 0V4h3v12",
    place:"Opportunity", entry:"A suggestion on the deal record", section:"Opportunity",
    before:"Details", after:"Related records", location:"Forecast review"},
  {name:"Teams", css:"teams", path:"M3 4h18v13H9l-6 4V4ZM7 9h10M7 13h6",
    place:"Private chat", entry:"A private card after the call", section:"Recent chats",
    before:"Account team", after:"Pipeline planning", location:"Meeting assistant · Only you"},
  {name:"Outlook", css:"mail", path:"M2 5h20v14H2zM2 5l10 8L22 5",
    place:"Inbox", entry:"A review beside a follow-up email", section:"Today",
    before:"Sales update", after:"Forecast meeting", location:"Meeting recap · To you"}
];
// Assume verified targets. The artificial purchase order rule is specific to this study.
const calls = [
  {company:"Northbank Foods", deal:"Retail Portal Rollout", id:"O06", old:"Sep 15", proposed:"Oct 22",
    quote:"Legal confirmed October 22, 2027 for signing the rollout contract.", who:"Theo Okafor",
    policy:"The purchase order sets Close Date. Its issue date is still unknown.",
    answer:"Hold", reason:"Avery should check the PO date with procurement by the next business day."},
  {company:"Acme Corporation", deal:"Service Desk Renewal", id:"O02", old:"Oct 15", proposed:"Nov 5",
    quote:"Legal confirmed November 5, 2027 for signing the renewal contract.", who:"Mateo Ross",
    policy:"Final signature sets Close Date. The renewal has no other conditions.",
    answer:"Use date", reason:"The buyer confirmed the final signature date and no other condition remains."},
  {company:"Acme Logistics Canada", deal:"Toronto Dispatch Pilot", id:"O03", old:"Aug 20", proposed:"Sep 9",
    quote:"Purchasing confirmed the order will be issued on September 9, 2027.", who:"Sofia Chen",
    policy:"The purchase order sets Close Date. There are no other conditions.",
    answer:"Use date", reason:"The buyer confirmed the expected PO issue date."},
  {company:"Acme Corporation", deal:"Enterprise Platform Expansion", id:"O01", old:"Jul 31", proposed:"Aug 18",
    quote:"August 18, 2027 is when legal will review the draft. We have no signing date yet.", who:"Sarah Johnson",
    policy:"Final signature sets Close Date. A legal review is required first.",
    answer:"Hold", reason:"Avery should ask legal for a signing date by the next business day."},
  {company:"Northbank Foods", deal:"Distribution Center Rollout", id:"O05", old:"Sep 15", proposed:"Sep 29",
    quote:"Our purchasing team confirmed September 29, 2027 as the date they will issue the purchase order.", who:"Theo Okafor",
    policy:"The purchase order sets Close Date. No additional sign-off is needed.",
    answer:"Use date", reason:"The buyer supplied the PO date for the distribution center deal."}
];
const root=document.getElementById("study");
const icon=c=>`<span class="chip ${c.css}"><svg aria-hidden="true" width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round"><path d="${c.path}"/></svg></span>`;
const button=(key,caption,style="btn")=>`<button type="button" class="${style}" data-key="${key}">${caption}</button>`;
const alternatives=()=>button("Manual","Use my usual process")+button("Later","Leave for later");
let sequence=0, log=[], route=null, opened=false, inspected=false;

function show(body){
  root.innerHTML=body;
  root.focus({preventScroll:true});
  window.scrollTo(0,0);
}
function start(){
  log=[];route=null;opened=false;inspected=false;
  show(`<div class="intro">
    <div><span class="eyebrow">Seller adoption study</span>
      <h1>Where should a deal review happen?</h1>
      <p class="lead">Play Avery, a seller leaving a customer call. Try four ways to review a Close Date. On the fifth call, choose your own approach.</p>
      <div class="launch">
        ${button("start","Start exercise →","btn primary")}
        <label>Sequence <select id="sequence">${Array.from({length:8},(_,i)=>`<option value="${i}" ${i===sequence?"selected":""}>${i+1}</option>`).join("")}</select></label>
      </div>
      <p class="dim">Use a different sequence for each session. You can skip a suggestion or handle it yourself.</p>
    </div>
    <div class="panel">${order().map(i=>channels[i]).map(c=>`<div class="identity">${icon(c)}<div><b>${c.name}</b><small>${c.entry}</small></div></div>`).join("")}</div></div>`);
}
// Each block of four puts every channel in every slot and balances preceding channels.
function order(){
  return [0,1,3,2].map(i=>(i+sequence)%4);
}
function next(){
  opened=false;inspected=false;
  if(log.length===5){preferences();return}
  route=order()[log.length]??null;
  trial();
}
function current(){
  return calls[log.length===4?4:(log.length+(sequence>=4?2:0))%4];
}
function trial(){
  const x=current(), n=log.length+1;
  const intro=`<div class="step"><span class="eyebrow">Call ${n} of 5 · July 2027</span><progress aria-label="Call number" value="${n}" max="5"></progress></div>`;
  if(route===null){
    // Move manual and defer choices, too. The first option must not always be the first trial.
    const options=[...channels.map((c,i)=>button("route"+i,icon(c)+c.name)),
      button("Manual","Use my usual process"),button("Later","Leave for later")];
    const offset=[2,4,1,5,3,0,5,4][sequence];
    show(intro+`<h1>One more call. Where would you start?</h1>
      <p class="lead">Northbank’s distribution center meeting just ended. Handle its forecast as you normally would. All four options have the same information.</p>
      <div class="choices panel">${[...options.slice(offset),...options.slice(0,offset)].join("")}</div>`);
    return;
  }
  const c=channels[route];
  const label=[x.deal,"Forecast review","Meeting assistant",x.company+" recap"][route];
  const content=opened?`
    <div class="value-pair"><span>${x.old}, 2027</span> → <strong>${x.proposed}, 2027</strong></div>
    <p class="rule"><b>Deal terms</b> · ${x.policy}</p>
    <details id="quote"><summary>Customer quote · ${x.who}</summary><blockquote>“${x.quote}”</blockquote></details>
    <div class="actions">${button("Use date","Use suggested date")}${button("Hold","Hold and verify")}</div>
    <div class="actions">${alternatives()}</div>`:`
    <p class="rule">One Close Date suggestion is ready for review.</p>
    <div class="actions">${button("review","Review suggestion")}${alternatives()}</div>`;
  show(intro+`<h1>${x.company}</h1><p class="lead">Your next meeting starts in five minutes. What would you do about this deal’s Close Date?</p>
    <section class="panel concept ${c.css}" aria-label="${c.name} concept">
      <div class="shellbar">${icon(c)}<b>${c.name}</b><span class="dim">${c.place} · Concept</span></div>
      <div class="mock"><aside aria-hidden="true"><small class="section-label">${c.section}</small><div>${c.before}</div><div class="picked">${label}</div><div>${c.after}</div></aside>
        <div class="focus"><span class="context">${c.location}</span><h2>${x.deal}</h2>
          <p class="dim">${x.company} · Verified opportunity ${x.id}</p>${content}</div>
      </div></section><p class="dim notes">Say what you would do next and why. Choosing an action moves to the next step. Nothing will be saved to Salesforce.</p>`);
  const quote=document.getElementById("quote");
  if(quote)quote.ontoggle=()=>{if(quote.isConnected&&quote.open)inspected=true};
}
function preferences(){
  const field=(name,prompt,extra)=>`<label>${prompt}<select name="${name}" required>
    <option value="">Choose one</option>${[...order().map(i=>channels[i].name),extra,"No preference"].map(s=>`<option>${s}</option>`).join("")}</select></label>`;
  show(`<span class="eyebrow">After the calls</span><h1>What would fit your day?</h1>
    <p class="lead">Think about a busy afternoon. Choose independently for each part of the work.</p>
    <form class="choices panel">
      ${field("alert","Where would you want a reminder?","No reminder")}
      ${field("review","Where would you make the decision?","My usual process")}
      <button class="btn primary">See debrief →</button>
    </form>`);
}
function debrief(form){
  const chosen=log[4].channel||(log[4].choice==="Manual"?"your usual process":"to leave it for later");
  show(`<span class="eyebrow">Debrief · Sequence ${sequence+1}</span><h1>What happened in this session?</h1>
    <p class="lead">Your first choice on call five was <b id="chosen"></b>. Your stated preferences were <b id="reminder"></b> for reminders and <b id="decision"></b> for review.</p>
    <section class="panel padded">${log.map(({x,channel,choice,opened,inspected},i)=>`<div class="line">
      <div><b>${i+1}. ${channel||"No surface"}</b> <small>${x.deal} · ${x.id}</small></div>
      <div><b>${choice}</b> <small>${inspected?"Quote expanded":opened?"Quote not expanded":"Suggestion not opened"}${i===4?" · Free choice":""}</small></div>
      <div><b>Expected · ${x.answer}</b> <small>${x.reason}</small></div>
      </div>`).join("")}</section>
    <div class="takeaway"><b>Ask about the fifth call.</b> What made you start there? What would you still need to look up or type? Where would you go if the deal were wrong?</div>
    <p>These were prompted concepts. Opening a quote cannot prove it was read. Manual and deferred outcomes are unknown. To test adoption, observe unprompted use on later eligible calls and independently check the final decisions.</p>
    <div class="toolbar">${button("again","Next session","btn primary")}${button("print","Print debrief")}</div>`);
  for(const [id,text] of [["chosen",chosen],["reminder",form.get("alert")],["decision",form.get("review")]]){
    document.getElementById(id).textContent=text;
  }
}
root.addEventListener("change",e=>{
  if(e.target.id==="sequence"){
    sequence=Number(e.target.value);
    start();
    document.getElementById("sequence").focus();
  }
});
root.addEventListener("submit",e=>{e.preventDefault();debrief(new FormData(e.target))});
root.addEventListener("click",e=>{
  const key=e.target.closest("button[data-key]")?.dataset.key;
  if(!key)return;
  if(key==="start"){sequence=Number(document.getElementById("sequence").value);next()}
  else if(key==="again"){sequence=(sequence+1)%8;start()}
  else if(key==="print")window.print();
  else if(key.startsWith("route")){route=Number(key.slice(-1));trial()}
  else if(key==="review"){opened=true;trial()}
  else {
    const checked=inspected||!!document.getElementById("quote")?.open;
    log.push({x:current(),channel:channels[route]?.name,choice:key,opened,inspected:checked});
    next();
  }
});
start();
