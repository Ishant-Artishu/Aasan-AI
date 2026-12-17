"""Optimization engine exports."""

from .baseline_solver import solve_greedy_baseline, solve_with_strategy
from .infeasibility import explain_infeasibility
from .model_builder import BuiltSeatingModel, SeatingModelBuilder, map_cp_status
from .objective import ObjectiveWeights, compute_preference_cost
from .rapid_optimizer import (
    DEFAULT_RAPID_STRATEGIES,
    RapidCandidateEvaluation,
    RapidResult,
    build_comparison_result,
    run_rapid_optimization,
)
from .recovery_solver import RecoveryOutcome, solve_minimum_disruption_recovery
from .reserve_strategy import STRATEGY_LABELS, ReserveStrategy, apply_reserve_strategy

__all__ = [
    "BuiltSeatingModel",
    "DEFAULT_RAPID_STRATEGIES",
    "ObjectiveWeights",
    "RapidCandidateEvaluation",
    "RapidResult",
    "RecoveryOutcome",
    "ReserveStrategy",
    "STRATEGY_LABELS",
    "SeatingModelBuilder",
    "apply_reserve_strategy",
    "build_comparison_result",
    "compute_preference_cost",
    "explain_infeasibility",
    "map_cp_status",
    "run_rapid_optimization",
    "solve_greedy_baseline",
    "solve_minimum_disruption_recovery",
    "solve_with_strategy",
]
