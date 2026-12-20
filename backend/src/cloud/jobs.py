"""Durable cloud jobs with the same 202 and polling contract as the local service."""
import json
import os
import uuid
import boto3

from ..domain import (DisruptionScenario, JobState, JobStatus, ScenarioResult,
                      SeatingPlan, SolverStatus, ValidationStatus)
from ..optimization import (DEFAULT_RAPID_STRATEGIES, ReserveStrategy,
                            build_comparison_result, solve_with_strategy)
from ..repositories import ConflictError, NotFoundError
from ..resilience import (build_resilience_certificate, evaluate_single_scenario,
                          generate_scenarios_from_contract, score_candidate_results)
from ..services import OptimizationService


class CloudOptimization(OptimizationService):
    def submit_generate_plan_job(self, event_id, mode="RAPID", strategies=None,
                                 candidate_time_limit=5, scenario_time_limit=3):
        mode = mode.upper()
        if mode not in ("RAPID", "CONVENTIONAL"):
            raise ValueError("Choose RAPID or CONVENTIONAL.")
        strategies = list(dict.fromkeys([ReserveStrategy.COMFORT_FIRST, *(strategies or DEFAULT_RAPID_STRATEGIES)]))
        return self._submit(event_id, mode, strategies=strategies, seconds=candidate_time_limit,
                            scenarioSeconds=scenario_time_limit)

    def submit_simulation_job(self, event_id, plan_id=None, scenarios=None, compare_conventional=True):
        plan_id = plan_id or self.repo.get_event(event_id).activePlanId
        if not plan_id:
            raise NotFoundError("Generate a plan first.")
        if scenarios and len(scenarios) > 32:
            raise ValueError("Limit each run to 32 scenarios.")
        return self._submit(event_id, "SIMULATE", planId=plan_id, compare=compare_conventional,
                            scenarios=[s.model_dump(mode="json") for s in scenarios or []],
                            seconds=5, scenarioSeconds=3.5)

    def _submit(self, eid, mode, **args):
        repo = self.repo
        head = repo.head(eid)
        if not head:
            raise NotFoundError("Unknown wedding.")
        job = JobStatus(jobId="JOB-" + uuid.uuid4().hex, eventId=eid,
                        jobType="RESILIENCE_SIMULATION" if mode == "SIMULATE" else "GENERATE_" + mode)
        ref = repo.put_blob(dict(mode=mode, snapshot=head["blob"], **args), "jobs")
        repo.save_job(job)
        try:
            boto3.client("stepfunctions").start_execution(
                stateMachineArn=os.environ["WORKFLOW_ARN"], name=job.jobId,
                input=json.dumps(dict(owner=repo.owner, job=job.jobId, request=ref)))
        except Exception:
            job.state, job.error = JobState.FAILED, "Could not start the AWS workflow."
            repo.save_job(job)
            raise
        return job


def valid(p):
    return (p.validationStatus == ValidationStatus.PASSED and
            p.solverStatus in (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE))


def prepare(repo, ctx):
    job = repo.get_job(ctx["job"])
    eid = job.eventId
    args = repo.read_blob(ctx["request"])
    if repo.head(eid)["blob"] != args["snapshot"]:
        raise ConflictError("Event changed before generation.")
    ev, guests = repo.get_event(eid), repo.get_guests(eid)
    venue, constraints, contract = repo.get_venue(eid), repo.get_constraints(eid), repo.get_contract(eid)
    if not guests or not any(t.available for t in venue.tables):
        raise ValueError("Add guests and available tables first.")
    job.state, job.stage, job.progress = JobState.RUNNING, "Generating seating candidates", 5
    repo.save_job(job)
    mode = args["mode"]

    def solve(strategy):
        return solve_with_strategy(eid, guests, venue, constraints, strategy, args["seconds"],
                                   2, ev.inputVersion, ev.version)

    if mode == "SIMULATE":
        primary = repo.get_plan(eid, args["planId"])
        if primary.inputVersion != ev.inputVersion or not valid(primary):
            raise ValueError("Regenerate the plan for the current inputs.")
        plans = [primary]
        if args["compare"]:
            conv = repo.get_plan(eid, ev.conventionalPlanId) if ev.conventionalPlanId else None
            if not conv or conv.inputVersion != ev.inputVersion or not valid(conv):
                conv = solve(ReserveStrategy.COMFORT_FIRST)
            plans.append(conv)
    else:
        strategies = args["strategies"] if mode == "RAPID" else [ReserveStrategy.COMFORT_FIRST]
        plans = [solve(ReserveStrategy(s)) for s in strategies]
    if not any(valid(p) for p in plans):
        raise ValueError("No validated candidate. Check the venue, guest rules and solver limits.")
    scenarios = [DisruptionScenario.model_validate(s) for s in args.get("scenarios", [])]
    if mode != "CONVENTIONAL" and not scenarios:
        scenarios = generate_scenarios_from_contract(contract, venue, guests)
    # Store only the inputs needed for one evaluation, not the complete event history.
    data = {"plans": [p.model_dump(mode="json") for p in plans],
            "scenarios": [s.model_dump(mode="json") for s in scenarios],
            "seconds": args["scenarioSeconds"], "eventId": eid}
    raw = repo._load_bundle(eid)
    data["inputs"] = {k: raw[k] for k in ("event", "guests", "venue", "constraints", "contract")}
    key = repo.put_blob(data, "jobs")
    pairs = [{"i": i, "j": j} for i, p in enumerate(plans) if valid(p) for j in range(len(scenarios))]
    job.progress, job.stage, job.totalSteps = 25, f"Testing {len(pairs)} scenario pairs", max(1, len(pairs))
    repo.save_job(job)
    return {"data": key, "tasks": pairs}


