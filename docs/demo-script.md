# MeetingOS in three minutes

This is the Week 8 practice exercise. For the seller experience, use the [Week 9 walkthrough](week-9.md).

**Audience** · A sales operations leader and a Salesforce architect. Show one business decision, one blocked selection and one recovered update. Meridian Systems and its customer Northbank Foods are fictional.

**Before the clock** · From the project folder run `make setup-demo` once on a new machine, then `make showcase`. Open [the rehearsal workspace](http://127.0.0.1:8024/meetings). Run `make evaluate-workflow` in a second terminal and leave the last few lines in view. Keep the [workflow diagram](diagrams/workflow.png) ready for questions.

### 0:00–0:25 · Give the seller a problem

Choose **Northbank rollout**, point out the two lines and click **Save & find opportunity**.

> “A customer has confirmed a contract date and an amount. The seller needs to keep the forecast accurate, but Northbank has two open deals. Updating the wrong one can produce two bad forecasts. This is a local simulation with synthetic data.”

### 0:25–1:00 · Make the wrong choice first

Enter `NB-1078` in **Verified order number**. Choose **Confirm O05**. Pause on the error. Then choose **Confirm O06**.

> “The email gets us to the right customer. It still leaves two candidates. The order number points to Retail Portal Rollout. The first choice failed on the server. I’m simulating separate order confirmation here. In a company I’d want the approved order source, its revision and the seller’s record access.”

### 1:00–1:40 · Explain the judgment

Point to **Close date**, September 15 → October 22, 2027, the line from Theo and the Qualification stage. Choose **Approve** for the date alone. Leave Amount pending and the optional task unchecked. Show v1.

> “Legal confirmed a signing date. This demo assumes the final signature is the forecast milestone and other conditions are clear. Qualification is a reason to check with the owner. If a purchase order were still required, I’d request clarification. Approval covers only this date, deal and version. An edit requires renewed approval.”

### 1:40–2:25 · Lose the response

Select **Timeout after save** and **Apply to mock CRM**. Pause on **Outcome unknown**. Click **Check outcome**. Read the receipt and click **Replay same request**. Show the receipt again, O06 at v2, Amount still USD 126,000 and no task.

> “A timeout tells us what the caller heard. The receiver may already have committed the update. MeetingOS looks up the original operation. Replaying it returns the same proof. A real integration needs a destination that can identify and reconcile that operation, including any downstream effects.”

### 2:25–3:00 · Show the miss and make a recommendation

Switch to the evaluation output. Point to W18 and the summary.

> “We matched 19 of 20 scripted synthetic outcomes. All 14 cases that should leave CRM alone did so. We missed one of six intended updates because the policy couldn’t link ‘approved it’ to a contract total. I’d invest next in unseen examples and a read-only trial measuring correct completion time, data coverage and repeat use. Live writes need separate evidence and approval.”

**Reset** · Control-C in the rehearsal terminal, then `make showcase` again. An identical upload in the same session intentionally returns its existing case. If delivery is uncertain, use **Check outcome** before showing a replay. A terminal-only fallback is `make match-demo` followed by `make execute-demo`. Those are separate simulated drills.

**Earlier Acme exercise** · [Open M01](http://127.0.0.1:8024/acme) in a fresh rehearsal. Inspect the evidence, deselect Budget confirmed, approve the other two changes, apply and replay. This exercise uses fixed candidates and an independent review. `make demo` runs its CLI equivalent.
