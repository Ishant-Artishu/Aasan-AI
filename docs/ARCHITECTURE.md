# AASAN AI on AWS

[View the editable SVG](assets/AWS-Architecture.svg) · [Open the high-resolution PNG](assets/AWS-Architecture.png) · [Deployment guide](DEPLOYMENT.md)

![AASAN AWS request, solver, storage and AI architecture](assets/AWS-Architecture.png)

## What happens when an organizer generates a plan?

1. **Sign in.** Amplify serves the Vite build. The browser authenticates with Cognito and sends an access token to the HTTP API. API Gateway checks the JWT. The API Lambda checks the token type and takes the organizer ID from its claims.
2. **Queue the run.** FastAPI receives `POST /events/{eventId}/plans/generate`. The API saves a reference to the current event snapshot in S3, creates a DynamoDB job and starts a Standard Step Functions execution. The client receives HTTP 202 and polls `GET /jobs/{jobId}`.
3. **Prepare.** The worker checks that the event snapshot still matches, solves the candidate plans and constructs the requested disruptions. Only candidates with a feasible or optimal solver result and a passing validator enter the evaluation batch.
4. **TestScenarios.** A Map state invokes the same worker Lambda once per candidate and scenario pair, with a maximum of four concurrent iterations. Workers return S3 keys for their results. The state machine passes references between steps.
5. **VerifyAndSave.** The worker collects results, ranks candidates and saves the selected plan and its version-bound certificate. A simulation can also compare a previously selected plan against a valid baseline. The browser reloads the event after job completion.
6. **Handle failure.** The workflow retries designated Lambda service errors. If a step still fails, the workflow routes to RecordFailure. When a competing edit invalidates a snapshot, refresh the event before starting a new run.

| Implementation | Responsibility |
|---|---|
| [SAM](../template.yaml) | Hosting, organizer identity, API routes, Lambda functions, workflow, roles, storage and log groups |
| [Workflow](../infrastructure/rapid.asl.json) | Task ordering, concurrency, retries and failure reporting |
| [Handlers](../backend/src/cloud/handlers.py) | JWT checks, FastAPI adapter and worker dispatch |
| [Jobs](../backend/src/cloud/jobs.py) | Snapshot checks, planning, evaluation and publication |
| [Storage](../backend/src/cloud/storage.py) | Organizer partitioning, snapshots and conditional writes |
| [Briefing function](../infrastructure/briefing.py) | Input validation, bounded model request and response checks |

## Storage and concurrent edits

The API and worker scope DynamoDB keys to the signed-in organizer. Each event record points to a compressed JSON bundle in a private S3 bucket. To publish, the repository writes a new object and changes the DynamoDB pointer only if the previous pointer is still current. If another request has already updated it, the API reports a conflict. This protects the active plan against a stale overwrite.

Job artifacts under `jobs/` have a two-day lifecycle rule. Event snapshots under `events/` are outside that rule. The stack retains the bucket on deletion. Review stored objects and costs when retiring an environment. The three Lambda log groups have seven-day retention.

## Two coordinator paths

| Browser action | Route | Authority |
|---|---|---|
| Interpret instruction | `POST /events/{eventId}/ai/interpret` | FastAPI rules produce proposals. The organizer chooses whether to apply changes through event endpoints. |
| Generate briefing | `POST /briefing` | A dedicated Lambda invokes Nova Lite and returns a draft. Its execution role cannot read or write the event table or bucket. |

The browser checks the active plan and certificate before offering a briefing. It sends counts, a preset disruption category, language and goal. A comparison adds the two preference penalties and baseline counts. The Lambda checks the schema and totals. It trusts the browser for the supplied summary and cannot independently certify the result. The model receives neither organizer tokens nor the instruction text. An unavailable or rejected response yields a labelled local checklist.

## Local development

Vite proxies `/api` to FastAPI on port 8000. The local repository writes JSON under `backend/data/` and the local service runs jobs in process. The deployed app uses Cognito, a separate briefing route and durable AWS jobs. The local [REST reference](API_SPEC.md) lists the shared event endpoints.