def evaluate(repo, ctx):
    data = repo.read_blob(ctx["data"])
    eid = data["eventId"]
    repo.cache[eid] = data["inputs"]
    i, j = ctx["pair"]["i"], ctx["pair"]["j"]
    result = evaluate_single_scenario(
        SeatingPlan.model_validate(data["plans"][i]),
        DisruptionScenario.model_validate(data["scenarios"][j]),
        repo.get_guests(eid), repo.get_venue(eid), repo.get_constraints(eid),
        repo.get_contract(eid).maxExistingGuestRelocation, data["seconds"], repo.get_event(eid).inputVersion)
    return repo.put_blob(result.model_dump(mode="json"), "jobs")


def finish(repo, ctx):
    job = repo.get_job(ctx["job"])
    eid = job.eventId
    args = repo.read_blob(ctx["request"])
    mode = args["mode"]
    head = repo.head(eid)
    if head["lastJob"] == job.jobId:
        job.state, job.stage, job.progress = JobState.COMPLETED, "Results already saved", 100
        repo.save_job(job)
        return
    if head["blob"] != args["snapshot"]:
        raise ConflictError("Event edited during computation. Run again.")
    data = repo.read_blob(ctx["batch"]["data"])
    plans = [SeatingPlan.model_validate(x) for x in data["plans"]]
    tasks, results = ctx["batch"]["tasks"], ctx["results"]
    expected = [(i,j) for i,p in enumerate(plans) if valid(p) for j in range(len(data["scenarios"]))]
    if [(t["i"], t["j"]) for t in tasks] != expected or len(tasks) != len(results):
        raise ValueError("Incomplete scenario run.")
    job.stage, job.progress = "Verifying and ranking results", 90
    repo.save_job(job)
    grouped = [[] for _ in plans]
    for (i, j), key in zip(expected, results):
        result = ScenarioResult.model_validate(repo.read_blob(key))
        if result.candidateId != plans[i].planId or result.scenarioId != data["scenarios"][j]["scenarioId"]:
            raise ValueError("Scenario result mismatch.")
        grouped[i].append(result)
    for plan, rows in zip(plans, grouped):
        if rows:
            summary = score_candidate_results(rows)
            for attr in ("resilienceScore", "worstCaseRelocation", "meanRelocation", "verifiedCount",
                         "failedCount", "unverifiedCount", "totalScenarios"):
                setattr(plan, attr, getattr(summary, attr))
        repo.save_plan(eid, plan, rows)
    ev = repo.get_event(eid)
    if mode == "RAPID":
        def rank(i):
            p = plans[i]
            return (-p.verifiedCount, p.worstCaseRelocation, p.meanRelocation, p.preferenceCost, p.runtimeMs)
        best = min((i for i,p in enumerate(plans) if valid(p)), key=rank)
    else:
        best = 0
    selected = plans[best]
    baseline = (1 if len(plans) > 1 else None) if mode == "SIMULATE" else 0
    if baseline is not None and valid(plans[baseline]):
        ev.conventionalPlanId = plans[baseline].planId
        ev = repo.update_event(ev, expected_version=ev.version)
    if mode == "RAPID":
        # Match local auto-publication. Revalidate immediately before committing the head.
        ev, selected = OptimizationService(repo).publish_plan(eid, selected.planId, ev.version)
    job.resultId = selected.planId
    job.details = {"planId": selected.planId, "candidateIds": [p.planId for p in plans]}
    if mode != "CONVENTIONAL":
        guests, venue = repo.get_guests(eid), repo.get_venue(eid)
        cert = build_resilience_certificate(ev, selected, repo.get_contract(eid), guests, venue, grouped[best])
        cert.solverSettings["scenarioSeconds"] = data["seconds"]
        repo.save_certificate(eid, cert)
        job.details["certificateId"] = cert.certificateId
        if mode == "SIMULATE":
            job.resultId = cert.certificateId
        repo._load_bundle(eid)["comparison"] = None
        if baseline is not None and valid(plans[baseline]):
            repo.save_comparison(eid, build_comparison_result(
                eid, plans[baseline], grouped[baseline], selected, grouped[best], guests, venue))
    repo.flush(job.jobId)
    job.state, job.stage, job.progress = JobState.COMPLETED, f"{mode} completed", 100
    job.completedSteps = job.totalSteps
    repo.save_job(job)
