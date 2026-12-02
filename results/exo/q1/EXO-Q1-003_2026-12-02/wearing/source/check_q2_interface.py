"""Check B's callback shape using source code already reviewed locally.

This checks software consistency only. No route endurance is calculated.
"""
from dataclasses import asdict
import importlib.util
from pathlib import Path
import sys
from energy_model import energy_model, MODEL_VERSION


def load_q2():
    path = Path(__file__).resolve().parents[1] / "q2" / "simulator.py"
    spec = importlib.util.spec_from_file_location("q2_reviewed", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def check_interface():
    q2 = load_q2()

    def callback(person, segment, device, state, mode, assist):
        if mode != "walk":
            raise ValueError("Rest-mode mapping remains outside this approved module")
        p = energy_model(person, dict(kind="ramp", slope_deg=segment.slope_deg,
                                     terrain_factor=1.0),
                         dict(value_m_s=segment.speed_m_s, convention="path"),
                         device, assist, dict(feedback="none", state=state.fatigue))
        if p.domain_status == "unsupported":
            raise ValueError("Unsupported baseline output")
        return q2.Power(p.P_met_W, p.P_assist_W, p.P_electric_W,
                        p.domain_status, p.source_ids)

    person = dict(body_mass_kg=65, carried_load_kg=2)
    segment = q2.Segment(10, 5, 1)
    device, assist = dict(mode="none"), dict(mechanical_W=0)
    state = q2.State(0, 0, 0, 0, 0, 0, 0)
    direct = energy_model(person, dict(kind="ramp", slope_deg=5, terrain_factor=1),
                          dict(value_m_s=1, convention="path"), device, assist,
                          dict(feedback="none", state=0))
    via_callback = callback(person, segment, device, state, "walk", assist)
    assert direct.P_met_W == via_callback.P_met_W
    # All rate settings below are software fixtures, not physiological parameters.
    config = q2.Config((segment,), person, device, 0, 1, 0, False,
                       78, 1, 0, 0, 10, 0, 1, 1, 1e-8)
    try:
        q2.simulate(config, callback, lambda *args: assist)
    except ValueError as error:
        if str(error) != "Invalid or unsupported energy output":
            raise
    else:
        raise AssertionError("Q2 must retain its rejection of extrapolated outputs")
    return dict(model_version=MODEL_VERSION, direct=asdict(direct),
                callback=asdict(via_callback), identical=True,
                q2_rejects_extrapolation=True,
                status="callback checked; joint team acceptance pending",
                simulation_scope="rejection fixture only; no endurance result")


if __name__ == "__main__":
    import json
    print(json.dumps(check_interface(), ensure_ascii=False, indent=2))
