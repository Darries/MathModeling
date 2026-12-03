"""Public API input isolation and real Q1 callback integration."""
import copy,unittest
from route_api import load_case,simulate_route


class RouteAPITests(unittest.TestCase):
    def test_short_real_run_does_not_modify_input(self):
        case=load_case('rescue-T4-F0.2');case['config']['max_time_s']=10
        before=copy.deepcopy(case);r=simulate_route(case)
        self.assertEqual(case,before)
        self.assertEqual(r['stop_reason'],'time_limit')
        self.assertEqual(r['summary']['walking_time_s'],10)
        self.assertEqual(r['summary']['rest_time_s'],0)
        self.assertEqual(len(r['trajectory']),20)
    def test_custom_pure_assistance_changes_real_electric_power(self):
        case=load_case('rescue-T4-F0.2');case['config']['max_time_s']=2
        fn=lambda state,segment,mode:dict(mechanical_W=0,mapping_efficiency=.41)
        r=simulate_route(case,assistance_policy=fn)
        self.assertTrue(all(s['power'].P_electric_W==5 for s in r['trajectory']))
        self.assertAlmostEqual(r['final_state'].battery_Wh,360-5*2/3600)
    def test_unknown_case_rejected(self):
        with self.assertRaises(ValueError):load_case('does-not-exist')
    def test_initial_stop_is_returned_without_writing_or_moving(self):
        case=load_case('rescue-T4-F0.2');case['config']['initial_battery_Wh']=0
        r=simulate_route(case)
        self.assertEqual(r['stop_reason'],'battery_depleted')
        self.assertEqual(r['trajectory'],[])
        self.assertEqual(r['summary']['time_s'],0)


if __name__=='__main__':unittest.main()
