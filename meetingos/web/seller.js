"use strict";
const $ = id=>document.getElementById(id);
const put=(id,text)=>{$(id).textContent=text;};
function node(name,text,cls){
  const el=document.createElement(name);
  if(text!=null)el.textContent=text;
  if(cls)el.className=cls;
  return el;
}
const date=v=>new Date(v).toLocaleDateString("en-US",{dateStyle:"medium",timeZone:"UTC"});
const statusNames={pending:"Pending",renew:"Renew approval",approved:"Approved",rejected:"Rejected",unsupported:"Needs evidence",unchanged:"No change",question:"Clarification"};
const events={approve:"Approved",edit:"Edited",reject:"Rejected",reopen:"Reopened",clarify:"Question saved"};
const badge=x=>x.renewal&&x.state==="pending"?"renew":x.state;
const meeting=new URLSearchParams(location.search).get("meeting");
if(meeting){
  document.querySelector('a[href="/meetings"]').textContent="Saved meetings";
  for(const href of ["/recommend","/resolve"])document.querySelector('a[href="'+href+'"]').hidden=true;
}
const query=meeting===null?"":"?meeting="+encodeURIComponent(meeting);
let data, selected="CloseDate", mode, useReply, busy=false;
const current=()=>data.items.find(x=>x.change.field===selected);
function format(field,value){
  if(field==="Amount") return data.deal.currency+" "+new Intl.NumberFormat('en-US').format(value);
  if(field==="CloseDate")return date(value);
  return value?"Yes":"No";
}
function citation(change,reply){
  const loc=reply?"Simulated correction · "+date(current().alternate_date):"Meeting · "+date(data.date);
  const line=node("small",loc+" · "+change.speaker+" · L"+change.line);
  const raw=change.excerpt;
  const span=selected==="CloseDate"?new Date(change.proposed).toLocaleDateString("en-US",{dateStyle:"long",timeZone:"UTC"}):selected==="Amount"?format(selected,change.proposed):"approved the budget";
  const pos=raw.indexOf(span);
  $("evidence").replaceChildren(line);
  if(pos>=0) $("evidence").append(raw.slice(0,pos),node("mark",span),raw.slice(pos+span.length));
  else $("evidence").append(raw);
}
function render(){
  const d=data.deal;
  put("opportunity",data.account+" · "+d.name);
  put("account",(meeting?data.title:"R01 · Synthetic follow-up")+" · "+date(data.date));
  $("source").hidden=!meeting;
  if(meeting){
    $("lines").replaceChildren(...data.lines.map((line,i)=>node("p","L"+(i+1)+" · "+line.speaker+" · "+line.text)));
    $("order").parentElement.firstElementChild.textContent=data.order_ref?"Order":"Currency";
  }
  put("record-id",d.id+" · v"+d.version);
  put("stage-name",d.stage);
  put("owner",d.owner);
  put("order",data.order_ref||d.currency);
  put("draft",data.draft);
  $("questions").hidden=!data.items.some(x=>x.state==="question"&&!x.stale);
  const finished=data.operations.filter(op=>op.status==="applied"||op.status==="unknown")
    .flatMap(op=>op.plan.changes.map(c=>c.field));
  const missing=data.withheld.filter(f=>!finished.includes(f));
  $("missing").hidden=!missing.length;
  put("missing","No eligible change for "+missing.join(", ")+". Check current values, evidence and access.");
  if(meeting){
    const reasons=Object.entries(data.reasons).map(([f,msg])=>({Budget_Confirmed__c:"Budget",CloseDate:"Close date"}[f]||f)+" · "+msg);
    if(!reasons.length&&!data.items.length&&!data.operations.length)reasons.unshift("No supported changes to approve. Check the transcript and verify the evidence manually.");
    $("missing").hidden=!reasons.length;
    put("missing",reasons.join("\n"));
    document.querySelector(".board").hidden=!data.items.length&&!data.operations.length;
  }
  if(!current())selected=data.items[0]?.change.field;
  const list=$("list");
  list.replaceChildren();
  put("count",data.items.length+" field"+(data.items.length===1?"":"s"));
  const count=s=>data.items.filter(x=>x.state===s).length;
  $("summary").hidden=!data.items.length;
  put("summary",count("approved")+" approved · "+count("rejected")+" rejected · "+count("question")+" open question"+(count("question")===1?"":"s"));
  for(const item of data.items){
    const c=item.change;
    const b=node("button"), row=node("span",null,"row");
    b.setAttribute("aria-pressed",String(selected===c.field));
    const pill=node("span",statusNames[badge(item)],"state");
    pill.dataset.state=badge(item);
    row.append(node("strong",c.label),pill);
    const delta=node("span",format(c.field,c.original)+"  →  ","delta");
    delta.append(node("strong",format(c.field,item.value)));
    b.append(row,delta);
    b.onclick=()=>{
      selected=c.field;
      $("history-block").open=false;
      put("message","");
      render();
      $("title").focus();
    };
    list.append(b);
  }
  const item=current();
  $("inspector").hidden=!item;
  endEdit();
  renderExecution();
  if(!item)return;
  const c=item.change, state=item.state, status=badge(item), last=item.history.at(-1);
  put("title",c.label);
  put("version","Revision "+item.revision);
  put("badge",statusNames[status]);$("badge").dataset.state=status;
  put("before",format(selected,c.original));
  put("value-label",state==="approved"?"Approved locally":item.value===c.proposed?"Proposed value":"Seller value");
  put("after",format(selected,item.value));
  citation(c,item.reply);
  put("reason",selected==="CloseDate"?"The demo policy uses final signature as expected close and assumes all other conditions are clear.":c.explanation);
  put("caution",c.uncertainty);
  const copy={
    pending:"Evidence checks passed. Review this field before approving.",
    renew:"Previous approval expired. Verify the current evidence and approve this revision separately.",
    approved:"Approved for this record and value only. Editing the field will cancel this approval.",
    unsupported:"Your edit differs from the evidence. Add a supported correction or request clarification before approving.",
    unchanged:"This matches the CRM. No update or approval is needed.",
    question:"Waiting for clarification. Your question is in the unsent draft.",
    rejected:"Excluded from approval. Reopen the field to reconsider."
  };
  let hint=copy[status];
  if(last?.note && !item.stale)hint+="\n"+last.note;
  if(item.stale)hint="The record, policy or evidence changed. Prior decisions are historical. "+
    (["rejected","question"].includes(state)?"Reopen this field to reassess it. Earlier questions are excluded from the draft.":hint);
  $("decision-state").dataset.state=status;
  put("decision-state",c.risk.toUpperCase()+" RISK · "+hint);
  const closed=["question","rejected"].includes(state);
  $("approve").hidden=state!=="pending";
  put("approve",item.renewal?"Renew approval":"Approve");
  for(const id of ["edit","reject","clarify"])$(id).hidden=closed;
  $("reopen").hidden=!closed;
  const timeline=$("timeline");
  timeline.replaceChildren();
  put("history-label","Field history · "+item.history.length+" decision"+(item.history.length===1?"":"s"));
  if(!item.history.length) timeline.append(node("li","No seller decisions yet."));
  for(const e of [...item.history].reverse()){
    const li=node("li");
    li.append(node("strong","Revision "+e.revision+" · "+events[e.action]+" · "+format(selected,e.value)),
      node("small",e.actor+" · "+new Date(e.at).toLocaleString()+" · CRM v"+e.record_version+" · "+e.policy_id),
      node("p",(e.reply?"Correction":"Meeting")+" · “"+e.excerpt+"”"));
    if(e.note)li.append(node("p",e.note));
    timeline.append(li);
  }
}
function endEdit(){
  mode=null;useReply=false;
  $("editor").hidden=true;$("controls").hidden=false;
  $("execution").inert=false;$("list").inert=false;$("refresh").disabled=false;
  put("form-error","");
}
function startEdit(action){
  mode=action;
  useReply=false;
  const item=current();
  $("controls").hidden=true;$("editor").hidden=false;
  $("execution").inert=true;$("list").inert=true;$("refresh").disabled=true;
  $("editing").hidden=action!=="edit";
  $("note").value="";
  put("message","");
  const strings={
    edit:["Edit "+item.change.label.toLowerCase(),"Reason for correction","Saving requires a fresh decision. A note alone cannot validate a different value.","Save edit"],
    reject:["Reject this recommendation","Reason for rejection","This private note stays in field history. No other field is affected.","Reject field"],
    clarify:["Ask for clarification","Question for the customer","This question will appear in a local draft. Nothing will be sent.","Save question"]
  }[action];
  ["form-heading","why","note-tip","save"].forEach((id,i)=>put(id,strings[i]));
  $("save").className=action==="reject"?"danger":"primary";
  $("entry").replaceChildren();
  if(action!=="edit"){$("note").focus();return;}
  const boolean=selected==="Budget_Confirmed__c";
  const input=node(boolean?"select":"input");
  input.id="new-value";input.required=true;
  if(boolean){input.add(new Option("Yes","true"));input.add(new Option("No","false"));}
  else if(selected==="CloseDate"){input.type="date";input.min=item.reply?item.alternate_date:data.date;}
  else {input.type="number";input.min="1";input.max="999999999";input.step="1";}
  input.value=String(item.value);
  $("entry").append(input);
  $("later").hidden=!item.alternate;
  put("reply-info",item.alternate?"Practice with a later confirmation from "+item.alternate.speaker+".":"");
  put("value-title",selected==="Amount"?"New amount ("+data.deal.currency+")":"New value");
  const tips=()=>{
    if(useReply&&String(item.alternate.proposed)!==input.value)useReply=false;
    const source=useReply?item.alternate:item.change;
    put("rule-hint",input.value===String(source.proposed)?"Supported by "+(useReply||item.reply?"the simulated correction.":"the meeting.") :
      input.value===String(source.original)?"This matches CRM. No change will be proposed.":"A custom value can be saved for clarification. Approval will be blocked.");
    if(!useReply && item.alternate)put("reply-info","Practice with a later confirmation from "+item.alternate.speaker+".");
  };
  $("reply").onclick=()=>{
    useReply=true;
    input.value=String(item.alternate.proposed);
    put("reply-info",date(item.alternate_date)+" · "+item.alternate.speaker+" · “"+item.alternate.excerpt+"”");
    tips();
    $("note").focus();
  };
  input.oninput=tips;
  tips();input.focus();
}
async function loadReview(payload,endpoint="decide"){
  if(busy)return;
  busy=true;
  $("work").inert=true;
  $("problem").hidden=true;
  put("message","");
  try{
    const operation=payload&&endpoint!=="decide";
    const path="/api/seller"+(payload?"/"+endpoint:"")+(operation?"":query);
    if(operation&&meeting)payload={...payload,case_id:meeting};
    const response=await fetch(path,payload?{
      method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(payload)
    }:{});
    const view=await response.json();
    if(!response.ok){
      if(mode&&response.status===422){put("form-error","Check the value and give a reason or question of at least four characters.");return;}
      throw new Error(view.detail);
    }
    const replay=endpoint==="execute"&&view.receipt&&data.operations.some(
      op=>op.plan.id===payload.id&&op.receipt?.receipt_id===view.receipt.receipt_id
    );
    if(operation){
      const refreshed=await fetch("/api/seller"+query);
      if(!refreshed.ok)throw new Error("Reload to check the operation before doing anything else.");
      data=await refreshed.json();
    } else data=view;
    render();
    $("work").hidden=false;
    if(replay)put("message","Replay returned the same receipt · "+view.receipt.receipt_id+". No second update.");
    if(payload&&endpoint==="decide")put("message",current().change.label+" · "+events[payload.action]+". "+
      (current().renewal?"The previous approval no longer applies. ":"")+"CRM is unchanged.");
  }catch(e){
    $("work").hidden=true;
    $("problem").hidden=false;
    put("error",(e instanceof TypeError||e instanceof SyntaxError)?"Connection interrupted. Reload to check what was saved.":e.message);
  }finally{
    busy=false;
    $("work").inert=false;
    if(payload && !$("work").hidden && !mode)$(endpoint==="decide"?"title":"operation-title").focus();
  }
}
function send(action,extra={}){
  return loadReview({field:selected,token:current().token,action,...extra});
}
for(const id of ["edit","reject","clarify"])$(id).onclick=()=>startEdit(id);
for(const id of ["approve","reopen"])$(id).onclick=()=>send(id);
for(const id of ["reload","refresh"])$(id).onclick=()=>loadReview();
$("cancel").onclick=()=>{const id=mode;endEdit();$(id).focus();};
$("editor").onsubmit=e=>{
  e.preventDefault();
  const payload={note:$("note").value.trim()};
  if(payload.note.length<4){put("form-error","Provide at least four characters.");return;}
  if(mode==="edit"){
    const raw=$("new-value").value;
    payload.value=selected==="Amount"?Number(raw):selected==="CloseDate"?raw:raw==="true";
    if(payload.value===current().value&&!useReply){put("form-error","Choose a different value or cancel to keep the current decision.");return;}
    payload.use_reply=useReply;
  }
  send(mode,payload);
};
loadReview();

