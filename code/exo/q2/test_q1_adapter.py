import unittest
from types import SimpleNamespace
from q1_adapter import baseline_adapter
from simulator import Segment,StairSegment


class AdapterTests(unittest.TestCase):
    def test_domain_preserved(self):
        for status in ('assumption_based','extrapolation'):
            fn=baseline_adapter(lambda *a:SimpleNamespace(P_met_W=300,P_assist_W=20,
                P_electric_W=40,domain_status=status,source_ids=('test',),reasons=()))
            self.assertEqual(fn({},Segment(1,5,1),{},'walk',{}).domain_status,status)

    def test_stair_fields(self):
        def q1(person,terrain,speed,*args):
            self.assertEqual(terrain['kind'],'stairs')
            self.assertEqual(terrain['risers_per_s'],1)
            return SimpleNamespace(P_met_W=300,P_assist_W=20,P_electric_W=40,
                                   domain_status='assumption_based',source_ids=('test',),reasons=())
        baseline_adapter(q1)({},StairSegment(.15,.3,10,1,1,1),{},'walk',{})

    def test_rest_and_unsupported_rejected(self):
        fn=baseline_adapter(lambda *a:SimpleNamespace(P_met_W=None,
            domain_status='unsupported',reasons=('test rejection',)))
        for mode in ('rest','walk'):
            with self.assertRaises(ValueError):fn({},Segment(1,5,1),{},mode,{})
