"""Artificial adapter tests; no physiological coefficient is set."""
import unittest
from dataclasses import replace
from simulator import Power,State,simulate
from test_simulator import config
from fatigue_feedback import with_fatigue_feedback,reference_resting_power,decompose_baseline


class FeedbackTests(unittest.TestCase):
    def test_problem_reference_decomposition(self):
        rest=reference_resting_power({'body_mass_kg':65})
        self.assertEqual(rest,78)
        self.assertEqual(decompose_baseline(392.29788609781,rest),(78,314.29788609781))
        with self.assertRaises(ValueError):decompose_baseline(70,rest)
    def test_power_split_and_rest(self):
        fn=with_fatigue_feedback(lambda *a:Power(300,60,100,'in_domain',('stub',)),
                                100,lambda f:1+f,'test_gain')
        state=State(0,0,0,0,.5,10,0)
        p=fn({},None,{},state,'walk',{})
        self.assertEqual(p.P_met_W,400)
        self.assertEqual((p.P_assist_W,p.P_electric_W),(60,100))
        self.assertEqual(fn({},None,{},replace(state,fatigue=0),'walk',{}).P_met_W,300)
        self.assertEqual(fn({},None,{},state,'rest',{}).P_met_W,300)

    def test_actual_power_drives_growth(self):
        fn=with_fatigue_feedback(lambda *a:Power(200,0,0,'in_domain',('stub',)),
                                100,lambda f:1+f,'test_gain')
        r=simulate(config(initial_fatigue=.5,accumulation_per_s=.1,
                          dt_s=1,max_time_s=1),fn,lambda *a:{})
        # Corrected net power 150 W; F increases .15, not baseline .10.
        self.assertAlmostEqual(r['final_state'].fatigue,.65)

    def test_reject_bad_gain(self):
        baseline=lambda *a:Power(200,0,0,'in_domain',('stub',))
        with self.assertRaises(ValueError):
            with_fatigue_feedback(baseline,100,lambda f:2,'stub')
        fn=with_fatigue_feedback(baseline,100,lambda f:1 if f==0 else float('nan'),'stub')
        with self.assertRaises(ValueError):
            fn({},None,{},State(0,0,0,0,.5,1,0),'walk',{})
