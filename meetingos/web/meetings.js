"use strict";
const $=id=>document.getElementById(id);
function node(tag,text){
  const element=document.createElement(tag);
  if(text!=null)element.textContent=text;
  return element;
}
const form=$("intake");
const samples={
  toronto:{
    title:"Toronto dispatch pilot",contact_email:"sofia.chen@acmelogistics.example",date:"2027-07-16",timezone:"America/Toronto",
    text:"Sofia Chen: Legal confirmed November 12, 2027 for signing the pilot contract.\nSofia Chen: Finance approved the contract value of CAD 74,000.\nSofia Chen: Finance approved the budget."
  },
  northbank:{
    title:"Northbank rollout",contact_email:"theo.okafor@northbankfoods.example",date:"2027-07-21",timezone:"America/Chicago",
    text:"Theo Okafor: Legal confirmed October 22, 2027 for signing the rollout contract.\nTheo Okafor: Finance approved the contract value of USD 149,000."
  }
};
const when=d=>new Date(d).toLocaleDateString("en-US",{dateStyle:"medium",timeZone:"UTC"});
const savedURL=id=>"/meetings?meeting="+encodeURIComponent(id);
const reviewURL=id=>"/seller?meeting="+encodeURIComponent(id);
const api="/api/meetings";
let working=false;
function count(){
  $("count").textContent=form.elements.text.value.length.toLocaleString("en-US")+" / 2,400 characters";
}
function fill(sample){
  form.reset();
  for(const [key,value] of Object.entries(sample))form.elements[key].value=value;
  $("problem").hidden=true;
  count();
}
for(const [id,sample] of Object.entries(samples))$(id).onclick=()=>{fill(sample);form.elements.title.focus()};
$("clear").onclick=()=>{fill({timezone:"America/Chicago"});form.elements.title.focus()};
form.oninput=count;

async function request(url,body){
  const response=await fetch(url,body?{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)}:{});
  const data=await response.json();
  if(!response.ok)throw new Error(data.detail);
  return data;
}
async function run(action){
  if(working)return;
  working=true;
  document.querySelector(".workspace").inert=true;
  $("problem").hidden=true;
  try{await action()}
  catch(error){
    $("problem").textContent=error instanceof TypeError||error instanceof SyntaxError?
      "Connection interrupted. Reload saved meetings to check the result.":error.message;
    $("problem").hidden=false;
    $("problem").scrollIntoView({block:"nearest"});
  }finally{
    working=false;
    document.querySelector(".workspace").inert=false;
  }
}
async function directory(){
  const {contacts,meetings,unresolved}=await request(api);
  $("contacts").replaceChildren(...contacts.map(c=>new Option(c.name,c.email)));
  $("total").textContent=meetings.length;
  const list=$("history");
  list.replaceChildren();
  if(!meetings.length)list.append(node("p","Your meetings will appear here after you save a transcript. Reopen one to continue a review or check a receipt."));
  for(const m of meetings){
    const row=node("article"),link=node("a"),label=node("span");
    link.href=m.target?reviewURL(m.id):savedURL(m.id);
    label.append(node("strong",m.title),node("small",when(m.date)+" · "+(m.applied?"Receipt · "+m.target:m.target?"Review "+m.target:"View meeting")));
    link.append(label,node("span","→"));
    row.append(link);
    const pending=unresolved.find(o=>o.case_id===m.id);
    if(pending){
      const check=node("button","Check outcome");
      check.className="secondary";
      check.onclick=()=>run(async()=>{
        const op=await request("/api/seller/reconcile",pending);
        row.replaceChildren(link,node("p",op.receipt?"Saved once · "+op.receipt.receipt_id:op.history.at(-1).detail));
      });
      row.append(check);
    }
    list.append(row);
  }
}
function matching(){
  form.hidden=document.querySelector("aside").hidden=true;
  $("new").hidden=false;
}
function show(saved){
  if(saved.target){location.replace(reviewURL(saved.id));return;}
  const m=saved.match;
  window.history.replaceState(null,"",savedURL(saved.id));
  matching();
  $("match").hidden=false;
  $("headline").textContent=m.status==="blocked"?"Match unavailable":"Verify opportunity";
  $("subtitle").textContent="Saved locally · "+when(saved.date)+" · "+m.email;
  $("meeting-title").textContent=saved.title;
  $("customer").textContent=m.contact?m.contact+" · "+m.account:"Verify the participant email.";
  $("quotes").replaceChildren(...m.lines.map((line,i)=>node("p","L"+(i+1)+" · "+line.speaker+" · "+line.text)));
  const a=saved.analysis;
  const names=[...new Set(a.items.map(item=>({CloseDate:"Close date",DueDate:"Due date"}[item.field]||item.field)))];
  $("findings").textContent=[names.length?"Detected · "+names.join(" · "):a.summary,...a.warnings,...a.rejected.map(r=>r.reason)].join(" ");
  const needsRef=m.candidates.length>1||m.candidates.some(c=>c.order_ref);
  $("order-label").hidden=!needsRef;
  $("choice-label").textContent=m.status==="blocked"?"Review paused":"Confirm the opportunity";
  const practice=m.email===samples.northbank.contact_email&&m.lines.map(l=>l.speaker+": "+l.text).join("\n")===samples.northbank.text;
  $("guidance").textContent=m.status==="blocked"?m.explanation:
    needsRef?"Verify the order with the customer before choosing."+(practice?" For practice, try NB-1078 against both deals.":""):
    "Check the deal against your invitation. Confirming a match leaves CRM unchanged.";
  $("choices").replaceChildren(...m.candidates.map(deal=>{
    const row=node("article"),info=node("span"),button=node("button","Confirm "+deal.id);
    info.append(node("strong",deal.name),node("small",[deal.id,deal.order_ref,deal.stage,deal.currency+" "+deal.amount.toLocaleString("en-US")].filter(Boolean).join(" · ")));
    button.className="primary";
    button.onclick=()=>run(async()=>{
      const result=await request(api+"/"+saved.id+"/confirm",{
        revision:m.revision,opportunity_id:deal.id,order_ref:needsRef?$("order").value.trim()||null:null
      });
      location.replace(reviewURL(result.id));
    });
    row.append(info,button);
    return row;
  }));
  $("headline").focus();
}
form.onsubmit=event=>{
  event.preventDefault();
  run(async()=>{
    const saved=await request(api,Object.fromEntries(new FormData(form)));
    show(saved);
  });
};
const key=new URLSearchParams(location.search).get("meeting");
if(key)matching();
else fill(samples.toronto);
run(async()=>{
  if(key)show(await request(api+"/"+encodeURIComponent(key)));
  else await directory();
});
