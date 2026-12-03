"""Analytic laws, inverse consistency and boundary behavior of recovery."""
import unittest
from math import log,inf
from recovery import RecoveryParameters,fatigue_after_rest,rest_time_to_target,recovery_rate


class RecoveryTests(unittest.TestCase):
    def setUp(self):self.p=RecoveryParameters.from_half_time(900)
    def test_half_time(self):
        self.assertAlmostEqual(fatigue_after_rest(.8,900,self.p),.4)
        self.assertAlmostEqual(fatigue_after_rest(.8,1800,self.p),.2)
    def test_inverse(self):
        for start,target in [(.8,.65),(.8,.4),(.65,.3)]:
            t=rest_time_to_target(start,target,self.p)
            self.assertAlmostEqual(fatigue_after_rest(start,t,self.p),target)
    def test_semigroup(self):
        self.assertAlmostEqual(fatigue_after_rest(.7,500,self.p),fatigue_after_rest(fatigue_after_rest(.7,200,self.p),300,self.p))
    def test_already_recovered(self):
        self.assertEqual(rest_time_to_target(.2,.4,self.p),0)
        self.assertEqual(rest_time_to_target(0,0,self.p),0)
        self.assertEqual(fatigue_after_rest(0,100,self.p),0)
    def test_no_recovery_and_zero_target(self):
        p=RecoveryParameters(0)
        self.assertEqual(fatigue_after_rest(.8,900,p),.8)
        self.assertEqual(rest_time_to_target(.8,.4,p),inf)
        self.assertEqual(rest_time_to_target(.8,0,self.p),inf)
    def test_rate(self):
        self.assertAlmostEqual(recovery_rate(.8,self.p),-.8*log(2)/900)
        self.assertEqual(recovery_rate(0,self.p),0)
        self.assertLess(abs(recovery_rate(.4,self.p)),abs(recovery_rate(.8,self.p)))
    def test_invalid_values(self):
        for value in [-1,float('nan'),float('inf'),True]:
            with self.assertRaises(ValueError):RecoveryParameters(value)
            with self.assertRaises(ValueError):fatigue_after_rest(value,1,self.p)
            with self.assertRaises(ValueError):fatigue_after_rest(.5,value,self.p)
            with self.assertRaises(ValueError):rest_time_to_target(.5,value,self.p)
        with self.assertRaises(ValueError):RecoveryParameters.from_half_time(0)


if __name__=='__main__':unittest.main()
