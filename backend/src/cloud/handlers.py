"""Lambda entrypoints. Only API Gateway receives browser traffic."""
import json
import logging

from mangum import Mangum

from ..api import create_app
from ..domain import JobState
from ..repositories import ConflictError
from .jobs import prepare, evaluate, finish
from .storage import CloudRepository


def error(code, detail):
    return {"statusCode": code, "headers": {"content-type": "application/json"},
            "body": json.dumps({"detail": detail})}


def api_handler(event, context):
    claims = event.get("requestContext", {}).get("authorizer", {}).get("jwt", {}).get("claims", {})
    if claims.get("token_use") != "access" or not claims.get("sub"):
        return error(401, "Organizer sign-in required.")
    if len(event.get("body") or "") > 1_000_000:
        return error(413, "Keep requests under 1 MB.")
    repo = CloudRepository(claims["sub"])
    try:
        response = Mangum(create_app(repo, cloud=True), lifespan="off")(event, context)
        if response["statusCode"] < 300:
            repo.flush()
        return response
    except ConflictError:
        return error(409, "This event changed. Reload and retry.")
    except Exception as exc:
        logging.error("API failed: %s", type(exc).__name__)
        return error(500, "Unable to complete this operation.")


def worker_handler(event, context):
    repo = CloudRepository(event["owner"])
    op = event["op"]
    if op == "fail":
        job = repo.get_job(event["job"])
        if job.state not in (JobState.COMPLETED, JobState.FAILED):
            job.state, job.stage, job.progress = JobState.FAILED, "Workflow failed", 100
            job.error = event.get("reason", "Check the Step Functions execution and retry.")
            repo.save_job(job)
        return {}
    try:
        return {"prepare": prepare, "evaluate": evaluate, "finish": finish}[op](repo, event)
    except (ValueError, ConflictError) as exc:
        if op in ("prepare", "finish"):
            job = repo.get_job(event["job"])
            job.error = str(exc)[:220] if type(exc) in (ValueError, ConflictError) else "Invalid input."
            job.state, job.stage = JobState.FAILED, "Job rejected"
            repo.save_job(job)
        raise RuntimeError("Workflow data rejected") from None
