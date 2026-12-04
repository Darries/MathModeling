"""Analytical software fixtures only; no human validation data."""
import unittest
from joint_model import joint_risk, feasible_assist, ideal_relief, scale_template, planar_segment,interaction_work,template_domain

META=dict(joint='knee',side='left',plane='sagittal',positive_direction='extension',units='N m')
def risk(t,d,u=None,**kw):
    args=dict(metadata=META,assist_metadata=META,threshold_Nm=120,max_gap_s=10,
              source_ids=['TEST-ANALYTICAL'],data_status='software_fixture')
    args.update(kw)
    return joint_risk(t,d,[0]*len(t) if u is None else u,**args)

class TestJointRisk(unittest.TestCase):
    def test_threshold_equality_not_exceeded(self):
        r=risk([0,1],[120,120]); self.assertFalse(r['overloaded']); self.assertEqual(r['exceedance_duration_s'],0)
    def test_negative_threshold_equality(self):
        self.assertFalse(risk([0,1],[-120,-120])['overloaded'])
    def test_one_sided_triangle(self):
        r=risk([0,1,2],[0,240,0]); self.assertEqual(r['peak_excess_Nm'],120)
        self.assertEqual(r['exceedance_duration_s'],1); self.assertEqual(r['excess_integral_Nm_s'],60)
        self.assertEqual(r['first_exceedance_boundary_s'],.5)
    def test_crosses_both_signs(self):
        r=risk([0,2],[-240,240]); self.assertEqual(r['exceedance_duration_s'],1)
        self.assertEqual(r['excess_integral_Nm_s'],60)
    def test_matched_assistance(self):
        self.assertEqual(risk([0,1],[150,150],[30,30])['peak_human_moment_Nm'],120)
    def test_mismatched_phase_peak_subtraction_invalid(self):
        r=risk([0,1,2],[150,0,150],[0,30,0]); self.assertEqual(r['peak_human_moment_Nm'],150)
    def test_mismatched_joint_rejected(self):
        with self.assertRaises(ValueError): risk([0,1],[0,0],assist_metadata={**META,'joint':'hip'})
    def test_wrong_side_rejected(self):
        with self.assertRaises(ValueError): risk([0,1],[0,0],assist_metadata={**META,'side':'right'})
    def test_nan_rejected(self):
        with self.assertRaises(ValueError): risk([0,1],[0,float('nan')])
    def test_time_and_gap_rejected(self):
        for t in ([1,1],[1,0],[0,11]):
            with self.assertRaises(ValueError): risk(t,[0,0])
    def test_too_few_or_misaligned_samples(self):
        for t,d,u in [([],[],[]),([0],[0],[0]),([0,1],[0],[0,0])]:
            with self.assertRaises(ValueError): risk(t,d,u)
    def test_nonuniform_time(self):
        self.assertEqual(risk([0,2,5],[240,240,240])['exceedance_duration_s'],5)
    def test_refinement_preserves_exact_pwl_metrics(self):
        a=risk([0,2],[-240,240]); b=risk([0,.5,1,1.5,2],[-240,-120,0,120,240])
        for key in ['peak_human_moment_Nm','exceedance_duration_s','excess_integral_Nm_s']:
            self.assertEqual(a[key],b[key])
    def test_coverage_not_extended(self):
        self.assertEqual(risk([10,11],[240,240])['observed_duration_s'],1)

