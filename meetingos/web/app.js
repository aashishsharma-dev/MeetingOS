"use strict";

const byId = id => document.getElementById(id);
const put = (id, text) => { byId(id).textContent = text; };
const statuses = {
  pending: "Awaiting review",
  approved: "Approved",
  executed: "Applied to mock CRM",
  rejected: "Rejected"
};
const calendar = new Intl.DateTimeFormat("en-US", { dateStyle: "medium", timeZone: "UTC" });
const clock = new Intl.DateTimeFormat("en-US", { dateStyle: "medium", timeStyle: "medium" });
let review;
let activeField;
let busy = false;

function display(field, value) {
  if (field === "Amount") {
    return new Intl.NumberFormat("en-US", {
      style: "currency", currency: review.opportunity.currency, maximumFractionDigits: 0
    }).format(value);
  }
  if (field === "CloseDate") return calendar.format(new Date(value));
  if (typeof value === "boolean") return value ? "Yes" : "No";
  return String(value);
}

function showEvidence(change) {
  activeField = change.field;
  for (const row of byId("changes").children) {
    const active = row.dataset.field === activeField;
    row.classList.toggle("active", active);
    row.querySelector("button").setAttribute("aria-pressed", String(active));
  }
  for (const [index, line] of [...byId("lines").children].entries()) {
    line.classList.toggle("active", index + 1 === change.line);
  }
  put("citation", change.label + " · " + change.speaker + " · Line " + change.line);
  put("excerpt", change.excerpt);
  put("explanation", change.explanation);
  put("uncertainty", "Uncertainty — " + change.uncertainty);
}

function changeRow(change) {
  const row = byId("change-template").content.firstElementChild.cloneNode(true);
  const check = row.querySelector("input");
  const inspect = row.querySelector(".inspect");
  const risk = row.querySelector(".risk");
  row.dataset.field = check.value = change.field;
  check.checked = review.status === "pending" || review.selected.includes(change.field);
  check.disabled = review.status !== "pending";
  check.setAttribute("aria-label", "Select " + change.label);
  check.onchange = updateActions;
  check.onfocus = check.onclick = inspect.onfocus = inspect.onclick = () => showEvidence(change);
  row.querySelector(".field strong").textContent = change.label;
  row.querySelector(".before").textContent = display(change.field, change.original);
  row.querySelector(".after").textContent = display(change.field, change.proposed);
  risk.dataset.risk = change.risk;
  risk.textContent = change.risk[0].toUpperCase() + change.risk.slice(1) + " risk";
  if (check.disabled) {
    const outcome = review.status === "executed" ? "Applied" : "Approved";
    risk.textContent += " · " + (check.checked ? outcome : "Declined");
  }
  row.querySelector(".ref").textContent = "L" + change.line;
  inspect.title = "Inspect evidence on line " + change.line;
  return row;
}

function selectedFields() {
  return [...byId("changes").querySelectorAll("input:checked")].map(input => input.value);
}

function updateActions() {
  const count = selectedFields().length;
  const fields = count + (count === 1 ? " change" : " changes");
  byId("reject").hidden = review.status !== "pending";
  byId("proceed").parentElement.hidden = review.status === "rejected";
  byId("proceed").disabled = review.status === "pending" && !count;
  switch (review.status) {
    case "pending":
      put("hint", "Unchecked fields will be declined. Approval saves your selection for the next step.");
      put("proceed", "Approve " + fields);
      break;
    case "approved":
      put("hint", fields + " approved. Apply to update only the selected fields on this mock opportunity.");
      put("proceed", "Apply to mock CRM");
      break;
    case "executed":
      put("hint", fields + " applied. Replay to verify that the same receipt is returned.");
      put("proceed", "Replay meeting");
      break;
    case "rejected":
      put("hint", "Review closed. No fields were updated.");
  }
}

