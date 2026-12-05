"""Candidate-scoped Q3 checks. Missing evidence never clears a safety gate."""

from math import isfinite
from typing import Mapping


def usable_evidence(record, case_id, candidate_id, checkpoint_m):
    """Require the same candidate, case and entire checkpoint prefix."""
    stop = record.get("coverage_end_m")
    return (record.get("case_id") == case_id and record.get("candidate_id") == candidate_id
            and record.get("coverage_start_m") == 0
            and isinstance(stop, (int, float)) and isfinite(stop) and stop >= checkpoint_m
            and record.get("evidence_kind") in {"observed", "approved_scenario"}
            and bool(record.get("source_id")))


def metric_state(value, limit):
    if (not isinstance(value, (float, int)) or not isfinite(value) or value < 0
            or not isinstance(limit, (float, int)) or not isfinite(limit) or limit < 0):
        return "pending"
    return "fail" if value > limit else "pass"


def screen_q3_scenario(
    checkpoint: Mapping, risks: Mapping, rules: Mapping, *, case_id: str,
    candidate_id: str, checkpoint_m: float,
) -> dict:
    """Return separate normal-operation, Q3, and advisory contingency statuses."""
    reserved = checkpoint.get("status")
    if reserved in {"not_reached", "below_battery_reserve", "no_fatigue_margin", "below_fatigue_reserve"}:
        depletion = "fail"
    elif reserved == "reserve_pass_fatigue_limit_not_reached":
        depletion = "pass"
    else:
        depletion = "pending"

    joint = risks.get("joint") or {}
    joint_checks = {}
    for stream in rules["required_joint_streams"]:
        record = (joint.get("streams") or {}).get(stream) or {}
        joint_checks[stream] = (
            metric_state(record.get("peak_abs_Nm"), rules["joint_peak_limit_Nm"])
            if usable_evidence(record, case_id, candidate_id, checkpoint_m) else "pending"
        )
    joint_state = combine(list(joint_checks.values()))
    literature_state = "disabled"
    if joint.get("literature_constraint_enabled"):
        domains = [d.get("literature_constraint") for d in joint["domains"] if d["distance_m"] > 0]
        literature_state = combine([
            metric_state(d["peak_abs_Nm"], rules["joint_peak_limit_Nm"]) if d else "pending" for d in domains
        ])

    gait = risks.get("gait") or {}
    gait_covered = usable_evidence(gait, case_id, candidate_id, checkpoint_m)
    gait_metrics = {metric: gait.get(metric) if gait_covered else None
                    for metric in rules["gait_report_metrics"]}
    gait_report = dict(mode="report_only", source_id=gait.get("source_id") if gait_covered else None,
                       status="available" if all(v is not None for v in gait_metrics.values())
                       else "awaiting_evidence", metrics=gait_metrics)

    overall = combine([depletion, joint_state,
                       "pass" if rules.get("approval_status") == "approved" else "pending"])
    return dict(case_id=case_id, candidate_id=candidate_id, status=overall,
                checkpoint_and_reserve=depletion,
                contingency=(risks.get("depletion") or {}).get("continuation_status", "unavailable"),
                joint=joint_state, joint_checks=joint_checks,
                joint_literature_stress=literature_state, gait=gait_report)


def combine(states):
    if "fail" in states:
        return "fail"
    if states and all(state == "pass" for state in states):
        return "pass"
    return "pending"


def screen_q3_candidate(case_results: Mapping, rules: Mapping, *, candidate_id: str) -> dict:
    """Require all proposed mandatory routes for one candidate."""
    persons = {case_id.split("-", 1)[0] for case_id in case_results}
    if len(persons) != 1:
        raise ValueError("Supply case results for exactly one person class")
    person = next(iter(persons))
    required = rules["required_cases_by_person"][person]
    status_by_case = {}
    for case_id in required:
        row = case_results.get(case_id) or {}
        status_by_case[case_id] = (row.get("status", "pending")
                                   if row.get("candidate_id") == candidate_id and row.get("case_id") == case_id
                                   else "pending")
    return dict(candidate_id=candidate_id, status=combine(list(status_by_case.values())),
                status_by_case=status_by_case)