class TestAssist(unittest.TestCase):
    def test_exact_minimum(self):
        r=feasible_assist(150,threshold_Nm=120,lower_Nm=0,upper_Nm=40)
        self.assertTrue(r['feasible']); self.assertEqual(r['command_Nm'],30)
    def test_insufficient_actuator(self):
        r=feasible_assist(150,threshold_Nm=120,lower_Nm=0,upper_Nm=20)
        self.assertFalse(r['feasible']); self.assertEqual(r['residual_excess_Nm'],10)
    def test_unactuated_joint(self):
        self.assertFalse(feasible_assist(150,threshold_Nm=120,lower_Nm=0,upper_Nm=0)['feasible'])
    def test_overassist_reverse_load(self):
        r=feasible_assist(150,threshold_Nm=120,lower_Nm=300,upper_Nm=400)
        self.assertFalse(r['feasible']); self.assertEqual(r['residual_excess_Nm'],30)
    def test_negative_moment(self):
        self.assertEqual(feasible_assist(-150,threshold_Nm=120,lower_Nm=-40,upper_Nm=0)['command_Nm'],-30)
    def test_ideal_projection_identity(self):
        for d in (-1000,-150,-120,0,120,150,1000):
            u=ideal_relief(d,threshold_Nm=120)
            self.assertLessEqual(abs(d-u),120); self.assertEqual(abs(u),max(abs(d)-120,0))
    def test_mass_scaling_approved_fixture(self):
        r=scale_template([1,-1],body_mass_kg=65,load_kg=2,device_mass_kg=6.5,
                         normalization='unloaded_body_mass',approval_id='USER-2026-12-02')
        self.assertEqual(r,[73.5,-73.5])
    def test_already_loaded_template_rejected(self):
        with self.assertRaises(ValueError):
            scale_template([1],body_mass_kg=65,load_kg=2,device_mass_kg=6.5,
                           normalization='loaded_system_mass',approval_id='USER-2026-12-02')

class TestNewtonEuler(unittest.TestCase):
    def segment(self,**kw):
        x=dict(mass_kg=0,inertia_kg_m2=0,com_m=[0,0],proximal_m=[0,0],distal_m=[0,0],
               com_accel_m_s2=[0,0],angular_accel_rad_s2=0,gravity_m_s2=[0,-10],
               distal_force_N=[0,0],distal_moment_Nm=0,external_loads=[])
        x.update(kw); return planar_segment(**x)
    def test_static_contact_moment_arm(self):
        r=self.segment(external_loads=[([.2,0],[0,100],0)])
        self.assertEqual(r['proximal_force_N'],[0,-100]); self.assertEqual(r['proximal_moment_Nm'],-20)
    def test_gravity_lever(self):
        r=self.segment(mass_kg=2,com_m=[.3,0])
        self.assertEqual(r['proximal_force_N'],[0,20]); self.assertEqual(r['proximal_moment_Nm'],6)
    def test_rotational_inertia(self):
        self.assertEqual(self.segment(inertia_kg_m2=2,angular_accel_rad_s2=3)['proximal_moment_Nm'],6)
    def test_action_reaction_chain(self):
        foot=self.segment(external_loads=[([.2,0],[0,100],0)])
        shank=self.segment(proximal_m=[0,1],distal_force_N=[-v for v in foot['proximal_force_N']],
                           distal_moment_Nm=-foot['proximal_moment_Nm'])
        self.assertEqual(shank['proximal_moment_Nm'],-20)

class TestPowerAndDomain(unittest.TestCase):
    def test_quadratic_work_exact(self):
        self.assertAlmostEqual(interaction_work([0,1],[0,1],[0,1])['positive_work_J'],1/3)
    def test_static_torque_not_zero(self):
        self.assertEqual(interaction_work([0,1],[150,150],[0,0])['positive_work_J'],0)
        self.assertEqual(risk([0,1],[150,150])['peak_human_moment_Nm'],150)
    def test_negative_work(self):
        r=interaction_work([0,2],[10,10],[-2,-2]); self.assertEqual(r['negative_work_J'],-40)
        self.assertEqual(r['negative_power_duration_s'],2)
    def test_sign_crossing(self):
        r=interaction_work([0,2],[-1,1],[1,1])
        self.assertEqual(r['positive_work_J'],.5); self.assertEqual(r['negative_work_J'],-.5)
    def test_domain_rejects_shared_stair_geometry(self):
        s=dict(kind='stairs',riser_m=.17,tread_m=.29,path_speed_m_s=.4)
        self.assertTrue(template_domain(s,s)['supported'])
        self.assertFalse(template_domain({**s,'riser_m':.15,'tread_m':.30},s)['supported'])
    def test_domain_rejects_steep_ramp_extrapolation(self):
        s=dict(kind='ramp',slope_deg=5,path_speed_m_s=1)
        self.assertFalse(template_domain({**s,'slope_deg':15},s)['supported'])

if __name__=='__main__': unittest.main()