function renderExecution(){
  const ops=data.operations;
  const unknown=ops.find(op=>op.status==="unknown");
  const latest=unknown || ops[0];
  const [base,withTask]=data.plans;
  const labels={CloseDate:"Close date",Amount:"Amount",Budget_Confirmed__c:"Budget"};
  const summary=c=>labels[c.field]+" · "+format(c.field,c.original)+" → "+format(c.field,c.proposed);
  $("execution").hidden=!base&&!latest;
  $("work").classList.toggle("complete",!!unknown||!current());
  $("pending").hidden=!base;
  $("recover").hidden=!unknown;
  $("log").hidden=$("result").hidden=!latest;
  $("replay").hidden=latest?.status!=="applied";
  const retry=ops.find(op=>op.status==="retryable"&&data.plans.some(p=>p.id===op.plan.id));
  put("operation-title",unknown?"Outcome unknown":base?"Apply approved changes":"Execution result");
  if(base){
    $("changes").replaceChildren(...base.changes.map(c=>node("li",summary(c))));
    $("task-label").hidden=!withTask;
    $("with-task").checked=!!(retry?.plan.task && withTask);
    if(withTask)put("task","Also approve one task · "+withTask.task.subject+" by "+date(withTask.task.due_date));
    const update=()=>{
      const usingTask=$("with-task").checked;
      const choice=usingTask?withTask:base;
      const repeat=ops.find(op=>op.status==="retryable"&&op.plan.id===choice.id);
      if(!usingTask&&$("scenario").value==="task_failure")$("scenario").value="normal";
      $("scenario").querySelector('[value="task_failure"]').disabled=!usingTask;
      put("apply",repeat?"Retry same operation":"Apply to mock CRM");
      $("apply").onclick=()=>loadReview({id:choice.id,mode:$("scenario").value,
        ...(repeat?{retry_attempt:repeat.attempt}:{})},"execute");
    };
    $("with-task").onchange=update;
    $("scenario").value="normal";
    update();
  }
  if(!latest)return;
  const p=latest.plan,r=latest.receipt;
  const result=$("result");
  result.dataset.status=latest.status;
  const info={
    applied:"Saved once · "+(r?.receipt_id||""),
    unknown:"Delivery is unconfirmed. Check for a receipt before retrying.",
    retryable:"No changes saved · Retry available if approvals still match.",
    blocked:"Stopped · Refresh and review the changed evidence."
  };
  result.replaceChildren(node("strong",info[latest.status]),
    node("p","Operation "+p.id.slice(0,10)+" · Attempt "+latest.attempt));
  const taskID=meeting?"Follow-up created":"Task "+r?.task_id;
  if(r)result.append(node("p",p.opportunity_id+" · v"+p.version+" → v"+r.after_version+
    (r.task_id?" · "+taskID:" · No task")), ...p.changes.map(c=>node("p",summary(c))));
  else if(unknown){
    result.append(...p.changes.map(c=>node("p",summary(c))));
    if(p.task)result.append(node("p","Task · "+p.task.subject+" by "+date(p.task.due_date)));
  }else result.append(node("p",latest.history.at(-1).detail));
  $("recover").onclick=()=>loadReview({id:p.id,attempt:latest.attempt},"reconcile");
  $("replay").onclick=()=>loadReview({id:p.id},"execute");
  $("records").replaceChildren(...ops.map(op=>{
    const row=node("article");
    row.append(node("strong",op.plan.id.slice(0,10)+" · "+op.status+" · "+op.plan.opportunity_id),
      ...op.plan.changes.map(c=>node("p",summary(c)+" · revision "+c.revision)));
    if(op.plan.task)row.append(node("p",op.plan.task.subject+" · "+date(op.plan.task.due_date)));
    for(const event of op.history)row.append(node("p",new Date(event.at).toLocaleTimeString()+
      " · Attempt "+event.attempt+" · "+event.detail));
    if(op.receipt)row.append(node("p",op.receipt.receipt_id+" · "+new Date(op.receipt.at).toLocaleString()+
      (op.receipt.task_id?" · "+op.receipt.task_id:"")));
    return row;
  }));
}
