"""Evaluate one Q4 candidate through the shared Q2 simulation."""

from copy import deepcopy
from typing import Callable, Mapping


def evaluate_candidate(
    *,
    case: dict,
    simulate_route: Callable,
    assess: Callable,
    dt_s: float = 0.5,
    assistance_policy: Callable | None = None,
    q3_check: Callable | None = None,
) -> tuple[Mapping, Mapping]:
    """Run one prepared candidate case and return the complete Q2 result and assessment.

    Inject Q2's route_api.simulate_route for real runs. Q2 assembles Q1 internally.
    The caller supplies all candidate settings in case and uses a pure policy.
    """
    trace = simulate_route(
        deepcopy(case),
        dt_s=dt_s,
        assistance_policy=assistance_policy,
    )
    assessment = assess(trace)
    if q3_check is not None:
        assessment = {**assessment, "q3_screen": q3_check(trace)}
    return trace, assessment
