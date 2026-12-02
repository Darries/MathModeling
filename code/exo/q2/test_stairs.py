"""Stair geometry and interface tests, not stair metabolic validation."""
import unittest
from math import hypot, sin, radians
from simulator import StairSegment,Segment,Power,simulate
from test_simulator import config


def artificial_power(person,segment,device,state,mode,assist):
    return Power(100,0,360 if mode=='walk' else 0,'in_domain',('stair_test_stub',))


class StairTests(unittest.TestCase):
    def run_case(self,route,**kwargs):
        return simulate(config(route=route,initial_battery_Wh=100,**kwargs),
                        artificial_power,lambda *a:{})

    def test_geometry(self):
        seg=StairSegment(.15,.30,100,1,1,1)
        self.assertAlmostEqual(seg.length_m,100*hypot(.15,.30))
        r=self.run_case((seg,))
        self.assertEqual(r['stop_reason'],'route_completed')
        self.assertAlmostEqual(r['final_state'].time_s,100)
        self.assertAlmostEqual(r['final_state'].elevation_m,15)

    def test_two_stairs_per_footfall(self):
        seg=StairSegment(.15,.30,100,1,2,1)
        r=self.run_case((seg,))
        self.assertAlmostEqual(r['final_state'].time_s,50)
        self.assertAlmostEqual(r['final_state'].elevation_m,15)

    def test_mixed_route(self):
        route=(Segment(200,5,1),StairSegment(.15,.30,100,1,1,1),
               Segment(200,15,1),StairSegment(.15,.30,100,1,1,1))
        r=self.run_case(route)
        end=r['final_state']
        self.assertEqual(r['stop_reason'],'route_completed')
        self.assertAlmostEqual(end.time_s,600)
        self.assertAlmostEqual(end.distance_m,400+200*hypot(.15,.30))
        self.assertAlmostEqual(end.elevation_m,200*(sin(radians(5))+sin(radians(15)))+30)

    def test_up_and_down(self):
        r=self.run_case((StairSegment(.15,.30,100,1,1,1),StairSegment(.15,.30,100,1,1,-1)))
        self.assertAlmostEqual(r['final_state'].elevation_m,0)
        self.assertAlmostEqual(r['final_state'].ascent_m,15)

    def test_stop_between_risers(self):
        seg=StairSegment(.15,.30,100,1,1,1)
        r=simulate(config(route=(seg,),initial_battery_Wh=.125),artificial_power,lambda *a:{})
        self.assertEqual(r['stop_reason'],'battery_depleted')
        self.assertAlmostEqual(r['final_state'].time_s,1.25)
        self.assertAlmostEqual(r['final_state'].elevation_m,.1875)

    def test_rest_on_stairs(self):
        r=self.run_case((StairSegment(.15,.30,10,1,1,1),),walk_interval_s=2,rest_duration_s=1)
        self.assertAlmostEqual(r['final_state'].time_s,14)
        self.assertAlmostEqual(r['final_state'].elevation_m,1.5)
        for interval in r['trajectory']:
            if interval['mode']=='rest':
                self.assertEqual(interval['start'].distance_m,interval['end'].distance_m)

    def test_invalid_stairs(self):
        for args in [(0,.3,10,1,1,1),(.15,.3,10,0,1,1),(.15,.3,10,1,3,1),
                     (.15,.3,10.5,1,1,1),(.15,.3,10,1,1,0),(.15,float('nan'),10,1,1,1)]:
            with self.assertRaises(ValueError):StairSegment(*args)

    def test_callback_receives_stair_inputs(self):
        seen=[]
        def fn(person,seg,device,state,mode,assist):
            seen.append((seg.kind,seg.riser_m,seg.cadence_footfalls_s))
            return artificial_power(person,seg,device,state,mode,assist)
        seg=StairSegment(.15,.30,10,1,1,1)
        simulate(config(route=(seg,),initial_battery_Wh=100),fn,lambda *a:{})
        self.assertTrue(seen and all(v==('stairs',.15,1) for v in seen))
