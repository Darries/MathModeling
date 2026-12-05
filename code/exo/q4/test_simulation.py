"""Regression and acceptance checks for M0."""

from dataclasses import asdict
from pathlib import Path
import json
import subprocess
import sys
import unittest
from unittest.mock import patch

from search_candidates import COMMIT, assemble
from simulation import Candidate, runtime, simulate

ROOT = Path(__file__).resolve().parents[3]
RESULTS = ROOT/"results/exo/q4/EXO-Q4-001_2026-12-04"
CHOICE = Candidate("waist", 1.6875, "P2", .2, .75, 0, 3.)
CASE = "tourist-T0-F0.2"
TARGET = 13487.675063470198


class SimulationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.context = runtime()
        cls.model = cls.context.__enter__()
        cls.addClassCleanup(cls.context.__exit__, None, None, None)

    def run_case(self, candidate=CHOICE, **kwargs):
        return simulate(candidate, CASE, level_W=23, stairs_W=23, model=self.model, **kwargs)

    def test_fixed_route_regression_and_refinement(self):
        fine = self.run_case(target_m=TARGET, dt_s=.25)
        coarse = self.run_case(target_m=TARGET, dt_s=.5)
        historical = json.loads((RESULTS/"candidate-depletion-model-replay.json").read_text(encoding="utf-8"))
        expected = next(row for row in historical["rows"] if row["candidate_id"] == "tourist_primary"
                        and row["case_id"] == CASE and row["dt_s"] == .25 and row["shift_pp"] == 0)
        self.assertEqual(fine["stop_reason"], "target_reached")
        self.assertTrue(fine["target_reached"])
        self.assertEqual(fine["safety"]["joint"], "pending")
        self.assertEqual(fine["final_state"], fine["trajectory"][-1]["end"])
        self.assertAlmostEqual(fine["savings_pct"], expected["saving_pct"], places=9)
        self.assertAlmostEqual(fine["metrics"]["remaining_Wh"], expected["arrival_battery_Wh"], places=7)
        self.assertLess(abs(fine["savings_pct"]-coarse["savings_pct"]), .01)
        self.assertLess(abs(fine["metrics"]["remaining_Wh"]-coarse["metrics"]["remaining_Wh"]), .05)

    def test_endurance_matches_direct_q2_and_restarts(self):
        result = self.run_case(mode="maximum_endurance")
        case, policy = assemble(self.model.route.load_case(CASE), CHOICE, self.model.route.load_case)
        case["assistance_mechanical_W"].update(level=23, stairs=23)
        reference = self.model.route.simulate_route(case, dt_s=.5, assistance_policy=policy)
        self.assertEqual(result["trajectory"], reference["trajectory"])
        self.assertEqual(result["stop_reason"], "battery_depleted")
        self.assertAlmostEqual(result["metrics"]["remaining_Wh"], 0.)
        self.assertTrue(result["risks"]["depletion"]["reached_platform"])
        self.assertIsNone(result["savings_pct"])

    def test_capacities_and_unfinished_route(self):
        low = self.run_case(Candidate("waist", 1, "P2"), target_m=TARGET)
        self.assertEqual(low["nominal_capacity_Wh"], 180)
        self.assertFalse(low["target_reached"])
        self.assertIsNone(low["savings_pct"])
        high = self.run_case(Candidate("waist", 4, "P2"), target_m=500.)
        self.assertEqual(high["nominal_capacity_Wh"], 720)
        self.assertGreaterEqual(high["metrics"]["remaining_Wh"], 0)
        metrics = high["metrics"]
        self.assertAlmostEqual(metrics["electricity_used_Wh"], 720-metrics["remaining_Wh"], places=9)
        self.assertEqual(metrics["time_min"], metrics["time_s"]/60)

    def test_repeat_and_joint_rejection(self):
        first = self.run_case(target_m=500., export_joint_context=True)
        self.assertEqual(first, self.run_case(target_m=500., export_joint_context=True))
        name = "left_knee_sagittal"
        time = first["metrics"]["time_s"]
        metadata = dict(joint="knee", side="left", plane="sagittal", units="N m",
                        positive_direction="fixture")
        datum = dict(time_s=[0., time], demand_Nm=[121., 121.], assist_Nm=[0., 0.],
                     metadata=metadata, assist_metadata=metadata, max_gap_s=time,
                     evidence_kind="approved_scenario", source_id="m0_software_fixture")
        digest = first["risks"]["joint"]["evidence_context_sha256"]
        key = (str(CHOICE), CASE, 0, .5, digest)
        with patch.dict(self.model.joint.evidence, {key: {name: datum}}):
            rejected = self.run_case(target_m=500.)
            changed = self.run_case(target_m=500., person={"body_mass_kg": 66.})
            shorter = self.run_case(target_m=499.)
        self.assertEqual(changed["safety"]["joint"], "pending")
        self.assertEqual(shorter["safety"]["joint"], "pending")
        self.assertEqual(rejected["status"], "joint_constraint_violation")
        self.assertEqual(rejected["stop_reason"], "target_reached")
        self.assertFalse(rejected["certified"])

    def test_numerical_failure_is_not_feasible(self):
        with patch.object(self.model.engine, "simulate", side_effect=FloatingPointError("fixture")):
            result = self.run_case(target_m=500.)
        self.assertEqual(result["stop_reason"], "numerical_error")
        self.assertFalse(result["certified"])

    def test_literature_stress_does_not_reject_or_certify(self):
        with patch.object(self.model.joint, "literature_constraint", True):
            result = self.run_case(target_m=1., export_joint_context=True)
            self.assertEqual(result["safety"]["joint_literature_stress"], "fail")
            self.assertEqual(result["safety"]["joint"], "pending")
            self.assertEqual(result["status"], "evaluated")
            self.assertFalse(result["certified"])
            duration = result["metrics"]["time_s"]
            meta = dict(joint="knee", side="left", plane="sagittal", units="N m",
                        positive_direction="fixture")
            datum = dict(time_s=[0., duration], demand_Nm=[121., 121.], assist_Nm=[1., 1.],
                         metadata=meta, assist_metadata=meta, max_gap_s=duration,
                         evidence_kind="approved_scenario", source_id="m0_software_fixture")
            digest = result["risks"]["joint"]["evidence_context_sha256"]
            evidence_key = (str(CHOICE), CASE, 0, .5, digest)
            with patch.dict(self.model.joint.evidence, {evidence_key: {"left_knee_sagittal": datum}}):
                at_limit = self.run_case(target_m=1.)
                self.assertEqual(at_limit["safety"]["joint_checks"]["left_knee_sagittal"], "pass")
                self.assertEqual(at_limit["safety"]["joint"], "pending")
                datum["assist_Nm"] = [0., 0.]
                self.assertEqual(self.run_case(target_m=1.)["safety"]["joint"], "fail")

    def test_fatigue_limit_and_custom_case(self):
        case = self.model.route.load_case(CASE)
        case["config"]["initial_fatigue"] = .999
        result = simulate(CHOICE, case, target_m=500., person={"body_mass_kg": 66.},
                          terrain=case["config"]["route"], model=self.model)
        self.assertEqual(result["stop_reason"], "fatigue_limit")
        self.assertFalse(result["target_reached"])
        self.assertIsNone(result["savings_pct"])
        self.assertAlmostEqual(result["metrics"]["fatigue"], 1.)


