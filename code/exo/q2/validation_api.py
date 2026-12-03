"""Callable validation of route simulations; no files are written."""
import io,unittest
from pathlib import Path
from dataclasses import asdict
from math import sin,radians,exp
from route_api import load_case,prepare_simulation,simulate_route
from simulator import simulate


def check_simulation(case,config,result,coarse_final,coarse_stop,decisions):
    """Shared numerical/physical bookkeeping checks used by API and exporter."""
    c=config;route=c.route;fine=result;tr=fine['trajectory'];end=fine['final_state']
    coarse_state=coarse_final;coarse_reason=coarse_stop
    rest_duration_s=case['rest']['duration_s']
    duration=lambda i:i['end'].time_s-i['start'].time_s
    walk_s=sum(duration(i) for i in tr if i['mode']=='walk')
    rest_s=sum(duration(i) for i in tr if i['mode']=='rest')
    energy=sum(i['power'].P_electric_W*duration(i)/3600 for i in tr)
    rests=[]
    for j,i in enumerate(tr):
        last=j==len(tr)-1
        if i['mode']=='rest' and (j==0 or tr[j-1]['mode']!='rest'):rests.append(dict(start=asdict(i['start']),end=None))
        if i['mode']=='rest' and (last or tr[j+1]['mode']!='rest'):rests[-1]['end']=asdict(i['end'])
    L=sum(s.length_m for s in route);H=sum(s.length_m*sin(radians(s.slope_deg)) for s in route)
    platforms=[sum(s.length_m for s in route[:k+1]) for k in case['platform_indices']]
    def at_platform(distance):
        cycle=int(distance/L)
        return any(abs(distance-(k*L+s))<1e-5 for k in (max(0,cycle-1),cycle) for s in platforms)
    def local_height(distance):
        h=0.
        for segment in route:
            length=min(segment.length_m,max(0,distance));h+=length*sin(radians(segment.slope_deg));distance-=length
        return h
    checks=dict(step_stop=coarse_reason==fine['stop_reason'],step_time=abs(coarse_state.time_s-end.time_s)<=1,
                step_height=abs(coarse_state.ascent_m-end.ascent_m)<=.2,
                first_limit=fine['stop_reason'] in ('battery_depleted','fatigue_limit','simultaneous'),
                energy_balance=abs(c.initial_battery_Wh-end.battery_Wh-energy)<1e-6,
                time_balance=abs(walk_s+rest_s-end.time_s)<1e-6,
                rest_location=all(at_platform(r['start']['distance_m']) and r['end']['distance_m']==r['start']['distance_m'] for r in rests),
                rest_duration=all(abs(r['end']['time_s']-r['start']['time_s']-rest_duration_s)<1e-6 or (fine['stop_reason']=='battery_depleted' and r['end']==asdict(end)) for r in rests),
                trigger=all(any(abs(d['state']['time_s']-r['start']['time_s'])<1e-8 and d['rest_seconds']==rest_duration_s and d['reason'] in ('fatigue_threshold','predicted_fatigue_before_platform') for d in decisions) for r in rests),
                recovery=all(abs(r['end']['fatigue']-r['start']['fatigue']*exp(-c.recovery_per_s*(r['end']['time_s']-r['start']['time_s'])))<1e-8 for r in rests),
                rest_stationary=all(i['end'].elevation_m==i['start'].elevation_m and i['end'].ascent_m==i['start'].ascent_m for i in tr if i['mode']=='rest'),
                periodic_geometry=abs(end.elevation_m-(int(end.distance_m/L)*H+local_height(end.distance_m%L)))<1e-5,
                state_continuity=all(tr[j]['end']==tr[j+1]['start'] for j in range(len(tr)-1)),
                stair_domain=all(.12300635973877544-1e-12<=route[i['segment_index']].riser_m*i['cadence_risers_min']/60<=.22141144752979577+1e-12 for i in tr if i['cadence_risers_min'] is not None),
                provenance=all(i['power'].domain_status in c.accepted_domain_statuses and i['power'].source_ids for i in tr),
                no_limits_bypassed=all(i['end'].fatigue<=c.fatigue_limit+1e-8 and i['end'].battery_Wh>=0 for i in tr))
    return checks


def validate_case(case,*,coarse_dt_s=1.,fine_dt_s=.5,assistance_policy=None,include_trajectory=False):
    """Run two timesteps, return checks and summary; input is load_case's dict.

    Passed means all software checks, including a physical first-limit stop.
    A time-protection cutoff is not a completed capacity prediction and fails
    first_limit; no fabricated completion. This does not validate human accuracy.
    """
    if not 0<fine_dt_s<coarse_dt_s:raise ValueError('Require 0 < fine_dt_s < coarse_dt_s')
    coarse=prepare_simulation(case,dt_s=coarse_dt_s,assistance_policy=assistance_policy)
    cr=simulate(coarse.config,coarse.energy_callback,coarse.assistance_callback,**coarse.kwargs)
    end=cr['final_state'];stop=cr['stop_reason'];del cr,coarse
    fine=simulate_route(case,dt_s=fine_dt_s,assistance_policy=assistance_policy)
    config=prepare_simulation(case,dt_s=fine_dt_s,assistance_policy=assistance_policy).config
    checks=check_simulation(case,config,fine,end,stop,fine['decision_log'])
    answer=dict(case_id=case.get('case_id'),passed=all(checks.values()),checks=checks,
                failed_checks=[name for name,ok in checks.items() if not ok],summary=fine['summary'],
                coarse_final=asdict(end),coarse_stop=stop,timesteps_s=[coarse_dt_s,fine_dt_s])
    if include_trajectory:answer['simulation']=fine
    return answer


def validate_cases(cases,**kwargs):
    """Validate an iterable of full case dicts; no directory or export required.

    Invalid inputs raise; an ordinary failed check stays in the returned report.
    """
    reports=[validate_case(case,**kwargs) for case in cases]
    if not reports:raise ValueError('At least one case required')
    return dict(case_count=len(reports),passed=all(r['passed'] for r in reports),
                passed_cases=sum(r['passed'] for r in reports),cases=reports)


def run_unit_tests(*,pattern='test_*.py'):
    """Run installed local Q2 tests and return actual count, failures and log."""
    suite=unittest.TestLoader().discover(str(Path(__file__).parent),pattern=pattern)
    output=io.StringIO()
    result=unittest.TextTestRunner(stream=output,verbosity=1).run(suite)
    return dict(passed=result.wasSuccessful(),tests_run=result.testsRun,
                failures=[dict(test=str(t),traceback=trace) for t,trace in result.failures],
                errors=[dict(test=str(t),traceback=trace) for t,trace in result.errors],
                skipped=[dict(test=str(t),reason=reason) for t,reason in result.skipped],log=output.getvalue())
