"""Control interface checks; artificial schedules are not device measurements."""
import unittest
from assistance_policy import AssistancePolicy
from simulator import Segment,StairSegment


class AssistanceTests(unittest.TestCase):
    def test_fixed_baseline_and_rest(self):
        p=AssistancePolicy.fixed(20,mapping_efficiency=.41,power_cap_W=20,provenance='approved constructed baseline, not rated hardware power')
        for s in [Segment(1,9,1),Segment(1,0,1),StairSegment(.15,.3,1,1,1,1)]:
            self.assertEqual(p(None,s,'walk'),dict(mechanical_W=20,mapping_efficiency=.41))
            self.assertEqual(p(None,s,'rest')['mechanical_W'],0)

    def test_explicit_terrain_dispatch(self):
        p=AssistancePolicy('test',10,15,5,.41,15,'artificial unit test')
        for s,expected in [(Segment(1,9,1),10),(Segment(1,0,1),5),(StairSegment(.15,.3,1,1,1,1),15)]:
            self.assertEqual(p(None,s,'walk')['mechanical_W'],expected)

    def test_cap_and_provenance(self):
        for args in [('test',10,20,5,.41,15,'test'),('test',10,10,10,.41,10,''),('test',-1,10,5,.41,10,'test')]:
            with self.assertRaises(ValueError):AssistancePolicy(*args)

    def test_reject_unknown_task(self):
        p=AssistancePolicy.fixed(20,mapping_efficiency=.41,power_cap_W=20,provenance='test')
        with self.assertRaises(ValueError):p(None,Segment(1,-9,1),'walk')
        with self.assertRaises(ValueError):p(None,Segment(1,9,1),'unknown')


if __name__=='__main__':unittest.main()
