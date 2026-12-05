"""Unified Q4 evaluation of the existing Q1–Q4.1 models."""

from contextlib import contextmanager
from copy import deepcopy
from importlib import import_module
import io
import json
from math import isclose, isfinite
from pathlib import Path
from runpy import run_path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import zipfile

from checkpoint_contingency import checkpoint_status
from depletion_bridge import DEPLETION_COMMIT, install_upstream, load_api, resume
from gait_metabolic_adapter import prepare_gait_scenario
from joint_route_adapter import JOINT_COMMIT, JointRouteAdapter
from q3_screen import screen_q3_scenario
from search_candidates import COMMIT, Candidate, assemble

HERE = Path(__file__).resolve().parent
J_PER_WH = 3600
S_PER_MIN = 60


@contextmanager
def runtime(joint_evidence=(), *, literature_constraint=False):
    """Load pinned shared components once for a serial group of evaluations."""
    root = HERE.parents[2]
    existing = set(sys.modules)
    with tempfile.TemporaryDirectory(prefix="exo-m0-", dir=root) as directory:
        workspace = Path(directory)
        for commit, paths in ((COMMIT, ("code/exo/q1", "code/exo/q2")),
                              (JOINT_COMMIT, ("code/exo/q3/joint",))):
            data = subprocess.check_output(["git", "archive", "--format=zip", commit, *paths], cwd=root)
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                archive.extractall(workspace)
        install_upstream(workspace)
        path = str(workspace/"code/exo/q2")
        sys.path.insert(0, path)
        try:
            route = import_module("route_api")
            engine = import_module("simulator")
            if not Path(engine.__file__).is_relative_to(workspace):
                raise RuntimeError("M0 requires an isolated process for the pinned Q2 runtime")
            rules = json.loads((HERE/"q3-screen-draft.json").read_text(encoding="utf-8"))
            gait = json.loads((HERE/"gait-metabolic-draft.json").read_text(encoding="utf-8"))
            gait["shift_scenarios_pp"] = sorted(set(gait["shift_scenarios_pp"]) | {6, 6.25, 8, 8.75})
            collision = run_path(str(HERE.parent/"q3/gait/collision_sensitivity.py"))["collision_case"]
            yield SimpleNamespace(route=route, engine=engine, rules=rules, gait=gait, collision=collision,
                                  depletion=load_api(workspace),
                                  joint=JointRouteAdapter(workspace/"code/exo/q3/joint",
                                                          rules["joint_peak_limit_Nm"], joint_evidence,
                                                          literature_constraint=literature_constraint))
        finally:
            sys.path.remove(path)
            for name in set(sys.modules) - existing:
                file = getattr(sys.modules[name], "__file__", None)
                if file and Path(file).is_relative_to(workspace):
                    sys.modules.pop(name)


def accounting(trace, config):
    end = trace["final_state"]
    intervals = trace["trajectory"]
    values = tuple(vars(end).values())
    if not all(isfinite(value) for value in values):
        raise FloatingPointError("Non-finite final state")
    electric_J = sum(x["power"].P_electric_W * (x["end"].time_s-x["start"].time_s)
                     for x in intervals)
    metabolic_J = sum(x["power"].P_met_W * (x["end"].time_s-x["start"].time_s)
                      for x in intervals)
    expected_Wh = config.initial_battery_Wh-end.battery_Wh if config.battery_enabled else 0.
    if end.battery_Wh < -1e-8 or any(x["end"].battery_Wh < -1e-8 for x in intervals):
        raise FloatingPointError("Battery below numerical tolerance")
    if not isclose(electric_J/J_PER_WH, expected_Wh, abs_tol=1e-7, rel_tol=1e-9):
        raise FloatingPointError("Electric power integral is inconsistent with battery state")
    if not isclose(metabolic_J, end.metabolic_J, abs_tol=1e-5, rel_tol=1e-9):
        raise FloatingPointError("Metabolic power integral is inconsistent with cumulative energy")
    return dict(electric_J=electric_J, electricity_used_Wh=electric_J/J_PER_WH,
                metabolic_J=end.metabolic_J, time_s=end.time_s, time_min=end.time_s/S_PER_MIN,
                distance_m=end.distance_m, elevation_m=end.elevation_m, ascent_m=end.ascent_m,
                fatigue=end.fatigue, remaining_Wh=max(0., end.battery_Wh))


