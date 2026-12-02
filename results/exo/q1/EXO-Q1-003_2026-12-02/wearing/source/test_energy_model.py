"""Deterministic arithmetic, geometry and rejection checks, not physiology tests."""
import unittest
from math import atan, degrees, hypot, nan
from energy_model import energy_model, stair_net_power, STAIR_W, STAIR_Q


def evaluate(terrain, body=65, load=2, speed=1.0, **overrides):
    config = dict(person=dict(body_mass_kg=body, carried_load_kg=load),
                  terrain_segment=terrain, speed=dict(value_m_s=speed, convention="path"),
                  device=dict(mode="none"), assist=dict(mechanical_W=0),
                  fatigue=dict(feedback="none", state=0))
    config.update(overrides)
    return energy_model(**config)


RAMP = dict(kind="ramp", slope_deg=5, terrain_factor=1)


class EnergyChecks(unittest.TestCase):
    def test_percent_grade_and_shared_case(self):
        # Independent fixed-value regression catches angle/percent errors.
        p = evaluate(RAMP)
        self.assertAlmostEqual(p.P_met_W, 403.2877798736173, places=9)
        self.assertEqual(p.domain_status, "extrapolation")
        self.assertEqual((p.P_assist_W, p.P_electric_W), (0, 0))

    def test_source_anchors_and_midpoints(self):
        for w, expected in zip(STAIR_W, (6.7, 8.0, 10.764)):
            self.assertAlmostEqual(stair_net_power(w), expected, places=12)
        for i in (0, 1):
            self.assertAlmostEqual(stair_net_power((STAIR_W[i] + STAIR_W[i+1])/2),
                                   (STAIR_Q[i] + STAIR_Q[i+1])/2, places=12)

    def test_stair_no_double_count_and_mass_scaling(self):
        terrain = dict(kind="stairs", riser_m=.156, tread_m=.2)
        bare = evaluate(terrain, body=70, load=0, speed=.25)
        loaded = evaluate(terrain, body=70, load=18, speed=.25)
        self.assertAlmostEqual(bare.P_met_W, 84 + 70 * 8)
        self.assertAlmostEqual(loaded.P_met_W-bare.P_met_W, 18 * 8)
        self.assertEqual(bare.domain_status, "assumption_based")

    def test_geometry_and_vertical_equivalence(self):
        a = evaluate(dict(kind="stairs", riser_m=.156, tread_m=.2), speed=.25)
        h, d = .18, .30
        speed = STAIR_W[1] * hypot(h, d) / h
        b = evaluate(dict(kind="stairs", riser_m=h, tread_m=d,
                          slope_deg=degrees(atan(h/d)), risers_per_s=speed/hypot(h,d)),
                     speed=speed)
        self.assertAlmostEqual(a.P_met_W, b.P_met_W, places=10)

    def test_stair_range_rejection(self):
        for speed in (.05, 1):
            p = evaluate(dict(kind="stairs", riser_m=.18, tread_m=.3), speed=speed)
            self.assertIsNone(p.P_met_W)
            self.assertEqual(p.domain_status, "unsupported")

    def test_reference_geometry_endpoints(self):
        for speed, q in ((.20, 6.7), (.36, 10.764)):
            p = evaluate(dict(kind="stairs", riser_m=.156, tread_m=.2),
                         body=70, load=0, speed=speed)
            self.assertEqual(p.domain_status, "assumption_based")
            self.assertAlmostEqual(p.P_met_W, 84 + 70*q)
        with self.assertRaises(ValueError):
            stair_net_power(STAIR_W[0]-1e-8)

    def test_geometry_conflict(self):
        for extra in (dict(slope_deg=5), dict(risers_per_s=1)):
            with self.assertRaises(ValueError):
                evaluate(dict(kind="stairs", riser_m=.18, tread_m=.3, **extra), speed=.3)

    def test_domain_flags(self):
        self.assertEqual(evaluate(RAMP, body=75, load=18).domain_status, "in_domain")
        self.assertEqual(evaluate(dict(RAMP, slope_deg=30), load=18).domain_status,
                         "extrapolation")

    def test_invalid_inputs(self):
        for change in (dict(body=0), dict(load=-1), dict(speed=0), dict(speed=nan),
                       dict(body=True)):
            with self.assertRaises(ValueError):
                evaluate(RAMP, **change)
        with self.assertRaisesRegex(ValueError, "Missing field"):
            evaluate(RAMP, person=dict(body_mass_kg=65))
        for terrain in (dict(RAMP, slope_deg=90), dict(RAMP, slope_deg=-5),
                        dict(kind="stairs", riser_m=0, tread_m=.3)):
            with self.assertRaises(ValueError):
                evaluate(terrain)

    def test_scope_and_fatigue_invariance(self):
        for change in (dict(device=dict(mode="unpowered")),
                       dict(assist=dict(mechanical_W=1)),
                       dict(fatigue=dict(feedback="linear", state=.5)),
                       dict(speed=dict(value_m_s=1, convention="horizontal"))):
            with self.assertRaises(ValueError):
                evaluate(RAMP, **change)
        self.assertEqual(evaluate(RAMP).P_met_W,
                         evaluate(RAMP, fatigue=dict(feedback="none", state=.5)).P_met_W)

    def test_unit_energy_identity(self):
        power = evaluate(RAMP).P_met_W
        seconds = 3600
        self.assertAlmostEqual(power*seconds/3600, power)
        self.assertAlmostEqual((power*seconds/4184)*4184, power*seconds)

    def test_ramp_trends(self):
        p = evaluate(RAMP).P_met_W
        self.assertGreater(evaluate(dict(RAMP, slope_deg=10)).P_met_W, p)
        self.assertGreater(evaluate(RAMP, load=18).P_met_W, p)
        self.assertGreater(evaluate(RAMP, speed=1.4).P_met_W, p)


if __name__ == "__main__":
    unittest.main(verbosity=2)
