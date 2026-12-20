# Deploy the 400-guest demo

The included [SAM template](../template.yaml) defines the full stack, including the Bedrock briefing route. No historical ZIP installers or routing patches are required for a new stack. Publishing these source files to GitHub does not update an existing Amplify app.

## Check the target

Use Python 3.12, AWS CLI v2 with browser login, AWS SAM CLI, Docker running Linux containers, Node.js and npm. The helper defaults to profile `aasan`, region `ap-southeast-2` and stack `aasan-ai`. Check your account, permissions and available budget before deploying. Resource usage and model calls can incur charges.

```powershell
aws login --profile aasan --region ap-southeast-2
aws sts get-caller-identity --profile aasan --region ap-southeast-2
python aws_demo.py check
```

Run commands from the repository root. If another stack already uses this name, choose a distinct `--stack` for every helper command unless you intend to update that stack. The sample uses the Sydney endpoint of Amazon Nova Lite. Confirm that your AWS account permits model invocation.

## Deploy and publish

```powershell
python aws_demo.py deploy
python aws_demo.py publish
python aws_demo.py status
```

Run each command after the previous one succeeds. The deploy step builds Lambda container images, stages them in ECR and prepares a CloudFormation change set. Review IAM changes and any replacement or deletion before accepting. Artifact uploads can occur before approval. The briefing Lambda uses inline Python. Keep the InlineCode in the template synchronized with [its source](../infrastructure/briefing.py).

The publish step reads the stack outputs, runs npm ci, injects the API URL and Cognito configuration at build time, uploads the frontend to Amplify and polls the deployment. Run only `python aws_demo.py publish` for frontend-only updates. Rebuild and deploy for backend or infrastructure changes.

## Verify the demo

- For a new organizer, run `python aws_demo.py invite` once. Enter the intended address at the prompt. Keep the temporary password private.
- Open the printed Studio URL and sign in. Generate a RAPID plan for the synthetic wedding. Match its job ID to the Step Functions execution and check the certificate.
- In AI Coordinator, choose a briefing goal and language. A successful model response displays **Amazon Bedrock draft**. A **Local checklist** indicates the fallback. An unauthenticated request receiving HTTP 401 checks access control only.
- If the browser cannot reach the API, confirm its origin matches the API CORS configuration. If AWS credentials expire, repeat the login command. Avoid sharing sign-in URLs, access tokens or raw job payloads.

## Retiring an environment

Inventory the resources and back up any event data you intend to keep. The S3 event bucket is retained on stack deletion. Check ECR images, SAM staging resources and any retained buckets separately. Never delete a shared deployment to clean up a local checkout.
