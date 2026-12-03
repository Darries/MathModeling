"""Artificial first-limit forecasts; no new physiological assumptions."""
import unittest
from math import log
from simulator import State,Segment,Power,simulate
from threshold_rest import ThresholdRestPolicy
from test_simulator import config
from lookahead_rest import LookaheadRestPolicy


class LookaheadTests(unittest.TestCase):
    def make(self,met=200,electric=0):
        return LookaheadRestPolicy(.65,.4,(0,1),lambda *a:Power(met,0,electric,'in_domain',('stub',)),lambda *a:{},None,None)

    def cfg(self,length=5):return config(route=(Segment(1,0,1),Segment(length,0,1)),initial_battery_Wh=100,accumulation_per_s=.1,recovery_per_s=log(2)/10,max_time_s=100)

    def test_predicts_avoidable_failure_below_trigger(self):
        p=self.make();s=State(1,1,0,0,.6,100,0)
        seconds=p(s,0,self.cfg())
        self.assertAlmostEqual(seconds,log(.6/.4)/(log(2)/10))
        self.assertEqual(p.decisions[-1]['reason'],'predicted_fatigue_before_platform')
        self.assertEqual(p.decisions[-1]['after_rest_forecast']['stop'],'route_completed')
        self.assertEqual(s.fatigue,.6)

    def test_no_unnecessary_rest(self):
        p=self.make();s=State(1,1,0,0,.2,100,0)
        self.assertEqual(p(s,0,self.cfg()),0)
        self.assertEqual(p.decisions[-1]['skip_rest_forecast']['stop'],'route_completed')

    def test_battery_first_does_not_create_rest(self):
        p=self.make(electric=360);s=State(1,1,0,0,.6,.1,0)
        self.assertEqual(p(s,0,self.cfg()),0)
        self.assertEqual(p.decisions[-1]['skip_rest_forecast']['stop'],'battery_depleted')

    def test_post_rest_infeasibility_recorded_without_deeper_rest(self):
        p=self.make();s=State(1,1,0,0,.8,100,0)
        seconds=p(s,0,self.cfg(length=10))
        self.assertAlmostEqual(seconds,10)
        self.assertEqual(p.decisions[-1]['after_rest_forecast']['stop'],'fatigue_limit')

    def test_cross_cycle_next_platform_and_no_side_effect(self):
        p=self.make();s=State(2,6,0,0,.2,100,0)
        out=p.forecast(s,1,self.cfg())
        self.assertEqual(out['next_platform_index'],0)
        self.assertAlmostEqual(out['distance_m'],1)
        self.assertEqual(p.decisions,[])

    def test_actual_simulation_avoids_skipped_rest_failure(self):
        c=self.cfg()
        c=__import__('dataclasses').replace(c,initial_fatigue=.5)
        fn=lambda *a:Power(200,0,0,'in_domain',('stub',))
        old=simulate(c,fn,lambda *a:{},node_rest_model=ThresholdRestPolicy(.65,.4,(0,1),'test'))
        p=self.make()
        new=simulate(c,fn,lambda *a:{},node_rest_model=p)
        self.assertEqual(old['stop_reason'],'fatigue_limit')
        self.assertEqual(new['stop_reason'],'route_completed')
        self.assertAlmostEqual(new['final_state'].fatigue,.9)


if __name__=='__main__':unittest.main()
