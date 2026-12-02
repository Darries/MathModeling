"""Wearing regression checks, with explicit synthetic fixtures."""
import csv
from pathlib import Path
import unittest
from energy_model import energy_model
from test_energy_model import evaluate


def fixture(mode="active"):
    return dict(person=dict(body_mass_kg=70, carried_load_kg=0),
                terrain_segment=dict(kind="stairs", riser_m=.156, tread_m=.2),
                speed=dict(value_m_s=.25, convention="path"),
                device=dict(mode=mode, body_mass_kg=4.5, battery_mass_kg=2,
                            mass_distribution_kg=dict(waist=4, thigh=2.5, shank=0, foot=0),
                            power_state="on", auxiliary_W=5, electromechanical_efficiency=.6),
                assist=dict(mechanical_W=20 if mode == "active" else 0, mapping_efficiency=.41),
                fatigue=dict(feedback="none", state=0))


class WearingChecks(unittest.TestCase):
    def test_three_states_independent_values(self):
        # At the middle anchor q=8. Added carriage is 6.5*8 W, distal is 2.5*2.3 W.
        off = energy_model(**fixture("unpowered"))
        on = energy_model(**fixture())
        self.assertAlmostEqual(off.P_met_W, 701.75)
        self.assertAlmostEqual(on.P_met_W, 701.75-20/.41)
        self.assertAlmostEqual(on.P_electric_W, 20/.6+5)
        self.assertEqual(off.P_electric_W, 5)
        self.assertEqual(on.domain_status, "assumption_based")

    def test_no_device_regression_all_original_cases(self):
        repo = Path(__file__).resolve().parents[3]
        table = repo / "results/exo/q1/EXO-Q1-001_2026-12-02/revision-03/baseline.csv"
        with table.open(encoding="utf-8") as stream:
            for row in csv.DictReader(stream):
                body, load = (65,2) if row["person"] == "tourist" else (75,18)
                terrain = (dict(kind="ramp", slope_deg=float(row["slope_deg"]), terrain_factor=1)
                           if row["kind"] == "ramp" else
                           dict(kind="stairs", riser_m=.18, tread_m=.3))
                self.assertEqual(evaluate(terrain, body, load, float(row["speed_m_s"])).P_met_W,
                                 float(row["P_met_W"]))

    def test_zero_device_and_assistance_limit(self):
        config = fixture("unpowered")
        config["device"].update(body_mass_kg=0, battery_mass_kg=0,
                               mass_distribution_kg=dict(waist=0, thigh=0, shank=0, foot=0))
        self.assertAlmostEqual(energy_model(**config).P_met_W, 84+70*8)

    def test_position_correction_is_incremental(self):
        config = fixture("unpowered")
        initial = energy_model(**config)
        config["device"]["mass_distribution_kg"].update(waist=3, foot=1)
        self.assertAlmostEqual(energy_model(**config).P_met_W-initial.P_met_W, 11.5)

    def test_two_efficiencies_and_auxiliary_are_separate(self):
        config = fixture()
        original = energy_model(**config)
        config["device"]["electromechanical_efficiency"] = .7
        changed = energy_model(**config)
        self.assertEqual(original.P_met_W, changed.P_met_W)
        self.assertLess(changed.P_electric_W, original.P_electric_W)
        config["assist"]["mapping_efficiency"] = .5
        changed_mapping = energy_model(**config)
        self.assertEqual(changed.P_electric_W, changed_mapping.P_electric_W)
        self.assertGreater(changed_mapping.P_met_W, changed.P_met_W)

    def test_zero_torque_and_power_state(self):
        config = fixture()
        config["assist"]["mechanical_W"] = 0
        off = fixture("unpowered")
        self.assertEqual(energy_model(**config).P_met_W, energy_model(**off).P_met_W)
        off["device"]["power_state"] = "off"
        del off["device"]["auxiliary_W"]
        self.assertEqual(energy_model(**off).P_electric_W, 0)
        self.assertEqual(energy_model(**off).P_met_W, energy_model(**config).P_met_W)

    def test_missing_or_inconsistent_wearing_parameters(self):
        for field in ("mass_distribution_kg", "body_mass_kg", "battery_mass_kg",
                      "power_state", "auxiliary_W", "electromechanical_efficiency"):
            config = fixture()
            del config["device"][field]
            with self.assertRaises(ValueError, msg=field):
                energy_model(**config)
        config = fixture()
        config["device"]["mass_distribution_kg"]["waist"] = 5
        with self.assertRaises(ValueError):
            energy_model(**config)

    def test_scope_rejection(self):
        for field, value in (("electromechanical_efficiency", 0),
                             ("electromechanical_efficiency", 1.1),
                             ("power_state", "off"), ("auxiliary_W", -1)):
            config = fixture()
            config["device"][field] = value
            with self.assertRaises(ValueError):
                energy_model(**config)
        for mapping in (0, -1, float("nan")):
            config = fixture()
            config["assist"]["mapping_efficiency"] = mapping
            with self.assertRaises(ValueError):
                energy_model(**config)

    def test_no_clamping_of_impossible_metabolic_result(self):
        config = fixture()
        config["assist"]["mechanical_W"] = 1000
        result = energy_model(**config)
        self.assertIsNone(result.P_met_W)
        self.assertEqual(result.domain_status, "unsupported")
        self.assertGreater(result.P_electric_W, 0)

    def test_stair_out_of_range_keeps_device_power(self):
        config = fixture()
        config["speed"]["value_m_s"] = 1
        result = energy_model(**config)
        self.assertIsNone(result.P_met_W)
        self.assertEqual(result.P_assist_W, 20)
        self.assertAlmostEqual(result.P_electric_W, 20/.6+5)


if __name__ == "__main__":
    unittest.main(verbosity=2)
