"""Artificial forecasts: fixed duration never silently extends or targets F."""
import unittest
from dataclasses import replace
from test_simulator import config
from math import log
from simulator import State,Power,Segment,simulate
from fixed_duration_rest import FixedDurationRestPolicy


class FixedDurationTests(unittest.TestCase):
    def cfg(self,length=5):
        return config(route=(Segment(1,0,1),Segment(length,0,1)),device={'auxiliary_W':5},initial_battery_Wh=100,accumulation_per_s=.1,recovery_per_s=log(2)/10,max_time_s=100)
    def policy(self,met=200,electric=0):
        return FixedDurationRestPolicy(.8,10,(0,1),lambda *a:Power(met,0,electric,'in_domain',('stub',)),lambda *a:{},None,None)
    def test_threshold_duration_and_no_target(self):
        p=self.policy();s=State(1,1,0,0,.9,100,0)
        self.assertEqual(p(s,0,self.cfg()),10)
        self.assertEqual(p.decisions[-1]['reason'],'fatigue_threshold')
        self.assertEqual(s.fatigue,.9)
    def test_early_forecast_trigger(self):
        p=self.policy();self.assertEqual(p(State(1,1,0,0,.6,100,0),0,self.cfg()),10)
        self.assertEqual(p.decisions[-1]['reason'],'predicted_fatigue_before_platform')
    def test_unneeded_rest_skipped(self):
        p=self.policy();self.assertEqual(p(State(1,1,0,0,.2,100,0),0,self.cfg()),0)
    def test_insufficient_recovery_no_extension(self):
        p=self.policy();self.assertEqual(p(State(1,1,0,0,.9,100,0),0,self.cfg(10)),10)
        self.assertEqual(p.decisions[-1]['after_rest_forecast']['stop'],'fatigue_limit')
    def test_real_battery_stop_during_fixed_rest(self):
        p=self.policy();c=replace(self.cfg(),initial_fatigue=.8,initial_battery_Wh=.005)
        fn=lambda person,seg,dev,state,mode,assist:Power(100 if mode=='rest' else 200,0,5 if mode=='rest' else 0,'in_domain',('stub',))
        p.energy_model=fn
        r=simulate(c,fn,lambda *a:{},node_rest_model=p)
        self.assertEqual(r['stop_reason'],'battery_depleted')
        self.assertAlmostEqual(r['final_state'].time_s,4.6)
        self.assertAlmostEqual(r['final_state'].distance_m,1)


if __name__=='__main__':unittest.main()
