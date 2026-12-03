import unittest
from math import log
from simulator import Power,simulate
from test_simulator import config
from rest_mode import with_explicit_rest


class RestModeTests(unittest.TestCase):
    def test_dispatch_energy_and_recovery_separate(self):
        calls=[]
        def walk(*args):
            self.assertEqual(args[4],'walk')
            calls.append('walk');return Power(200,0,0,'in_domain',('walk_stub',))
        def rest(*args):
            self.assertEqual(args[4],'rest')
            calls.append('rest');return Power(90,0,360,'assumption_based',('rest_stub',))
        fn=with_explicit_rest(walk,rest)
        r=simulate(config(initial_battery_Wh=1,initial_fatigue=.5,
            walk_interval_s=2,rest_duration_s=2,max_time_s=4,recovery_per_s=log(2)/2,
            accepted_domain_statuses=('in_domain','assumption_based')),fn,lambda *a:{})
        self.assertEqual(r['stop_reason'],'time_limit')
        self.assertAlmostEqual(r['final_state'].battery_Wh,.8)
        self.assertAlmostEqual(r['final_state'].fatigue,.25)
        self.assertAlmostEqual(r['final_state'].distance_m,2)
        self.assertAlmostEqual(r['final_state'].metabolic_J,580)
        self.assertEqual(calls,['walk','rest'])

    def test_active_assistance_during_rest_rejected(self):
        fn=with_explicit_rest(lambda *a:None,lambda *a:Power(90,1,5,'in_domain',('stub',)))
        with self.assertRaises(ValueError):fn({},None,{},None,'rest',{})