def benchmark(output):
    rows = []
    with runtime() as model:
        for dt in (.5, .25):
            for mode in ("fixed_route", "maximum_endurance"):
                run = simulate(CHOICE, CASE, mode=mode, model=model, dt_s=dt, level_W=23, stairs_W=23,
                               target_m=TARGET if mode == "fixed_route" else None)
                rows.append({key: run[key] for key in ("mode", "dt_s", "stop_reason", "metrics", "savings_pct",
                                                       "nominal_capacity_Wh", "safety", "provenance")})
                continuation = run["risks"]["depletion"]
                rows[-1]["depletion_summary"] = continuation["summary"] if continuation else None
    with output.open("x", encoding="utf-8") as file:
        json.dump(dict(case_id=CASE, candidate=asdict(CHOICE), target_m=TARGET,
                       level_W=23, stairs_W=23, runs=rows), file, indent=2, allow_nan=False)


def legacy_tests():
    with runtime() as model:
        exo = Path(model.engine.__file__).parents[1]
        fixture = "results/exo/q1/EXO-Q1-001_2026-12-02/revision-03/baseline.csv"
        target = exo.parents[1]/fixture
        target.parent.mkdir(parents=True)
        target.write_bytes(subprocess.check_output(["git", "show", f"{COMMIT}:{fixture}"], cwd=ROOT))
        for path in (exo/"q1", exo/"q2", exo/"q3/depletion", exo/"q3/joint", ROOT/"code/exo/q3/gait"):
            print(path.name, flush=True)
            subprocess.run([sys.executable, "-B", "-m", "unittest", "discover", "-s", str(path),
                            "-p", "test_*.py"], check=True, cwd=ROOT)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--benchmark":
        benchmark(Path(sys.argv[2]))
    elif sys.argv[1:] == ["--legacy-tests"]:
        legacy_tests()
    else:
        unittest.main()
