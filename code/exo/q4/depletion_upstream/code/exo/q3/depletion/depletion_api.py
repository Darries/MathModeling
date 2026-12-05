"""Q3 fully-off continuation. Reuses the sole Q2 simulate integrator."""
import copy,json,hashlib,sys
from pathlib import Path
from dataclasses import asdict,replace
from math import isfinite,sin,radians
ROOT=Path(__file__).resolve().parents[4]
Q2=ROOT/'code/exo/q2'
if str(Q2) not in sys.path:sys.path.insert(0,str(Q2))
from route_api import prepare_simulation
from simulator import State,Power,StairSegment,simulate,route_cursor
from q1_adapter import baseline_adapter
from fatigue_feedback import with_fatigue_feedback
from rest_mode import with_explicit_rest
from fixed_duration_rest import FixedDurationRestPolicy
from energy_model import energy_model

SCHEMA='q3-depletion-checkpoint-v1'

def case_hash(case):
    return hashlib.sha256(json.dumps(case,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()

def source_hashes():
    files=[ROOT/'code/exo/q1/energy_model.py']+list(Q2.glob('*.py'))+[Path(__file__)]
    return {str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}

def _geometry(config,distance):
    cursor=route_cursor(config.route,distance);L=sum(x.length_m for x in config.route)
    rises=[x.length_m*sin(radians(x.slope_deg)) for x in config.route]
    k=cursor['segment_index'];offset=cursor['segment_offset_m'];cycle=cursor['cycle_index']
    z=cycle*sum(rises)+sum(rises[:k])+offset*sin(radians(config.route[k].slope_deg))
    H=cycle*sum(max(0,x) for x in rises)+sum(max(0,x) for x in rises[:k])+max(0,offset*sin(radians(config.route[k].slope_deg)))
    return cursor,z,H

def checkpoint_from_q2(case,q2_result,*,source_commit,allow_q4_custom=False):
    """Capture a fresh Q2 API result, including residual rest/movement context."""
    if not isinstance(source_commit,str) or not source_commit.strip():raise ValueError('Source commit label required')
    policy=q2_result.get('q3_restart_policy')
    if policy!='shared_default' and not (policy=='q4_custom' and allow_q4_custom):
        raise ValueError('Replay using shared-default Q2 API or the explicit Q4 restart protocol')
    reason=q2_result['stop_reason'];state=q2_result['final_state']
    if reason not in ('battery_depleted','simultaneous') or abs(state.battery_Wh)>1e-8:
        raise ValueError('Requires an actual Q2 battery-depletion result')
    if q2_result.get('summary',{}).get('case_id')!=case.get('case_id'):raise ValueError('Case identity mismatch')
    context=copy.deepcopy(q2_result.get('resume_context'))
    if context is None:raise ValueError('Legacy result has no resume context; replay Q2 using current simulator')
    p=prepare_simulation(case,dt_s=q2_result['config']['dt_s'])
    if q2_result['config']!=asdict(p.config):raise ValueError('Source result configuration differs from case')
    cursor,z,H=_geometry(p.config,state.distance_m)
    if abs(z-state.elevation_m)>1e-5 or abs(H-state.ascent_m)>1e-5:raise ValueError('Source geometry mismatch')
    tr=q2_result['trajectory'];walk=sum(x['end'].time_s-x['start'].time_s for x in tr if x['mode']=='walk')
    rest=sum(x['end'].time_s-x['start'].time_s for x in tr if x['mode']=='rest')
    if not tr or tr[-1]['end']!=state or abs(walk+rest-state.time_s)>1e-6:raise ValueError('Incomplete Q2 trajectory')
    checkpoint=dict(schema_version=SCHEMA,case_id=case['case_id'],case_sha256=case_hash(case),source_commit=source_commit,
        model_hashes=source_hashes(),origin='q2_first_limit',source_stop_reason=reason,state=asdict(state),cursor=cursor,
        mode=context['mode'],mode_remaining_s=context['mode_remaining_s'],rest_context=context['rest_context'],
        resume_context=context,cumulative_times=dict(walking_time_s=walk,rest_time_s=rest),
        source_event=dict(segment_index=tr[-1]['segment_index'],cycle_index=tr[-1]['cycle_index']))
    _validate(case,checkpoint)
    return checkpoint

def _validate(case,checkpoint):
    if checkpoint.get('schema_version')!=SCHEMA or checkpoint.get('origin')!='q2_first_limit':raise ValueError('Unsupported checkpoint origin/version')
    if checkpoint.get('case_sha256')!=case_hash(case) or checkpoint.get('case_id')!=case.get('case_id'):raise ValueError('Case changed since checkpoint')
    if checkpoint.get('source_stop_reason') not in ('battery_depleted','simultaneous'):raise ValueError('Not a depletion checkpoint')
    if checkpoint.get('model_hashes')!=source_hashes():raise ValueError('Source files changed; replay checkpoint with current code')
    state=State(**checkpoint['state'])
    if not all(isfinite(v) and v>=0 for v in vars(state).values()) or abs(state.battery_Wh)>1e-8 or state.fatigue>1:raise ValueError('Invalid depletion state')
    p=prepare_simulation(case)
    cursor,z,H=_geometry(p.config,state.distance_m)
    if any(abs(cursor[k]-checkpoint['cursor'][k])>1e-7 for k in cursor) or abs(z-state.elevation_m)>1e-5 or abs(H-state.ascent_m)>1e-5:
        raise ValueError('Invalid checkpoint geometry')
    ctx=checkpoint['resume_context']
    if ctx['mode']!=checkpoint['mode'] or ctx['mode_remaining_s']!=checkpoint['mode_remaining_s'] or ctx['rest_context']!=checkpoint['rest_context']:raise ValueError('Inconsistent mode context')
    if ctx['mode'] not in ('walk','rest') or not isfinite(ctx['mode_remaining_s']) or ctx['mode_remaining_s']<0:raise ValueError('Invalid remaining duration')
    times=checkpoint['cumulative_times']
    if any(not isfinite(v) or v<0 for v in times.values()) or abs(sum(times.values())-state.time_s)>1e-6:raise ValueError('Invalid cumulative times')
    pending=ctx.get('pending_boundary_index')
    if pending is not None and (ctx['mode']!='walk' or type(pending) is not int or
            pending!=(cursor['segment_index']-1)%len(p.config.route) or cursor['segment_offset_m']>1e-7):
        raise ValueError('Invalid pending route boundary')
    if ctx['mode']=='rest':
        r=ctx['rest_context']
        if not r or abs(state.time_s-r['start_time_s']+ctx['mode_remaining_s']-r['planned_duration_s'])>1e-6:raise ValueError('Invalid rest history')
    return p,state

def next_platform_target(case,checkpoint):
    p,state=_validate(case,checkpoint);route=p.config.route;L=sum(s.length_m for s in route)
    platforms=case['platform_indices']
    if not platforms or any(type(k) is not int or not 0<=k<len(route) for k in platforms):raise ValueError('Invalid platform definitions')
    cycle=int(state.distance_m/L);candidates=[]
    for c in (max(0,cycle-1),cycle,cycle+1):
        for k in platforms:
            distance=c*L+sum(s.length_m for s in route[:k+1])
            if distance>=state.distance_m-1e-7:candidates.append((distance,c,k))
    distance,c,k=min(candidates)
    return dict(distance_m=distance,cycle_index=c,platform_index=k,already_at_target=abs(distance-state.distance_m)<1e-7)

def _off_components(case,dt_s,max_time_s):
    p=prepare_simulation(case,dt_s=dt_s)
    device=dict(p.config.device,mode='unpowered',power_state='off',auxiliary_W=0.)
    config=replace(p.config,device=device,battery_enabled=False,initial_battery_Wh=0.,max_time_s=max_time_s)
    walking=with_fatigue_feedback(baseline_adapter(energy_model),config.resting_metabolic_W,lambda f:1+.1*f,'B-gamma-.1')
    energy=with_explicit_rest(walking,lambda *args:Power(config.resting_metabolic_W,0,0,'assumption_based',('Q3-fully-off-supported-rest',)))
    assist=lambda *args:dict(mechanical_W=0.,mapping_efficiency=.41)
    policy=FixedDurationRestPolicy(case['rest']['trigger'],case['rest']['duration_s'],tuple(case['platform_indices']),energy,assist,p.motion_callback,p.approval)
    return config,energy,assist,policy,p

def simulate_depletion(case,checkpoint,*,target=None,dt_s=.5,max_duration_s=None):
    if isinstance(dt_s,bool) or not isinstance(dt_s,(int,float)) or not isfinite(dt_s) or dt_s<=0:raise ValueError('Positive timestep required')
    p,state=_validate(case,checkpoint)
    target=next_platform_target(case,checkpoint) if target is None else copy.deepcopy(target)
    if target!=next_platform_target(case,checkpoint):raise ValueError('First release supports the next-platform target only')
    limit=p.config.max_time_s if max_duration_s is None else max_duration_s
    if isinstance(limit,bool) or not isinstance(limit,(int,float)) or not isfinite(limit) or limit<=0:raise ValueError('Positive continuation duration required')
    c,energy,assist,rest,p=_off_components(case,dt_s,state.time_s+limit)
    result=simulate(c,energy,assist,repeat_route=True,node_rest_model=rest,speed_ratio_model=p.motion_callback,
        extrapolation_approval=p.approval,initial_state=state,initial_context=copy.deepcopy(checkpoint['resume_context']),target_distance_m=target['distance_m'])
    end=result['final_state'];tr=result['trajectory'];walk=sum(x['end'].time_s-x['start'].time_s for x in tr if x['mode']=='walk');rest_time=end.time_s-state.time_s-walk
    reached=result['stop_reason'] in ('target_reached','target_already_reached','simultaneous_target_fatigue')
    result.update(config=asdict(c),initial_checkpoint=copy.deepcopy(checkpoint),target=target,target_reached=reached,fatigue_hit=end.fatigue>=c.fatigue_limit-1e-9,
        censored=result['stop_reason']=='time_limit',fatigue_margin=c.fatigue_limit-end.fatigue,decision_log=copy.deepcopy(rest.decisions),
        summary=dict(case_id=case['case_id'],stop_reason=result['stop_reason'],since_depletion_s=end.time_s-state.time_s,
        distance_m=end.distance_m-state.distance_m,elevation_change_m=end.elevation_m-state.elevation_m,ascent_m=end.ascent_m-state.ascent_m,
        metabolic_J=end.metabolic_J-state.metabolic_J,walking_time_s=walk,rest_time_s=rest_time,
        rest_count=sum(x['mode']=='rest' and (j==0 or tr[j-1]['mode']!='rest') for j,x in enumerate(tr)),
        fatigue_start=state.fatigue,fatigue_end=end.fatigue,battery_Wh=end.battery_Wh),
        provenance=dict(schema_version=SCHEMA,case_sha256=case_hash(case),source_hashes=source_hashes(),dt_s=dt_s,protocol='fully-off retained-mass next-platform v1'))
    return result

def compare_transition_power(case,checkpoint):
    p,state=_validate(case,checkpoint)
    if checkpoint['mode']=='rest':raise ValueError('Walking comparison is undefined during rest; no hypothetical gait inferred')
    segment=p.config.route[checkpoint['cursor']['segment_index']];ratio=p.motion_callback(state,segment)
    segment=(replace(segment,cadence_footfalls_s=segment.cadence_footfalls_s*ratio) if isinstance(segment,StairSegment) else replace(segment,speed_m_s=segment.speed_m_s*ratio))
    powers={};sources={}
    for key,device,assist in [('none',dict(mode='none'),dict(mechanical_W=0.)),
         ('off',dict(p.config.device,mode='unpowered',power_state='off',auxiliary_W=0.),dict(mechanical_W=0.)),
         ('on',p.config.device,p.assistance_callback(state,segment,'walk'))]:
        corrected=with_fatigue_feedback(baseline_adapter(energy_model),p.config.resting_metabolic_W,lambda f:1+.1*f,'B-gamma-.1')
        power=corrected(p.config.person,segment,device,state,'walk',assist)
        if power.domain_status not in p.config.accepted_domain_statuses:raise ValueError('Unsupported comparison domain')
        powers[key]=power.P_met_W;sources[key]=asdict(power)
    return dict(P_met_W=powers,delta_carry_W=powers['off']-powers['none'],delta_loss_W=powers['off']-powers['on'],
                state=asdict(state),speed_m_s=segment.speed_m_s,terrain=asdict(segment),sources=sources,
                on_is_counterfactual=True,notes='Same-state comparison; differences have different baselines and must not be added')
