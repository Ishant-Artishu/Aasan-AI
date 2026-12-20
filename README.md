# AASAN AI

**400 wedding guests. 420 seats. Where should the 20 empty seats go?**

A heater fails just as three more guests arrive. In the Sharma wedding simulation, the comfort-first plan moved seven seated guests. AASAN’s plan moved two. Both had the same 42 tables and the same 20 spare seats.

AASAN helps organizers decide where to leave space, rehearse disruptions before guests arrive and preview a recovery before asking anyone to move.

[Open the hosted app](https://main.d3v5wujl6crj4j.amplifyapp.com) · [Run locally](#run-locally) · [Explore the results](#two-identical-weddings) · [AWS architecture](#aws-architecture)

The hosted app requires an organizer invitation. The local demo and [offline results explorer](benchmarks/AASAN_evidence.html) work without AWS credentials. To use the explorer, download the HTML file and open it in a browser.

![Sharma wedding dashboard showing 400 guests, 42 tables, 20 reserve seats and nine verified disruptions out of eleven](docs/assets/dashboard.webp)

## Try the 400-guest wedding

1. Choose **Try a 400-Guest Wedding**. Select a table to see which seats are occupied, accessible or reserved. The **Guide** button walks through the workspace.
2. Click **Generate RAPID Plan**. The solver considers multiple ways to distribute the spare seats. Only validated plans can be selected.
3. In **Resilience Lab**, set the move limit to **5** and run **Resilience Tests**. Open the heater failure and table closure cases. A full ten-seat table cannot close within a five-person move limit.
4. In **Two Identical Weddings**, choose **Build comparison** if needed. Raise the preview limit to **10**, then **12**. The slider replays recorded recoveries without changing the plan or the saved certificate.
5. In **Live Control**, preview an unexpected arrival. Review the proposed moves before committing. Use **Certificate → Export JSON** to keep the results for a specific plan.

## Two Identical Weddings

The comparison below uses the synthetic Sharma guest list, a limit of five existing guests changing tables per disruption, and the same recovery solver. Candidate D kept spare seats in heated areas.

| Recorded result | Comfort-first | RAPID · heated-zone reserve |
|---|---:|---:|
| Disruptions verified | 7 of 11 | **9 of 11** |
| Verified share | 63.64% | **81.82%** |
| Failed / unresolved | 4 / 0 | 2 / 0 |
| Heater failure and three arrivals | 7 moves | **2 moves** |
| Table T01 closes | 10 moves | 10 moves |
| Initial preference penalty, lower is better | **2,972** | 7,606 |

**The trade-off matters.** The heated-zone plan covered two more disruptions at the cost of a higher initial preference penalty. Neither plan handled the table closure within five moves. This score describes the eleven tests in this run. It cannot predict the probability of success at a future wedding.

<details>
<summary>See the captured comparison and the held-out results</summary>

![Comparison table from the deployed synthetic demo, showing recovery success, verified moves and initial penalties](docs/assets/comparison.webp)

The [recorded demo](benchmarks/evidence/sharma.json) was transcribed from the app. Per-case move counts were read from the chart. The separation case can involve different guests in each plan. Mean moves in the screenshot cover each plan’s own verified cases.

For a separate check, we fixed the separation pairs and tested six synthetic weddings of 400 guests each. We selected each plan before running nine additional disruptions per wedding.

| Cases held back from selection | Comfort-first | RAPID |
|---|---:|---:|
| Three weddings with H1 as the only individual heater test during selection | **16/27** | 14/27 |
| Three other weddings with H1, H2 and H3 tested individually during selection | 15/27 | **18/27** |

The second set used different guest lists and changed one test. These runs show where each approach struggled. They cannot isolate the effect of adding heater tests. See the [experiment notes](docs/EXPERIMENTS.md) and [paired case data](benchmarks/evidence/paired_cases.csv).

</details>

## How RAPID picks a plan

RAPID stands for **Resilient Assignment Planning with Incremental Disruption Recovery**.

- **Plan.** Google OR-Tools CP-SAT generates a comfort-first baseline and alternatives that reserve space for families, wheelchair users and caregivers, heated areas, or a combination of needs.
- **Rehearse.** The organizer sets the disruption cases and the maximum number of existing guests who may change tables. The recovery solver prioritizes fewer moves, then seating preferences.
- **Verify.** A separate validator checks assignments, seats, capacity, accessibility, caregivers, separation, unavailable tables, locks and input version. A recovery must also fit the move limit. A timeout without a solution stays unverified.
- **Choose.** RAPID ranks valid plans by the number of verified scenarios. Ties favor fewer moves in verified cases, then lower initial preference cost and shorter planning time. The baseline can win.

[Algorithm details](docs/RAPID_ALGORITHM.md) · [Plan validator](backend/src/validation/plan_validator.py) · [Scoring code](backend/src/resilience/scorer.py)

## AWS architecture

[![AWS architecture for AASAN showing the organizer browser, Cognito, API Gateway, the RAPID workflow, shared storage and the separate Bedrock briefing path](docs/assets/AWS-Architecture.png)](docs/assets/AWS-Architecture.svg)

The API returns a job ID while Step Functions coordinates the worker Lambda. The browser polls for progress. DynamoDB tracks job status and the current event version. S3 stores compressed event snapshots and temporary job inputs and results.

**AI Coordinator** has two separate functions. The rule-based translator turns English, Hindi and Hinglish instructions into proposals for organizer approval. A separate Lambda calls Amazon Bedrock Nova Lite to draft a team briefing, rehearsal or comparison from summary data. The model receives no guest names, seating assignments or typed instructions. It cannot publish a plan.

[Architecture and data flow](docs/ARCHITECTURE.md) · [Deploy on AWS](docs/DEPLOYMENT.md) · [SAM template](template.yaml) · [Workflow definition](infrastructure/rapid.asl.json)

## Run locally

Use Python 3.12, Node.js and npm. From the repository root, open two terminals.

**Terminal 1 · FastAPI**

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
.\.venv\Scripts\python.exe backend/run_server.py
```

On macOS or Linux, use `python3` to create the environment and `.venv/bin/python` for the remaining commands.

**Terminal 2 · React**

```sh
cd frontend
npm ci
npm run dev
```

Open [the application](http://localhost:5173) or [the FastAPI docs](http://127.0.0.1:8000/docs). The development server proxies API requests to FastAPI. Local events stay under `backend/data/`. The hosted Bedrock route and Cognito sign-in require the AWS deployment.

## Test and reproduce

Run these commands from the repository root after completing the local setup. The cloud tests use simulated AWS services and a mocked model.

```powershell
.\.venv\Scripts\python.exe -m pip install -r backend/requirements-cloud-test.txt
.\.venv\Scripts\python.exe -m pytest -q backend/tests
npm --prefix frontend test
npm --prefix frontend run build
```

The [experiment guide](docs/EXPERIMENTS.md) includes the opt-in 400-guest workflow test and instructions for replaying both sets of held-out cases. Solver time limits can change results across runs.

## Source and credits

This AWS edition builds on the original local AASAN AI application by the **AASAN AI Contributors**. The [original source revision](https://github.com/Ishant-Artishu/Aasan-AI/tree/bd0c54864ed8c838433030a4b961e48cb4b8689a) contains the solver, validator, resilience simulator, coordinator rules, guest datasets and React application. The cloud edition adds deployment infrastructure, authenticated jobs, comparison tools, the guided tour and Bedrock briefings.

ChatGPT and Codex assisted with implementation, testing and documentation. See [credits and dependency sources](CREDITS.md) and the [MIT license](LICENSE).
