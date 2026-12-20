# Credits and provenance

The local seating application, solver, validator, rule-based coordinator, synthetic guest lists and original benchmark code are credited to **AASAN AI Contributors** under the [MIT license](LICENSE). See the [source revision before the AWS edition](https://github.com/Ishant-Artishu/Aasan-AI/tree/bd0c54864ed8c838433030a4b961e48cb4b8689a). The original copyright and permission notice remain in this distribution.

This edition integrates AWS hosting and storage, job orchestration, Bedrock briefings, comparison and budget tools, onboarding, additional experiments and documentation. ChatGPT and Codex assisted with planning, coding, tests and documentation. The dashboard and benchmark images show the synthetic Sharma wedding. The AWS diagram describes the supplied SAM template and workflow.

## Key dependencies

| Area | Software | Dependency record |
|---|---|---|
| Optimization and API | Google OR-Tools, FastAPI, Pydantic, Uvicorn | [Python requirements](backend/requirements.txt) |
| Cloud runtime | Boto3, Mangum, AWS Lambda Python base image | [Version pins](backend/requirements-cloud.txt) · [Container build](Dockerfile.lambda) |
| Web application | React, Vite, TypeScript, Konva, Tailwind CSS, Recharts, Lucide, TanStack Query and Zustand | [Frontend manifest](frontend/package.json) · [Locked dependency versions and license metadata](frontend/package-lock.json) |
| Tests | pytest, Moto, HTTPX, Vitest and Testing Library | [Cloud test dependencies](backend/requirements-cloud-test.txt) · [Frontend manifest](frontend/package.json) |

Each dependency retains its own license. AWS hosted services and Amazon Nova Lite are used through their service interfaces. No model weights are distributed here.
