import unittest,math
from explain_batch import remaining_profile

class GeometryTests(unittest.TestCase):
    def test_partial_stairs_and_level(self):
        route=[dict(riser_m=.15,tread_m=.3,riser_count=10,direction=1),dict(length_m=20,slope_deg=0)]
        length=10*math.hypot(.15,.3);parts=remaining_profile(route,length-1,length+20)
        self.assertEqual([x['kind'] for x in parts],['stairs','level'])
        self.assertAlmostEqual(parts[0]['length_m'],1);self.assertAlmostEqual(parts[1]['length_m'],20)
        self.assertAlmostEqual(parts[0]['ascent_m'],.15/math.hypot(.15,.3))
    def test_cycle_boundary(self):
        route=[dict(length_m=10,slope_deg=9),dict(length_m=5,slope_deg=0)]
        parts=remaining_profile(route,14,27)
        self.assertEqual([(x['kind'],x['cycle_index']) for x in parts],[('level',0),('ramp',1),('level',1)])
        self.assertAlmostEqual(sum(x['length_m'] for x in parts),13)
    def test_empty_and_invalid(self):
        route=[dict(length_m=10,slope_deg=0)];self.assertEqual(remaining_profile(route,10,10),[])
        with self.assertRaises(ValueError):remaining_profile(route,11,10)
if __name__=='__main__':unittest.main()
