"""Artificial analytic checks, no physiological validation."""
import unittest
from math import log
from dataclasses import replace
from simulator import simulate,Segment,Power
from threshold_rest import ThresholdRestPolicy
from test_simulator import config


class PeriodicTests(unittest.TestCase):
    def fn(self,*a):return Power(100,0,360,'in_domain',('stub',))

    def test_cycles_preserve_state_and_height(self):
        c=config(route=(Segment(2,30,1),),initial_battery_Wh=1)
        r=simulate(c,self.fn,lambda *a:{},repeat_route=True)
        self.assertEqual(r['stop_reason'],'battery_depleted')
        self.assertAlmostEqual(r['final_state'].time_s,10)
        self.assertAlmostEqual(r['final_state'].elevation_m,5)
        self.assertAlmostEqual(r['final_state'].distance_m,10)

    def test_rest_recovers_to_resume(self):
        c=config(route=(Segment(1,0,1),),initial_battery_Wh=100,initial_fatigue=.8,recovery_per_s=log(2),max_time_s=2,dt_s=.1)
        policy=ThresholdRestPolicy(.7,.4,(0,),'test')
        r=simulate(c,lambda *a:Power(100,0,0,'in_domain',('stub',)),lambda *a:{},repeat_route=True,node_rest_model=policy)
        self.assertAlmostEqual(r['final_state'].fatigue,.4)
        self.assertAlmostEqual(r['final_state'].distance_m,1)

    def test_trigger_waits_for_platform_and_limit_has_priority(self):
        c=config(route=(Segment(2,0,1),Segment(2,0,1)),initial_battery_Wh=100,accumulation_per_s=.5,recovery_per_s=1)
        fn=lambda *a:Power(200,0,0,'in_domain',('stub',))
        r=simulate(c,fn,lambda *a:{},repeat_route=True,node_rest_model=ThresholdRestPolicy(.7,.4,(0,1),'test'))
        self.assertEqual(r['stop_reason'],'fatigue_limit')
        self.assertEqual(r['final_state'].time_s,2)
        self.assertTrue(all(i['mode']=='walk' for i in r['trajectory']))

    def test_battery_depletes_before_resume(self):
        c=config(route=(Segment(1,0,1),),initial_battery_Wh=.1,initial_fatigue=.8,recovery_per_s=log(2)/100)
        def fn(p,s,d,state,mode,a):return Power(100,0,360 if mode=='rest' else 0,'in_domain',('stub',))
        r=simulate(c,fn,lambda *a:{},repeat_route=True,node_rest_model=ThresholdRestPolicy(.7,.4,(0,),'test'))
        self.assertEqual(r['stop_reason'],'battery_depleted')
        self.assertAlmostEqual(r['final_state'].distance_m,1)
        self.assertGreater(r['final_state'].fatigue,.4)

    def test_invalid_thresholds(self):
        with self.assertRaises(ValueError):ThresholdRestPolicy(.4,.7,(0,),'test')


if __name__=='__main__':unittest.main()
