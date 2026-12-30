# MeetingOS

**Which deal should change after a customer call, and how can the seller prove it changed only once?**

[Try the browser demo](https://aashishsharma-dev.github.io/MeetingOS/) · [Read the product case study](https://aashishbuilds.com/projects/meetingos/) · [Download v1.0.0 and the walkthrough](https://github.com/aashishsharma-dev/MeetingOS/releases/tag/v1.0.0)

MeetingOS is a working Python prototype for post-call Salesforce review. It connects transcript evidence to a specific opportunity, lets a seller review each field independently and records a receipt for the approved change. All companies and meetings are fictional. No real Salesforce org, email, meeting provider or paid model is connected.

![Avery’s inbox with the Northbank review and outstanding action items](docs/seller-inbox.png)

## Try a decision in two minutes

Northbank has two open deals. Finance approved a new contract value of $149,000. Legal confirmed October 22 for signing. The current forecast says September 15.

1. Match the invitation order **NB-1078** to **O06**, Retail Portal Rollout. The same buyer is on the other deal.
2. In the browser exercise, this order also requires a purchase order. Its date is missing. Ask for clarification, leave the forecast alone and approve **Amount**.
3. Review the single change. Until Apply, the manager still sees $126,000.
4. Simulate a lost response. Check the outcome and replay the request. Compare the receipt and record version.

The [static demo](docs/index.html) illustrates this decision in a browser tab. It has a fixed scenario and resets on reload. The local app below implements matching, editable decisions, policy checks, durable saves and recovery. Its default forecast rule uses signature, so the seller must raise any additional condition. The guided demo supplies the purchase order condition explicitly.

## Run the local app

Tested with Python 3.14 on macOS. Install Git, Python 3, venv support and Make. Setup downloads the pinned Python packages. The demo requires no model, keys or database server.

```sh
git clone https://github.com/aashishsharma-dev/MeetingOS.git
cd MeetingOS
make setup-demo
make showcase
```

Open [the temporary inbox](http://127.0.0.1:8024/) and follow the [seller walkthrough](docs/week-9.md). Five synthetic meetings are ready. Stop with Control-C and restart to reset. For a persistent workspace, use `make run` and open [port 8023](http://127.0.0.1:8023/). The seller inbox and [practice tools](http://127.0.0.1:8023/learn) use separate local SQLite databases.

**Keep the API on loopback.** A fixed local reviewer stands in for authentication. Use only fictional inputs. Other local programs can access the API. Review the [security boundaries](docs/security.md) before adapting any code.

## Where the controls live

| Decision | Implementation | What to try |
| --- | --- | --- |
| What did the buyer actually say? | [Transcript extraction](meetingos/extraction/) | Compare a conditional budget with an approved contract value. |
| Which deal does it belong to? | [Matching](meetingos/matching.py) | Follow the [ambiguous order](docs/week-3.md) and see why the contact alone is insufficient. |
| Which field is supported? | [Recommendation rules](meetingos/recommendations.py) | Switch the [forecast policy](docs/week-4.md) while keeping the transcript fixed. |
| What has the seller authorized? | [Seller decisions](meetingos/seller.py) | [Edit a value](docs/week-5.md) and check when approval has to be renewed. |
| Did the save happen? | [Execution and reconciliation](meetingos/execution.py) | [Lose the response](docs/week-6.md), verify the receipt and replay the same operation. |

[Architecture](docs/architecture.md) · [Data model](docs/data-model.md) · [API](docs/api-reference.md) · [Salesforce integration design](docs/salesforce-integration.md) · [Company pilot plan](docs/company-pilot.md)

## Reproduce the results

```sh
make setup
make test
make score
make evaluate-workflow
make execute-demo
```

| Check | v1.0.0 result | Scope |
| --- | --- | --- |
| Software tests | 201 passed | Local SQLite run, including stale decisions, wrong records and replay. |
| [Workflow evaluation](docs/week-7.md) | 19 of 20 exact outcomes | Synthetic transcripts and scripted decisions. All five committed operations returned the original proof on replay. |
| [Extraction comparison](docs/week-2-evaluation.md) | Rules matched 29 of 32 mentions. Qwen matched 12. | Ten familiar development conversations. Scoring the saved raw predictions gives F1 of 93.5% and 39.3%, respectively. |

**The miss matters.** In [W18](evaluations/workflow_inputs.json), finance approved CAD 72,500 with wording the rules did not recognize as sufficient. The workflow withheld a supported update. The [expected result](evaluations/workflow_labels.json) remains in the evaluation. Software tests can pass while a business outcome is missed.

The seller flow uses rules. Qwen2.5 1.5B Instruct Q4_K_M runs only in an optional, read-only comparison lab. The rules were developed with access to these examples. There is no held-out accuracy or measured seller impact here.

### Optional model and database checks

`make score` uses the [saved predictions](evaluations/runs/). For fresh local inference, provide a compatible llama.cpp server and the expected GGUF weights. These are excluded from the repository. See the [adapter](meetingos/extraction/qwen.py) and [benchmark settings](docs/week-2-evaluation.md).

```sh
export MEETINGOS_LLAMA_SERVER="/absolute/path/to/llama-server"
export MEETINGOS_QWEN_MODEL="/absolute/path/to/model.gguf"
make benchmark
```

For the optional PostgreSQL test run, point the test suite at trusted local PostgreSQL 16 binaries. It creates a disposable cluster.

```sh
.venv/bin/python -m pytest -q tests --pg-bin="/path/to/pg16/bin"
```

The mock receiver commits CRM changes and proof in one database transaction. A real integration would need independent destination evidence, permission checks, concurrency controls and a recovery plan for downstream automation. [Read the execution design](docs/week-6.md).

Built by [Aashish Sharma](https://aashishbuilds.com/) as an independent portfolio project with AI coding assistance.
