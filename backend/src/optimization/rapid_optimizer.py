"""RAPID — Resilient Assignment Planning with Incremental Disruption Recovery (Section 7)."""

from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from typing import Callable, Optional

from ..domain import (
    ComparisonMetrics,
    ComparisonResult,
    Constraint,
    DisruptionScenario,
    Guest,
    ResilienceContract,
    RsvpStatus,
    ScenarioResult,
    SeatingPlan,
    SolverStatus,
    VenueConfig,
)
from ..resilience.scenario_generator import generate_scenarios_from_contract
from ..resilience.scorer import score_candidate_results
from ..resilience.simulator import evaluate_plan_against_scenarios
from .baseline_solver import solve_with_strategy
from .objective import ObjectiveWeights
from .reserve_strategy import ReserveStrategy

DEFAULT_RAPID_STRATEGIES: list[ReserveStrategy] = [
    ReserveStrategy.COMFORT_FIRST,
    ReserveStrategy.CONTIGUOUS_FAMILY,
    ReserveStrategy.ACCESSIBILITY_AWARE,
    ReserveStrategy.HEATED_ZONE,
    ReserveStrategy.COMBINED_RESERVE,
]


@dataclass
class RapidCandidateEvaluation:
    plan: SeatingPlan
    scenarioResults: list[ScenarioResult]


@dataclass
class RapidResult:
    selectedPlan: SeatingPlan
    conventionalPlan: SeatingPlan
    candidates: list[RapidCandidateEvaluation]
    scenarios: list[DisruptionScenario]
    totalRuntimeMs: int


ProgressCallback = Callable[[str, int, int, str], None]


def run_rapid_optimization(
    event_id: str,
    guests: list[Guest],
    venue: VenueConfig,
    constraints: list[Constraint],
    contract: ResilienceContract,
    strategies: list[ReserveStrategy] | None = None,
    scenarios: list[DisruptionScenario] | None = None,
    candidate_time_limit: float = 6.0,
    scenario_time_limit: float = 3.5,
    input_version: int = 1,
    plan_version: int = 1,
    weights: ObjectiveWeights | None = None,
    on_progress: Optional[ProgressCallback] = None,
) -> RapidResult:
    """
    Execute the 6-phase RAPID algorithm:
      Phase 1 & 2: Generate conventional baseline + reserve strategy candidates
      Phase 3: Generate explicit scenarios from ResilienceContract
      Phase 4: Run minimum-disruption recovery across (candidate x scenario) in parallel
      Phase 5: Compute resilience score R(x)
      Phase 6: Lexicographic candidate ranking & selection
    """
    t0 = time.perf_counter()
    strategy_list = strategies or DEFAULT_RAPID_STRATEGIES
    scenario_list = scenarios or generate_scenarios_from_contract(contract, venue, guests)

    total_steps = len(strategy_list) + len(strategy_list) * max(1, len(scenario_list)) + 1
    completed_steps = 0

    def report(stage: str, detail: str) -> None:
        if on_progress:
            on_progress(stage, completed_steps, total_steps, detail)

    report("Generating candidate plans", f"Building {len(strategy_list)} reserve strategy candidates")

    # Phase 1 & 2: Solve initial candidate plans in parallel
    candidate_plans_by_idx: dict[int, SeatingPlan] = {}
    with ThreadPoolExecutor(max_workers=min(4, len(strategy_list))) as pool:
        futs = {
            pool.submit(
                solve_with_strategy,
                event_id,
                guests,
                venue,
                constraints,
                strat,
                candidate_time_limit,
                2,
                input_version,
                plan_version,
                weights,
            ): idx
            for idx, strat in enumerate(strategy_list)
        }
        for fut in as_completed(futs):
            idx = futs[fut]
            candidate_plans_by_idx[idx] = fut.result()
            completed_steps += 1
            report(
                "Generating candidate plans",
                f"Solved {candidate_plans_by_idx[idx].strategyName}",
            )

    candidate_plans = [candidate_plans_by_idx[i] for i in range(len(strategy_list))]
    conventional_plan = candidate_plans[0]

    # If all candidates failed / infeasible, return immediately with diagnostics
    feasible_candidates = [
        p for p in candidate_plans if p.solverStatus in (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE)
    ]
    if not feasible_candidates:
        return RapidResult(
            selectedPlan=conventional_plan,
            conventionalPlan=conventional_plan,
            candidates=[RapidCandidateEvaluation(plan=p, scenarioResults=[]) for p in candidate_plans],
            scenarios=scenario_list,
            totalRuntimeMs=int((time.perf_counter() - t0) * 1000),
        )

    # Phase 4 & 5: Evaluate each feasible candidate against all scenarios
    evaluations: list[RapidCandidateEvaluation] = []
    for p in candidate_plans:
        if p.solverStatus not in (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE):
            evaluations.append(RapidCandidateEvaluation(plan=p, scenarioResults=[]))
            completed_steps += len(scenario_list)
            continue

        def on_sc_done(res: ScenarioResult) -> None:
            nonlocal completed_steps
            completed_steps += 1
            report(
                "Evaluating disruption scenarios",
                f"{p.strategyName}: {res.scenarioName} -> {res.verificationStatus.value}",
            )

        sc_results = evaluate_plan_against_scenarios(
            plan=p,
            scenarios=scenario_list,
            guests=guests,
            venue=venue,
            constraints=constraints,
            relocation_budget=contract.maxExistingGuestRelocation,
            solver_time_limit_seconds=scenario_time_limit,
            max_workers=6,
            input_version=input_version,
            weights=weights,
            on_scenario_done=on_sc_done,
        )
        summary = score_candidate_results(sc_results)
        p.resilienceScore = summary.resilienceScore
        p.worstCaseRelocation = summary.worstCaseRelocation
        p.meanRelocation = summary.meanRelocation
        p.verifiedCount = summary.verifiedCount
        p.failedCount = summary.failedCount
        p.unverifiedCount = summary.unverifiedCount
        p.totalScenarios = summary.totalScenarios
        evaluations.append(RapidCandidateEvaluation(plan=p, scenarioResults=sc_results))

    # Phase 6: Rank feasible evaluated candidates (Section 7 Phase 6)
    feasible_evals = [
        e
        for e in evaluations
        if e.plan.solverStatus in (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE)
    ]
    feasible_evals.sort(
        key=lambda e: (
            -(e.plan.verifiedCount),
            e.plan.worstCaseRelocation if e.plan.worstCaseRelocation is not None else 10**6,
            e.plan.meanRelocation if e.plan.meanRelocation is not None else 10**6,
            e.plan.preferenceCost,
            e.plan.runtimeMs,
        )
    )

    selected_eval = feasible_evals[0]
    selected_plan = selected_eval.plan
    completed_steps = total_steps
    report("Candidate selected", f"Selected {selected_plan.strategyName} (R={selected_plan.resilienceScore}%)")

    return RapidResult(
        selectedPlan=selected_plan,
        conventionalPlan=conventional_plan,
        candidates=evaluations,
        scenarios=scenario_list,
        totalRuntimeMs=int((time.perf_counter() - t0) * 1000),
    )


