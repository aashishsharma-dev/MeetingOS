"use strict";
const $=id=>document.getElementById(id);
const stages=["Meetings in scope","Usable transcripts","Verified opportunities","Eligible for review","Reviewed by sellers","Usable without redo"];
const examples={baseline:[100,80,60,50,30,24,12,3,1],data:[100,40,30,25,15,12,12,3,1],
  adoption:[100,80,60,50,10,8,12,3,1],time:[100,80,60,50,30,24,12,9,1]};
const inputs=[];
stages.forEach((text,i)=>{
  const row=document.createElement("div"), label=document.createElement("label");
  const input=document.createElement("input"),bar=document.createElement("div");
  input.type="number";input.min=i?"0":"1";input.max="100000";input.step="1";
  input.id="step"+i;label.htmlFor=input.id;label.textContent=text;
  row.className="funnel-row";
  bar.append(document.createElement("span"));
  row.append(label,input,bar);
  $("funnel").append(row);
  inputs.push(input);
});
inputs.push($("manual"),$("assisted"),$("triage"));
const pct=(a,b)=>b?(a*100/b).toLocaleString("en-US",{maximumFractionDigits:1})+"%":"—";
const describe=[
  "Ask the meeting owner to audit missing transcripts, allowed access and late arrivals by meeting type.",
  "Inspect ambiguous contacts and deals with Sales Ops. Sample apparently successful matches for wrong-record errors.",
  "Check eligibility with the CRM admin. Separate missing field rights from legitimate cases with no change.",
  "Watch a seller's post-call routine. Measure tab switching, extra entry and whether the prompt arrives in time.",
  "Sample rejected, edited and approved fields with an independent reviewer. Find out why a review needs a full redo."
];
function update(){
  const nums=inputs.map(i=>i.valueAsNumber);
  const [total,available,matched,eligible,reviewed,useful,manual,assisted,triage]=nums;
  let error="";
  const drops=[];
  for(let i=0;i<inputs.length;i++){
    const bad=!Number.isFinite(nums[i])||!inputs[i].validity.valid;
    const larger=i>0&&i<6&&nums[i]>nums[i-1];
    inputs[i].setAttribute("aria-invalid",String(bad||larger));
    if(!error&&bad)error="Use whole meeting counts within range and nonnegative time in half-minute steps.";
    if(!error&&larger)error=stages[i]+" cannot exceed "+stages[i-1].toLowerCase()+".";
    if(i>0&&i<6)drops.push(nums[i-1]-nums[i]);
  }
  $("invalid").hidden=!error;$("invalid").textContent=error;
  $("results").hidden=!!error;
  document.querySelectorAll(".funnel-row span").forEach((s,i)=>{s.style.width=(error?0:100*nums[i]/total)+"%";});
  if(error)return;
  const reclaimed=manual*useful-reviewed*assisted-(total-eligible)*triage;
  $("coverage").textContent=pct(useful,total);
  $("adoption").textContent=pct(reviewed,eligible);
  $("saved").textContent=Math.abs(reclaimed).toLocaleString("en-US");
  $("sign").textContent=reclaimed>=0?"Minutes saved":"Minutes added";
  $("saved").dataset.loss=String(reclaimed<0);
  $("math").textContent=useful+" usable × "+manual+" min of manual work − "+reviewed+" reviews × "+assisted+" min assisted − "+(total-eligible)+" early exceptions × "+triage+" min of triage = "+reclaimed+" minutes.";
  const index=drops.indexOf(Math.max(...drops));
  $("lesson").textContent=reviewed+" of "+eligible+" eligible meetings were reviewed. "+useful+" of "+total+" meetings avoided a manual redo. "+(reclaimed<=0?"This workflow recovers no net time.":"That is "+(reclaimed/total).toFixed(2)+" minutes saved per meeting in scope.");
  $("measure").textContent=reclaimed<=0&&reviewed&&assisted*reviewed>=(total-eligible)*triage?
    "Time the whole assisted process, including lookup, review, corrections and final entry. Find the step that consumes the most time.":
    drops[index] ? "Largest loss · "+drops[index]+" meetings between “"+stages[index]+"” and “"+stages[index+1]+"”. "+describe[index] :
    "Check whether the perfect coverage assumption holds for difficult accounts. Verify quality with independent reviewers.";
}
function apply(key){examples[key].forEach((v,i)=>{inputs[i].value=v;});update();}
inputs.forEach(el=>el.addEventListener("input",update));
document.querySelectorAll("[data-example]").forEach(el=>el.onclick=()=>apply(el.dataset.example));
$("reset").onclick=()=>apply("baseline");
apply("baseline");
