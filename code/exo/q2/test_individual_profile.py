"""Interface/analytic checks with artificial powers, not human validation."""
import unittest
from dataclasses import replace
from math import log
from individual_profile import IndividualProfile,configure_individual
from simulator import Config,Segment,Power,simulate


class IndividualTests(unittest.TestCase):
    def base(self):
        return Config((Segment(10000,9,1),),{}, {},0,1,100,True,
                      100,100,.01,log(2)/60,10000,0,.5,10000,1e-8)

    def test_reference_and_no_mutation(self):
        b=self.base();p=IndividualProfile(0,1,60)
        self.assertEqual(configure_individual(b,p,reference_accumulation_per_s=.01),b)
        c=configure_individual(b,IndividualProfile(.2,2,120),reference_accumulation_per_s=.01)
        self.assertEqual(b.initial_fatigue,0)
        self.assertEqual(c.route,b.route)
        self.assertEqual(c.initial_battery_Wh,b.initial_battery_Wh)
        self.assertEqual(configure_individual(c,IndividualProfile(.2,2,120),reference_accumulation_per_s=.01),c)

    def test_capacity_and_initial_state_event(self):
        # Constant net power 100 W yields Fdot=.01/C and no battery depletion.
        fn=lambda *a:Power(200,0,0,'in_domain',('artificial-test',))
        for f,c,expected in [(0,1,100),(0,2,200),(.2,1,80)]:
            cfg=configure_individual(self.base(),IndividualProfile(f,c,60),reference_accumulation_per_s=.01)
            r=simulate(cfg,fn,lambda *a:{})
            self.assertEqual(r['stop_reason'],'fatigue_limit')
            self.assertAlmostEqual(r['final_state'].time_s,expected)

    def test_half_time_in_rest(self):
        b=replace(self.base(),initial_fatigue=.5,walk_interval_s=1,rest_duration_s=120,max_time_s=121)
        fn=lambda *a:Power(100,0,0,'in_domain',('artificial-test',))
        for half,expected in [(60,.125),(120,.25)]:
            c=configure_individual(b,IndividualProfile(.5,1,half),reference_accumulation_per_s=.01)
            r=simulate(c,fn,lambda *a:{})
            self.assertAlmostEqual(r['final_state'].fatigue,expected)

    def test_reject_invalid_profile(self):
        for args in [(-1,1,60),(0,0,60),(0,1,0),(float('nan'),1,60),(0,True,60)]:
            with self.assertRaises(ValueError):IndividualProfile(*args)


if __name__=='__main__':unittest.main()