def build_comparison_result(
    event_id: str,
    conventional_plan: SeatingPlan,
    conventional_results: list[ScenarioResult],
    aasan_plan: SeatingPlan,
    aasan_results: list[ScenarioResult],
    guests: list[Guest],
    venue: VenueConfig,
) -> ComparisonResult:
    """Construct Two Identical Weddings comparative metrics from identical scenario runs."""
    confirmed_count = sum(1 for g in guests if g.rsvpStatus == RsvpStatus.CONFIRMED)
    avail_cap = sum(t.capacity for t in venue.tables if t.available)
    reserve_total = max(0, avail_cap - confirmed_count)

    def to_metrics(plan: SeatingPlan, results: list[ScenarioResult]) -> ComparisonMetrics:
        summary = score_candidate_results(results)
        latencies = [r.executionTimeMs for r in results]
        mean_rec_ms = round(sum(latencies) / len(latencies), 1) if latencies else 0.0
        # Reserve utilization: avg spare capacity consumed across verified unexpected arrival scenarios
        arrival_results = [
            r for r in results if r.newGuestsAccommodated > 0 and r.verificationStatus.value == "VERIFIED"
        ]
        if arrival_results and reserve_total > 0:
            avg_new = sum(r.newGuestsAccommodated for r in arrival_results) / len(arrival_results)
            util_pct = round(min(100.0, 100.0 * avg_new / reserve_total), 1)
        else:
            util_pct = 0.0

        return ComparisonMetrics(
            planId=plan.planId,
            strategyName=plan.strategyName,
            initialPreferenceCost=plan.preferenceCost,
            planningLatencyMs=plan.runtimeMs,
            reserveCapacityTotal=reserve_total,
            reserveUtilizationPct=util_pct,
            totalScenarios=summary.totalScenarios,
            verifiedScenarios=summary.verifiedCount,
            failedScenarios=summary.failedCount,
            unverifiedScenarios=summary.unverifiedCount,
            recoverySuccessRate=summary.resilienceScore,
            meanGuestRelocation=summary.meanRelocation,
            worstCaseRelocation=summary.worstCaseRelocation,
            mandatoryViolations=summary.mandatoryViolations,
            meanRecoveryLatencyMs=mean_rec_ms,
        )

    conv_m = to_metrics(conventional_plan, conventional_results)
    aasan_m = to_metrics(aasan_plan, aasan_results)

    improved_rate = aasan_m.recoverySuccessRate > conv_m.recoverySuccessRate
    improved_moves = (
        aasan_m.recoverySuccessRate >= conv_m.recoverySuccessRate
        and aasan_m.meanGuestRelocation < conv_m.meanGuestRelocation
    )
    hypothesis_supported = improved_rate or improved_moves

    if hypothesis_supported:
        summary_text = (
            f"Under identical venue capacity ({avail_cap} seats, {reserve_total} reserve) and identical disruptions, "
            f"AASAN RAPID achieved {aasan_m.recoverySuccessRate}% verified recovery (mean {aasan_m.meanGuestRelocation} moves, "
            f"worst-case {aasan_m.worstCaseRelocation}) vs Conventional CP-SAT at {conv_m.recoverySuccessRate}% "
            f"(mean {conv_m.meanGuestRelocation} moves, worst-case {conv_m.worstCaseRelocation})."
        )
    else:
        summary_text = (
            f"Both plans achieved {aasan_m.recoverySuccessRate}% vs {conv_m.recoverySuccessRate}% recovery "
            f"(mean moves {aasan_m.meanGuestRelocation} vs {conv_m.meanGuestRelocation}) under identical recovery solver."
        )

    return ComparisonResult(
        eventId=event_id,
        conventional=conv_m,
        aasan=aasan_m,
        conventionalResults=conventional_results,
        aasanResults=aasan_results,
        hypothesisSupported=hypothesis_supported,
        summary=summary_text,
    )
