"""API tests use explicit synthetic depletion checkpoints, not observed events."""
import unittest,copy
from dataclasses import asdict,replace
from math import sin,radians
import depletion_api as api
from route_api import load_case,prepare_simulation
from simulator import State,simulate,Power

def fixture(distance=100,fatigue=.3):
    case=load_case('tourist-T0-F0.2');p=prepare_simulation(case)
    cursor,z,H=api._geometry(p.config,distance)
    state=State(123,distance,z,H,fatigue,0,100000)
    context=dict(mode='walk',mode_remaining_s=p.config.walk_interval_s,rest_context=None,pending_boundary_index=None)
    cp=dict(schema_version=api.SCHEMA,case_id=case['case_id'],case_sha256=api.case_hash(case),source_commit='synthetic-unit-fixture',
        model_hashes=api.source_hashes(),origin='q2_first_limit',source_stop_reason='battery_depleted',state=asdict(state),cursor=cursor,
        mode='walk',mode_remaining_s=context['mode_remaining_s'],rest_context=None,resume_context=context,
        cumulative_times=dict(walking_time_s=123,rest_time_s=0),source_event=dict(segment_index=0,cycle_index=0))
    return case,cp

class ApiTests(unittest.TestCase):
    def test_next_platform_and_already_there(self):
        case,cp=fixture();target=api.next_platform_target(case,cp)
        self.assertGreater(target['distance_m'],100)
        case,cp=fixture(target['distance_m']);r=api.simulate_depletion(case,cp)
        self.assertEqual(r['stop_reason'],'target_already_reached');self.assertFalse(r['trajectory'])
    def test_changed_case_and_source_refused(self):
        case,cp=fixture();altered=copy.deepcopy(case);altered['config']['device']['battery_mass_kg']=99
        with self.assertRaises(ValueError):api.next_platform_target(altered,cp)
        cp['model_hashes']={}
        with self.assertRaises(ValueError):api.next_platform_target(case,cp)
    def test_invalid_context_and_geometry_refused(self):
        for key in ('cursor','resume_context','state'):
            case,cp=fixture()
            if key=='cursor':cp[key]['segment_offset_m']+=1
            elif key=='resume_context':cp[key]['pending_boundary_index']=0
            else:cp[key]['fatigue']=1.1
            with self.assertRaises(ValueError):api.simulate_depletion(case,cp)
    def test_power_comparison_matches_direct_q1_and_single_feedback(self):
        case,cp=fixture();before=copy.deepcopy(case);powers=api.compare_transition_power(case,cp)
        p,state=api._validate(case,cp);seg=p.config.route[0];ratio=p.motion_callback(state,seg)
        raw=api.energy_model(p.config.person,dict(kind='ramp',slope_deg=seg.slope_deg,terrain_factor=1),dict(value_m_s=seg.speed_m_s*ratio,convention='path'),
            dict(p.config.device,mode='unpowered',power_state='off',auxiliary_W=0),dict(mechanical_W=0),dict(feedback='none',state=0))
        expected=p.config.resting_metabolic_W+(raw.P_met_W-p.config.resting_metabolic_W)*(1+.1*state.fatigue)
        self.assertAlmostEqual(powers['P_met_W']['off'],expected)
        self.assertEqual(powers['sources']['off']['P_electric_W'],0)
        self.assertEqual(case,before);self.assertGreater(powers['delta_carry_W'],0)
    def test_censored_is_not_success(self):
        case,cp=fixture();r=api.simulate_depletion(case,cp,max_duration_s=2)
        self.assertTrue(r['censored']);self.assertFalse(r['target_reached'])
        self.assertAlmostEqual(r['summary']['since_depletion_s'],2)
        self.assertTrue(all(x['power'].P_electric_W==0 and x['power'].P_assist_W==0 for x in r['trajectory']))
        self.assertEqual(r['trajectory'][0]['start'],State(**cp['state']))
    def test_output_config_preserves_mass_and_disables_supply(self):
        case,cp=fixture();r=api.simulate_depletion(case,cp,max_duration_s=2)
        c=r['config'];original=case['config']['device']
        for field in ('body_mass_kg','battery_mass_kg','mass_distribution_kg'):
            self.assertEqual(c['device'][field],original[field])
        self.assertEqual(c['device']['power_state'],'off')
        self.assertEqual(c['device']['mode'],'unpowered')
        self.assertEqual(c['device']['auxiliary_W'],0)
        self.assertFalse(c['battery_enabled'])
    def test_tiny_depletion_residue_is_retained_without_power(self):
        case,cp=fixture();cp['state']['battery_Wh']=4e-19
        r=api.simulate_depletion(case,cp,max_duration_s=2)
        self.assertEqual(r['trajectory'][0]['start'].battery_Wh,4e-19)
        self.assertEqual(r['final_state'].battery_Wh,4e-19)
        self.assertTrue(all(x['power'].P_electric_W==0 for x in r['trajectory']))
    def test_simultaneous_origin_cannot_continue(self):
        case,cp=fixture(fatigue=1);cp['source_stop_reason']='simultaneous'
        r=api.simulate_depletion(case,cp);self.assertEqual(r['stop_reason'],'fatigue_limit');self.assertFalse(r['trajectory'])
    def test_rest_forecast_ignores_empty_disabled_battery(self):
        case,cp=fixture();p,state=api._validate(case,cp)
        c,energy,assist,rest,p=api._off_components(case,.5,100000)
        cursor,z,H=api._geometry(c,sum(x.length_m for x in c.route[:3]))
        state=State(1000,sum(x.length_m for x in c.route[:3]),z,H,.85,0,100)
        seconds=rest(state,2,c)
        self.assertEqual(seconds,600)
        self.assertNotEqual(rest.decisions[-1]['after_rest_forecast']['stop'],'battery_depleted_during_rest')
    def test_reject_invalid_timestep(self):
        case,cp=fixture()
        for dt in (True,0,float('nan')):
            with self.assertRaises(ValueError):api.simulate_depletion(case,cp,dt_s=dt)
    def test_reject_legacy_and_non_depletion(self):
        case,_=fixture()
        with self.assertRaises(ValueError):api.checkpoint_from_q2(case,{},source_commit='test')
        with self.assertRaises(ValueError):api.checkpoint_from_q2(case,dict(q3_restart_policy='shared_default',stop_reason='fatigue_limit',final_state=State(0,0,0,0,1,1,0)),source_commit='test')

if __name__=='__main__':unittest.main(verbosity=2)
