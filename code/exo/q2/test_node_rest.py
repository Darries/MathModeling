"""Node scheduling and explicit domain approval, artificial powers only."""
import unittest
from dataclasses import replace
from test_simulator import config
from simulator import Segment,Power,simulate


class NodeRestTests(unittest.TestCase):
    def test_node_duration_and_location(self):
        c=config(route=(Segment(2,0,1),)*3,initial_battery_Wh=100)
        fn=lambda *a:Power(100,0,0,'in_domain',('stub',))
        r=simulate(c,fn,lambda *a:{},rest_after_segments={0:3,1:4})
        self.assertEqual(r['stop_reason'],'route_completed')
        self.assertAlmostEqual(r['final_state'].time_s,13)
        rests=[i for i in r['trajectory'] if i['mode']=='rest']
        self.assertEqual([i['start'].distance_m for i in rests],[2,4])
        self.assertEqual([i['end'].time_s-i['start'].time_s for i in rests],[3,4])

    def test_first_event_precedes_rest(self):
        c=config(route=(Segment(2,0,1),)*2,initial_battery_Wh=100,accumulation_per_s=.5)
        fn=lambda *a:Power(200,0,0,'in_domain',('stub',))
        r=simulate(c,fn,lambda *a:{},rest_after_segments={0:3})
        self.assertEqual(r['stop_reason'],'fatigue_limit')
        self.assertEqual(len([i for i in r['trajectory'] if i['mode']=='rest']),0)

    def test_battery_depletion_during_rest(self):
        c=config(route=(Segment(2,0,1),)*2,initial_battery_Wh=.5)
        fn=lambda p,s,d,state,mode,a:Power(100,0,360 if mode=='rest' else 0,'in_domain',('stub',))
        r=simulate(c,fn,lambda *a:{},rest_after_segments={0:10})
        self.assertEqual(r['stop_reason'],'battery_depleted')
        self.assertAlmostEqual(r['final_state'].time_s,7)
        self.assertAlmostEqual(r['final_state'].distance_m,2)

    def test_approval_and_invalid_nodes(self):
        c=config(accepted_domain_statuses=('extrapolation',))
        fn=lambda *a:Power(100,0,0,'extrapolation',('stub',))
        with self.assertRaises(ValueError):simulate(c,fn,lambda *a:{})
        r=simulate(c,fn,lambda *a:{},extrapolation_approval='test-only authorization')
        self.assertEqual(r['trajectory'][0]['power'].domain_status,'extrapolation')
        for nodes in [{0:3},{-1:3},{0:0}]:
            with self.assertRaises(ValueError):simulate(config(),fn,lambda *a:{},rest_after_segments=nodes)


if __name__=='__main__':unittest.main()
