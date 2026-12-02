"""Analytic software tests only; artificial power is not physiological evidence."""
import unittest
from dataclasses import replace
from math import exp, log, sin, radians
from simulator import Config, Segment, Power, simulate


def config(**changes):
    c = Config((Segment(100000, 5, 1),), {'mass_kg': 65}, {'mass_kg': 6.5},
               0, 1, 1, True, 100, 100, 0, 0,
               100000, 0, 7, 100000, 1e-8)
    return replace(c, **changes)


def stub(met=200, electric=360):
    return lambda *args: Power(met, 0, electric, 'in_domain', ('test_stub',))


class Tests(unittest.TestCase):
    def run_case(self, c, fn=None):
        return simulate(c, fn or stub(), lambda *args: {})

    def test_battery_analytic(self):
        r = self.run_case(config())
        self.assertEqual(r['stop_reason'], 'battery_depleted')
        self.assertAlmostEqual(r['final_state'].time_s, 10)
        self.assertAlmostEqual(r['final_state'].elevation_m, 10*sin(radians(5)))

    def test_fatigue_and_tie(self):
        for k, expected in [(.2, 'fatigue_limit'), (.1, 'simultaneous')]:
            r = self.run_case(config(accumulation_per_s=k))
            self.assertEqual(r['stop_reason'], expected)
            self.assertAlmostEqual(r['final_state'].time_s, 1/k)

    def test_initial_events(self):
        for e, f, expected in [(0, 0, 'battery_depleted'), (1, 1, 'fatigue_limit'),
                               (0, 1, 'simultaneous')]:
            r = self.run_case(config(initial_battery_Wh=e, initial_fatigue=f))
            self.assertEqual(r['stop_reason'], expected)
            self.assertEqual(r['final_state'].time_s, 0)

    def test_rest_decay_and_no_motion(self):
        c = config(initial_battery_Wh=100, initial_fatigue=.5,
                   recovery_per_s=log(2)/2, walk_interval_s=2,
                   rest_duration_s=2, max_time_s=4)
        r = self.run_case(c, stub(electric=0))
        self.assertEqual(r['stop_reason'], 'time_limit')
        self.assertAlmostEqual(r['final_state'].fatigue, .25)
        self.assertAlmostEqual(r['final_state'].distance_m, 2)

    def test_route_boundary_and_descent(self):
        r = self.run_case(config(route=(Segment(2, 30, 1), Segment(2, -30, 1))),
                          stub(electric=0))
        self.assertEqual(r['stop_reason'], 'route_completed')
        self.assertAlmostEqual(r['final_state'].elevation_m, 0)
        self.assertAlmostEqual(r['final_state'].ascent_m, 1)

    def test_disabled_battery(self):
        r = self.run_case(config(battery_enabled=False, initial_battery_Wh=0,
                               max_time_s=2), stub(electric=0))
        self.assertEqual(r['stop_reason'], 'time_limit')
        with self.assertRaises(ValueError):
            self.run_case(config(battery_enabled=False))

    def test_invalid_inputs(self):
        for change in [dict(dt_s=0), dict(reference_net_metabolic_W=0),
                       dict(initial_fatigue=float('nan')), dict(route=())]:
            with self.assertRaises(ValueError): self.run_case(config(**change))
        for p in [Power(-1, 0, 0, 'in_domain', ('stub',)),
                  Power(100, 0, 0, 'out_of_domain', ('stub',))]:
            with self.assertRaises(ValueError): self.run_case(config(), lambda *a: p)

    def test_feedback_convergence(self):
        # Artificial dF/dt=.1(1+F), exact F=exp(.1t)-1, not a human model.
        fn = lambda person, seg, dev, s, mode, assist: Power(
            100+100*(1+s.fatigue), 0, 0, 'in_domain', ('test_stub',))
        errors = []
        for dt in [.2, .1, .05]:
            r = self.run_case(config(accumulation_per_s=.1, dt_s=dt,
                                    max_time_s=2), fn)
            errors.append(abs(r['final_state'].fatigue-(exp(.2)-1)))
        self.assertTrue(errors[2] < errors[1] < errors[0])
        self.assertLess(errors[2], .001)


if __name__ == '__main__': unittest.main(verbosity=2)