function render() {
  const { account, status, meeting, opportunity, changes, receipt, events } = review;
  put("account", account);
  put("status", statuses[status]);
  byId("status").dataset.status = status;
  put("title", meeting.title);
  put("date", calendar.format(new Date(meeting.date)));
  put("line-count", meeting.lines.length + " lines");
  const speaker = meeting.lines[0].speaker;
  put("speaker", speaker);
  put("email", meeting.contact_email);
  put("initials", speaker.split(" ").map(part => part[0]).join(""));
  byId("lines").replaceChildren(...meeting.lines.map((line, index) => {
    const item = document.createElement("li");
    const marker = document.createElement("span");
    marker.textContent = "L" + (index + 1);
    marker.className = "number";
    item.append(marker, line.text);
    return item;
  }));
  put("opportunity", opportunity.name);
  put("stage", opportunity.id + " · " + opportunity.stage + " · " + opportunity.currency);
  put("validation", changes.filter(change => change.validation === "passed").length + " validated");
  byId("changes").replaceChildren(...changes.map(changeRow));
  showEvidence(changes.find(change => change.field === activeField) || changes[0]);
  byId("receipt").hidden = !receipt;
  if (receipt) {
    put("version", "Mock update · Version " + receipt.version_before + " → " + receipt.version_after
      + " · " + clock.format(new Date(receipt.applied_at)));
    put("receipt-id", "Receipt " + receipt.id);
  }
  byId("events").replaceChildren(...events.map(event => {
    const item = document.createElement("li");
    const title = document.createElement("div");
    const actor = document.createElement("small");
    actor.textContent = event.actor;
    title.append(event.kind[0].toUpperCase() + event.kind.slice(1).replace(/[_.]/g, " "), actor);
    const time = document.createElement("time");
    time.dateTime = event.at;
    time.textContent = clock.format(new Date(event.at));
    item.append(title, time);
    return item;
  }));
  updateActions();
  byId("workspace").hidden = false;
}

async function request(action = "analyze", body = {}) {
  if (busy) return;
  busy = true;
  byId("workspace").inert = true;
  byId("problem").hidden = true;
  const previous = review?.receipt?.id;
  const analyze = action === "analyze";
  const path = analyze ? "/api/demo/analyze" : "/api/reviews/" + encodeURIComponent(review.id) + "/" + action;
  if (review) put("hint", analyze ? "Checking the receipt…" : "Processing…");
  try {
    const response = await fetch(path, {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body)
    });
    const data = await response.json();
    if (!response.ok) {
      throw new Error(typeof data.detail === "string" ? data.detail : "The request was declined. Check the review.");
    }
    review = data;
    put("message", "");
    render();
    if (analyze && previous) {
      put("hint", data.replayed && data.receipt?.id === previous
        ? "Replay verified. Same receipt, no duplicate update."
        : "The receipt could not be verified. Check the activity log.");
    }
  } catch (error) {
    put("message", "");
    put("error", error instanceof TypeError || error instanceof SyntaxError
      ? "Cannot load the review. Check that the local server is running." : error.message);
    byId("problem").hidden = false;
    if (review) updateActions();
    byId("retry").focus();
  } finally {
    byId("workspace").inert = false;
    busy = false;
    if (byId("problem").hidden && (!analyze || previous)) byId("hint").focus();
  }
}

byId("proceed").onclick = () => {
  if (review.status === "pending") request("approve", { fields: selectedFields() });
  else if (review.status === "approved") request("execute");
  else if (review.status === "executed") request();
};
byId("history").onclick = () => byId("log").showModal();
byId("retry").onclick = () => request();
byId("reject").onclick = () => byId("decline").showModal();
byId("cancel").onclick = () => byId("decline").close();
byId("reason").oninput = event => event.target.setCustomValidity("");
byId("rejection").onsubmit = event => {
  event.preventDefault();
  const reason = byId("reason").value.trim();
  if (!reason) {
    byId("reason").setCustomValidity("Enter a reason for declining.");
    byId("reason").reportValidity();
    return;
  }
  byId("decline").close();
  request("reject", { reason });
};
request();