def simulate(candidate, scenario, *, mode="fixed_route", target_m=None, dt_s=.5,
             shift_pp=0, person=None, terrain=None, level_W=None, stairs_W=None,
             candidate_id=None, joint_evidence=(), model=None, energy_density_Wh_kg=180.,
             reserve_fraction=.1, literature_constraint=False, export_joint_context=False):
    """Evaluate a candidate and optionally export the evidence binding for its reached prefix."""
    if mode not in {"fixed_route", "maximum_endurance"}:
        raise ValueError("Unknown simulation mode")
    if mode == "fixed_route" and (target_m is None or not isfinite(target_m) or target_m <= 0):
        raise ValueError("Fixed-route evaluation requires a positive distance in metres")
    if mode == "maximum_endurance" and target_m is not None:
        raise ValueError("Maximum endurance does not accept a target distance")
    if not isfinite(dt_s) or dt_s <= 0 or not 1 <= candidate.mass_kg <= 4:
        raise ValueError("Invalid step or battery mass")
    if not isfinite(energy_density_Wh_kg) or energy_density_Wh_kg <= 0 or not 0 <= reserve_fraction < 1:
        raise ValueError("Invalid energy density or reserve fraction")
    if joint_evidence and model is not None:
        raise ValueError("Pass evidence when opening a reusable runtime")
    if model is None:
        with runtime(joint_evidence, literature_constraint=literature_constraint) as loaded:
            return simulate(candidate, scenario, mode=mode, target_m=target_m, dt_s=dt_s,
                            shift_pp=shift_pp, person=person, terrain=terrain,
                            level_W=level_W, stairs_W=stairs_W, candidate_id=candidate_id, model=loaded,
                            energy_density_Wh_kg=energy_density_Wh_kg, reserve_fraction=reserve_fraction,
                            export_joint_context=export_joint_context)

    if literature_constraint and not model.joint.literature_constraint:
        raise ValueError("Enable the literature constraint when opening the runtime")
    base = deepcopy(model.route.load_case(scenario) if isinstance(scenario, str) else scenario)
    if person:
        base["config"]["person"].update(person)
    if terrain is not None:
        base["config"]["route"] = deepcopy(terrain)
    case, policy = assemble(base, candidate, lambda _: deepcopy(base), energy_density_Wh_kg=energy_density_Wh_kg)
    for key, value in (("level", level_W), ("stairs", stairs_W)):
        if value is not None:
            case["assistance_mechanical_W"][key] = value
    prepared = prepare_gait_scenario(model.route.prepare_simulation, case, model.collision, model.gait,
                                     shift_pp, dt_s=dt_s, assistance_policy=policy)
    provenance = dict(q1_q2_commit=COMMIT, restart_commit=DEPLETION_COMMIT, joint_commit=JOINT_COMMIT)
    result = dict(mode=mode, case_id=case["case_id"], candidate_id=candidate_id or str(candidate),
                  target_m=target_m, dt_s=dt_s, shift_pp=shift_pp, provenance=provenance,
                  nominal_capacity_Wh=prepared.config.initial_battery_Wh, reserve_fraction=reserve_fraction)
    try:
        return _evaluate(result, model, base, case, prepared, export_joint_context)
    except (FloatingPointError, OverflowError, ValueError) as error:
        if isinstance(error, ValueError) and str(error) != "Invalid or unsupported energy output":
            raise
        return dict(result, status="numerical_error", stop_reason="numerical_error",
                    error=str(error), savings_pct=None, certified=False)


def _evaluate(result, model, base, case, prepared, export_joint_context):
    target, dt = result["target_m"], result["dt_s"]
    config = prepared.config
    trace = model.engine.simulate(config, prepared.energy_callback, prepared.assistance_callback,
                                  target_distance_m=target, **prepared.kwargs)
    metrics = accounting(trace, config)
    end, reason = trace["final_state"], trace["stop_reason"]
    checkpoint = target if target is not None else end.distance_m
    state = (checkpoint_status(trace, checkpoint, result["reserve_fraction"]*config.initial_battery_Wh, config.fatigue_limit)
             if trace["trajectory"] and checkpoint > 0 else {"reached": False, "status": "not_reached"})
    if state["status"] == "reserve_pass_fatigue_limit_not_reached" and state["fatigue_margin"] < .001:
        state["status"] = "below_fatigue_reserve"
    joint = model.joint.assess(trace, config, case, candidate_id=result["candidate_id"],
                               case_id=case["case_id"], shift=result["shift_pp"], dt=dt,
                               checkpoint=checkpoint, state=state, export_context=export_joint_context)
    gate = screen_q3_scenario(state, {"joint": joint}, model.rules, case_id=case["case_id"],
                              candidate_id=result["candidate_id"], checkpoint_m=checkpoint)
    continuation = resume(model.depletion, case, trace, config, dt) if reason == "battery_depleted" else None
    savings, bare_metrics = None, None
    if target is not None:
        bare = deepcopy(base)
        bare["config"].update(device={"mode": "none", "auxiliary_W": 0},
                              battery_enabled=False, initial_battery_Wh=0.)
        p = model.route.prepare_simulation(bare, dt_s=dt, assistance_policy=lambda *_: {"mechanical_W": 0.})
        reference = model.engine.simulate(p.config, p.energy_callback, p.assistance_callback,
                                          target_distance_m=target, **p.kwargs)
        bare_metrics = dict(accounting(reference, p.config), stop_reason=reference["stop_reason"])
        if state["reached"] and reference["final_state"].distance_m >= target - 1e-7:
            baseline_J = bare_metrics["metabolic_J"]
            if baseline_J > 0:
                savings = 100*(baseline_J-metrics["metabolic_J"])/baseline_J
    reached = target is not None and state["reached"]
    return dict(result, status="joint_constraint_violation" if gate["joint"] == "fail" else "evaluated",
                stop_reason=reason, metrics=metrics,
                trajectory=trace["trajectory"], final_state=end, checkpoint=state,
                target_reached=reached, baseline=bare_metrics, savings_pct=savings,
                risks=dict(joint=joint, gait=dict(shift_pp=result["shift_pp"], evidence=gate["gait"]),
                           depletion=continuation,
                           battery_depleted=end.battery_Wh <= 1e-8,
                           fatigue_limit_hit=end.fatigue >= config.fatigue_limit-1e-9,
                           simultaneous_depletion_fatigue=reason == "simultaneous"),
                safety=gate, certified=bool(reached and gate["status"] == "pass"))
