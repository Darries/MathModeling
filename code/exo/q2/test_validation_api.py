"""Validation API detects incomplete simulations without modifying inputs."""
import copy,unittest
from route_api import load_case
from validation_api import validate_case,validate_cases


class ValidationAPITests(unittest.TestCase):
    def test_numerical_time_cutoff_is_not_reported_as_completed_capacity(self):
        case=load_case('rescue-T4-F0.2');case['config']['max_time_s']=2
        before=copy.deepcopy(case);r=validate_case(case)
        self.assertEqual(case,before)
        self.assertFalse(r['passed'])
        self.assertEqual(r['failed_checks'],['first_limit'])
        self.assertEqual(r['summary']['stop_reason'],'time_limit')
        self.assertNotIn('simulation',r)
    def test_initial_event_and_optional_trajectory(self):
        case=load_case('rescue-T4-F0.2');case['config']['initial_battery_Wh']=0
        r=validate_case(case,include_trajectory=True)
        self.assertTrue(r['passed'])
        self.assertEqual(r['simulation']['trajectory'],[])
    def test_batch_retains_failed_case(self):
        a=load_case('rescue-T4-F0.2');a['config']['initial_battery_Wh']=0
        b=load_case('tourist-T0-F0.2');b['config']['max_time_s']=2
        r=validate_cases([a,b])
        self.assertEqual(r['case_count'],2)
        self.assertEqual(r['passed_cases'],1)
        self.assertFalse(r['passed'])
    def test_invalid_step_order_and_empty_batch(self):
        with self.assertRaises(ValueError):validate_cases([])
        with self.assertRaises(ValueError):validate_case(load_case('rescue-T4-F0.2'),coarse_dt_s=.5,fine_dt_s=1)


if __name__=='__main__':unittest.main()
