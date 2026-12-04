"""Analytic restart tests: artificial rates, not human experiments."""
import sys,unittest
from pathlib import Path
from dataclasses import replace
from math import sin,radians,log
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'q2'))
from test_simulator import config,stub
from simulator import State,Segment,simulate,route_cursor

class RestartTests(unittest.TestCase):
    def run_restart(self,state,**kwargs):
        c=config(route=(Segment(10,30,1),Segment(10,0,1)),battery_enabled=False,initial_battery_Wh=0,
                 max_time_s=1000,dt_s=3,**kwargs.pop('changes',{}))
        return simulate(c,kwargs.pop('energy',stub(electric=0)),lambda *a:{},repeat_route=True,initial_state=state,**kwargs)
    def test_midsegment_target_keeps_global_states(self):
        s=State(100,5,2.5,2.5,.2,0,1234)
        r=self.run_restart(s,target_distance_m=20)
        e=r['final_state'];self.assertEqual(r['stop_reason'],'target_reached')
        self.assertAlmostEqual(e.time_s,115);self.assertAlmostEqual(e.elevation_m,5)
        self.assertAlmostEqual(e.metabolic_J,4234);self.assertEqual(r['trajectory'][0]['start'],s)
    def test_cycle_cursor_and_boundary(self):
        for d,cycle,index,offset in [(10,0,1,0),(20,1,0,0),(45,2,0,5)]:
            self.assertEqual(route_cursor((Segment(10,30,1),Segment(10,0,1)),d),dict(cycle_index=cycle,segment_index=index,segment_offset_m=offset))
        r=self.run_restart(State(100,20,5,5,.2,0,0),target_distance_m=40)
        self.assertAlmostEqual(r['final_state'].elevation_m,10)
        self.assertEqual(r['trajectory'][0]['cycle_index'],1)
    def test_initial_target_and_fatigue(self):
        for f,reason in [(.2,'target_already_reached'),(1,'simultaneous_target_fatigue')]:
            r=self.run_restart(State(100,20,5,5,f,0,0),target_distance_m=20)
            self.assertEqual(r['stop_reason'],reason);self.assertFalse(r['trajectory'])
    def test_fatigue_target_tie(self):
        r=self.run_restart(State(0,0,0,0,0,0,0),target_distance_m=10,changes=dict(accumulation_per_s=.1))
        self.assertEqual(r['stop_reason'],'simultaneous_target_fatigue')
    def test_fatigue_precedes_target(self):
        r=self.run_restart(State(0,0,0,0,.8,0,0),target_distance_m=10,changes=dict(accumulation_per_s=.1))
        self.assertEqual(r['stop_reason'],'fatigue_limit');self.assertAlmostEqual(r['final_state'].distance_m,2)
    def test_residual_rest(self):
        s=State(100,5,2.5,2.5,.8,0,10)
        r=self.run_restart(s,initial_context=dict(mode='rest',mode_remaining_s=2,rest_context=dict(start_time_s=98,planned_duration_s=4)),
                           target_distance_m=6,changes=dict(recovery_per_s=log(2)/2))
        self.assertAlmostEqual(r['final_state'].time_s,103)
        self.assertAlmostEqual(r['final_state'].fatigue,.4)
        self.assertEqual(r['trajectory'][0]['mode'],'rest')
        self.assertEqual(r['trajectory'][0]['start'].distance_m,r['trajectory'][0]['end'].distance_m)
    def test_protection_uses_global_deadline(self):
        r=self.run_restart(State(998,5,2.5,2.5,.2,0,0),target_distance_m=20)
        self.assertEqual(r['stop_reason'],'time_limit');self.assertAlmostEqual(r['final_state'].time_s,1000)
    def test_reject_power_when_off(self):
        with self.assertRaises(ValueError):self.run_restart(State(0,0,0,0,0,0,0),energy=stub(electric=1))
    def test_reject_invalid_context_target_state(self):
        s=State(100,5,2.5,2.5,.2,0,0)
        for kw in [dict(target_distance_m=4),dict(initial_context=dict(mode='bad')),dict(initial_context=dict(mode='rest',mode_remaining_s=-1))]:
            with self.assertRaises(ValueError):self.run_restart(s,**kw)
    def test_actual_depletion_during_rest_captures_residual(self):
        c=config(initial_fatigue=.8,walk_interval_s=2,rest_duration_s=20,recovery_per_s=log(2)/10)
        r=simulate(c,stub(),lambda *a:{},repeat_route=True)
        self.assertEqual(r['resume_context']['mode'],'rest')
        self.assertAlmostEqual(r['resume_context']['mode_remaining_s'],12)
        restart=simulate(replace(c,battery_enabled=False,rest_duration_s=0,max_time_s=50),stub(electric=0),lambda *a:{},
            repeat_route=True,initial_state=r['final_state'],initial_context=r['resume_context'],target_distance_m=3)
        self.assertAlmostEqual(restart['final_state'].time_s,23)
        self.assertAlmostEqual(restart['final_state'].fatigue,.2)

    def test_boundary_checkpoint_pending(self):
        c=config(route=(Segment(10,0,1),),initial_battery_Wh=1,dt_s=3)
        r=simulate(c,stub(),lambda *a:{},repeat_route=True,node_rest_model=lambda *a:2)
        self.assertEqual(r['resume_context']['pending_boundary_index'],0)
        restart=simulate(replace(c,battery_enabled=False,max_time_s=30),stub(electric=0),lambda *a:{},repeat_route=True,
            node_rest_model=lambda *a:2,initial_state=r['final_state'],initial_context=r['resume_context'],target_distance_m=11)
        self.assertEqual(restart['trajectory'][0]['mode'],'rest')
        self.assertAlmostEqual(restart['final_state'].time_s,13)

if __name__=='__main__':unittest.main(verbosity=2)
