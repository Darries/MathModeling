"""Same actual velocity for energy and position; artificial analytic checks."""
import unittest
from dataclasses import replace
from math import hypot
from simulator import simulate,Segment,StairSegment,Power
from fatigue_speed import FatigueSpeedPolicy
from test_simulator import config


class SpeedTests(unittest.TestCase):
    def test_zero_beta_regression(self):
        c=config(initial_battery_Wh=100,max_time_s=5)
        fn=lambda *a:Power(100,0,0,'in_domain',('stub',))
        fixed=simulate(c,fn,lambda *a:{})
        slow=simulate(c,fn,lambda *a:{},speed_ratio_model=FatigueSpeedPolicy(0,.85,'test'))
        self.assertEqual(fixed['final_state'],slow['final_state'])

    def test_constant_fatigue_speed_in_energy_and_motion(self):
        c=config(route=(Segment(10,9,1),),initial_fatigue=.5,initial_battery_Wh=100)
        seen=[]
        def fn(p,s,d,state,mode,a):
            seen.append(s.speed_m_s);return Power(100,0,0,'in_domain',('stub',))
        r=simulate(c,fn,lambda *a:{},speed_ratio_model=FatigueSpeedPolicy(.15,.85,'test'))
        self.assertAlmostEqual(r['final_state'].time_s,10/.925)
        self.assertTrue(all(abs(x-.925)<1e-12 for x in seen))

    def test_stair_cadence_and_no_double_scaling(self):
        c=config(route=(StairSegment(.15,.3,10,1,1,1),),initial_fatigue=.5,initial_battery_Wh=100)
        def fn(p,s,d,state,mode,a):
            self.assertAlmostEqual(s.cadence_footfalls_s,.925)
            self.assertAlmostEqual(s.speed_m_s,.925*hypot(.15,.3))
            return Power(100,0,0,'in_domain',('stub',))
        r=simulate(c,fn,lambda *a:{},speed_ratio_model=FatigueSpeedPolicy(.15,.85,'test'))
        self.assertAlmostEqual(r['final_state'].time_s,10/.925)
        self.assertAlmostEqual(r['final_state'].elevation_m,1.5)

    def test_coupled_position_convergence(self):
        errors=[]
        # Fdot=.1, v=1-.15F; exact s(2)=2-.15*.1*2**2/2.
        for dt in [.2,.1,.05]:
            c=config(route=(Segment(100,0,1),),initial_battery_Wh=100,accumulation_per_s=.1,max_time_s=2,dt_s=dt)
            r=simulate(c,lambda *a:Power(200,0,0,'in_domain',('stub',)),lambda *a:{},speed_ratio_model=FatigueSpeedPolicy(.15,.85,'test'))
            errors.append(abs(r['final_state'].distance_m-1.97))
        self.assertTrue(errors[2]<errors[1]<errors[0])

    def test_invalid_response(self):
        for ratio in [0,1.1,float('nan'),True]:
            with self.assertRaises(ValueError):
                simulate(config(),lambda *a:Power(100,0,0,'in_domain',('stub',)),lambda *a:{},speed_ratio_model=lambda *a:ratio)


if __name__=='__main__':unittest.main()
