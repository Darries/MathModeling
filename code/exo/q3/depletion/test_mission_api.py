import unittest,math
from mission_api import classify_first_limit,task_distance,interpolate_walk

class MissionTests(unittest.TestCase):
    def test_first_limit_and_tie(self):
        self.assertEqual(classify_first_limit(100,120,'battery_depleted'),'target_before_limit')
        self.assertEqual(classify_first_limit(100,80,'battery_depleted'),'battery_before_target')
        self.assertEqual(classify_first_limit(100,100,'battery_depleted',target_time_s=10,limit_time_s=10),'target_at_battery_limit')
        self.assertEqual(classify_first_limit(100,100,'simultaneous',target_time_s=10,limit_time_s=10),'target_at_both_limits')
    def test_flat_segment_does_not_turn_earlier_arrival_into_depletion(self):
        self.assertEqual(classify_first_limit(100,100,'battery_depleted',target_time_s=10,limit_time_s=20),'target_before_limit')
        with self.assertRaises(ValueError):classify_first_limit(100,100,'battery_depleted')
    def test_competing_fatigue_and_censoring(self):
        self.assertEqual(classify_first_limit(100,80,'fatigue_limit'),'fatigue_before_target')
        self.assertEqual(classify_first_limit(100,80,'time_limit'),'censored_before_target')
    def test_earliest_arrival_before_flat_and_across_cycles(self):
        route=[dict(length_m=10,slope_deg=30),dict(length_m=20,slope_deg=0)]
        self.assertAlmostEqual(task_distance(route,5),10)
        self.assertAlmostEqual(task_distance(route,10),40)
        self.assertAlmostEqual(task_distance(route,7.5),35)
    def test_stair_geometry(self):
        route=[dict(riser_m=.15,tread_m=.3,riser_count=10,direction=1)]
        self.assertAlmostEqual(task_distance(route,.75),5*math.hypot(.15,.3))
    def test_interval_state(self):
        a=dict(time_s=10,ascent_m=20,battery_Wh=50,fatigue=.2,distance_m=100)
        b=dict(time_s=12,ascent_m=24,battery_Wh=48,fatigue=.24,distance_m=110)
        state,f=interpolate_walk(a,b,21)
        self.assertEqual(f,.25);self.assertEqual(state['time_s'],10.5);self.assertEqual(state['battery_Wh'],49.5)
    def test_reject_invalid_inputs(self):
        for target in (0,-1,float('nan'),True):
            with self.assertRaises(ValueError):classify_first_limit(target,10,'fatigue_limit')
        with self.assertRaises(ValueError):task_distance([dict(length_m=10,slope_deg=0)],1)
        with self.assertRaises(ValueError):interpolate_walk(dict(ascent_m=1),dict(ascent_m=1),1)
if __name__=='__main__':unittest.main()
