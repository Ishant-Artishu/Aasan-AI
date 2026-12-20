# AASAN AI — Local REST API Specification

Base URL: `http://127.0.0.1:8000` (proxied via `/api` in Vite dev server)

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/health` | Health check |
| `GET` | `/events` | List saved events |
| `POST` | `/events` | Create wedding event |
| `POST` | `/events/demo` | Create/reset 400-guest Sharma Wedding demo |
| `GET` | `/events/{eventId}` | Retrieve event dashboard bundle |
| `PATCH` | `/events/{eventId}` | Update event metadata (optional `expectedVersion`) |
| `POST` | `/events/{eventId}/guests/import` | Bulk import guests from CSV |
| `GET` | `/events/{eventId}/guests` | Retrieve event guest list |
| `POST` | `/events/{eventId}/guests` | Add guests |
| `PATCH` | `/events/{eventId}/guests/{guestId}` | Update guest attributes or lock status |
| `POST` | `/events/{eventId}/guests/{guestId}/check-in` | Check in arriving guest and lock seat |
| `PUT` | `/events/{eventId}/venue` | Update venue layout, tables, and warm zones |
| `POST` | `/events/{eventId}/constraints` | Add hard or soft constraint |
| `GET` | `/events/{eventId}/constraints` | List constraints |
| `DELETE` | `/events/{eventId}/constraints/{constraintId}` | Remove constraint |
| `POST` | `/events/{eventId}/plans/generate` | Start async RAPID or Conventional optimization (`202 Accepted`) |
| `GET` | `/events/{eventId}/plans` | List candidate and generated plans |
| `GET` | `/events/{eventId}/plans/{planId}` | Retrieve full plan with seat allocations & scenario results |
| `POST` | `/events/{eventId}/plans/{planId}/publish` | Independently validate and publish plan with optimistic locking (`409` on stale version) |
| `POST` | `/events/{eventId}/contracts` | Save Seating Resilience Contract |
| `GET` | `/events/{eventId}/contracts` | Retrieve Seating Resilience Contract |
| `POST` | `/events/{eventId}/simulations` | Start async resilience simulation & Two Identical Weddings comparison (`202 Accepted`) |
| `GET` | `/events/{eventId}/comparison` | Retrieve Two Identical Weddings metrics |
| `GET` | `/jobs/{jobId}` | Poll async job progress |
| `GET` | `/events/{eventId}/certificates` | List issued Resilience Certificates |
| `GET` | `/events/{eventId}/certificates/{certificateId}` | Retrieve specific certificate (auto-flags `OUTDATED` if `inputVersion` changed) |
| `POST` | `/events/{eventId}/recovery/preview` | Preview minimum-disruption recovery proposal |
| `POST` | `/events/{eventId}/recovery/commit` | Commit approved recovery with optimistic locking |
| `POST` | `/events/{eventId}/ai/interpret` | Translate English/Hindi/Hinglish instructions into guarded proposals |
| `GET` | `/events/{eventId}/audits` | Retrieve event mutation & publication audit trail |

## AWS-only briefing endpoint

The deployed HTTP API also exposes `POST /briefing` through a separate Lambda. It requires a Cognito access token, accepts only validated summary fields and returns a draft. See the [request schema](../frontend/src/services/briefing.ts) and [Lambda handler](../infrastructure/briefing.py). Local FastAPI does not serve this endpoint.
