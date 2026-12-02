"""Deterministic synthetic stress checks, not human-model validation."""
from dataclasses import asdict, replace
from itertools import product
from math import isfinite, isclose, log
from pathlib import Path
import json
import hashlib
import platform
import time
from simulator import Config, Segment, Power, simulate

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT/'results/exo/q2/EXO-Q2-002_2026-12-02'
BASE = Config(tuple(Segment(200,a,1) for a in (5,15,25)), {}, {},
              .1,1,20,True,78,200,.0001,log(2)/120,250,60,5,2000,1e-8)


def stub(electric, rest_electric=5, feedback=0):
    def power(person, seg, device, state, mode, assist):
        met = 78 if mode=='rest' else 78+({5:122,15:222,25:322}[seg.slope_deg])*(1+feedback*state.fatigue)
        return Power(met,0,rest_electric if mode=='rest' else electric,
                     'in_domain',('synthetic_stress_stub',))
    return power


def check_result(c,r):
    prev=0
    for interval in r['trajectory']:
        a,b,p=interval['start'],interval['end'],interval['power']
        assert all(isfinite(v) for v in asdict(b).values())
        assert b.time_s>a.time_s and isclose(a.time_s,prev,abs_tol=1e-8)
        assert b.distance_m>=a.distance_m and b.ascent_m>=a.ascent_m
        assert b.battery_Wh>=-1e-9 and b.battery_Wh<=a.battery_Wh+1e-9
        assert 0<=b.fatigue<=c.fatigue_limit+1e-8
        h=b.time_s-a.time_s
        assert isclose(a.battery_Wh-b.battery_Wh,p.P_electric_W*h/3600,abs_tol=1e-7)
        assert isclose(b.metabolic_J-a.metabolic_J,p.P_met_W*h,abs_tol=1e-5)
        if interval['mode']=='rest':
            assert b.distance_m==a.distance_m and b.fatigue<=a.fatigue
        prev=b.time_s
    assert r['stop_reason'] in {'battery_depleted','fatigue_limit','simultaneous','route_completed','time_limit'}


def main():
    OUT.mkdir(parents=True,exist_ok=False)
    started=time.perf_counter()
    runs=[]
    # Full deterministic cross-product; values chosen for software boundaries only.
    for electric,k,recovery,rest,dt in product(
            [0,1,100,10000],[0,.0001,.004],
            [0,log(2)/120,10],[0,60],[.5,30]):
        c=replace(BASE,accumulation_per_s=k,recovery_per_s=recovery,
                  rest_duration_s=rest,dt_s=dt)
        fn=stub(electric)
        r=simulate(c,fn,lambda *a:{})
        check_result(c,r)
        runs.append(dict(electric_W=electric,k_per_s=k,recovery_per_s=recovery,
                         rest_s=rest,dt_s=dt,stop=r['stop_reason'],
                         final=asdict(r['final_state'])))
    edges={}
    for name,changes,expected in [
            ('tiny_battery',dict(initial_battery_Wh=1e-10),'battery_depleted'),
            ('near_fatigue',dict(initial_fatigue=1-1e-10,accumulation_per_s=.004),'fatigue_limit'),
            ('long_rest',dict(walk_interval_s=1,rest_duration_s=100000,max_time_s=10),'time_limit'),
            ('no_drivers',dict(accumulation_per_s=0),'route_completed')]:
        c=replace(BASE,**changes)
        r=simulate(c,stub(0,0) if name=='no_drivers' else stub(100),lambda *a:{})
        check_result(c,r)
        assert r['stop_reason']==expected
        edges[name]=dict(stop=r['stop_reason'],final=asdict(r['final_state']))
    # Rest power alone can exhaust a battery; power while walking is zero.
    c=replace(BASE,initial_battery_Wh=1,walk_interval_s=1,rest_duration_s=100)
    r=simulate(c,stub(0,360),lambda *a:{})
    assert r['stop_reason']=='battery_depleted' and isclose(r['final_state'].time_s,11,abs_tol=1e-8)
    edges['rest_only_depletion']=asdict(r['final_state'])
    invalid=[]
    for changes in [dict(dt_s=-1),dict(dt_s=float('inf')),dict(initial_battery_Wh=-1),
                    dict(recovery_per_s=-1),dict(route=(Segment(1,90,1),)),
                    dict(route=(Segment(1,5,0),)),dict(reference_net_metabolic_W=0)]:
        try: simulate(replace(BASE,**changes),stub(100),lambda *a:{})
        except ValueError: invalid.append(str(changes))
        else: raise AssertionError('Invalid input accepted')
    # Nonlinear fatigue feedback is deliberately present here.
    convergence=[]
    c=replace(BASE,route=(Segment(100000,5,1),),accumulation_per_s=.01,
              walk_interval_s=100000,rest_duration_s=0,initial_battery_Wh=100)
    # F' = k*122/200*(1+2F); exact hit from .1 to 1.
    exact=log((1+2)/(1+2*.1))/(2*.01*122/200)
    for dt in [10,5,2.5,1.25,.625]:
        r=simulate(replace(c,dt_s=dt),stub(1,0,2),lambda *a:{})
        check_result(replace(c,dt_s=dt),r)
        assert r['stop_reason']=='fatigue_limit'
        convergence.append(dict(dt_s=dt,time_s=r['final_state'].time_s,
                                absolute_error_s=abs(r['final_state'].time_s-exact)))
    assert all(b['absolute_error_s']<a['absolute_error_s'] for a,b in zip(convergence,convergence[1:]))
    # Predeclared finest-step criterion: event-time relative error under 1%.
    assert convergence[-1]['absolute_error_s']/exact<.01
    counts={reason:sum(v['stop']==reason for v in runs) for reason in sorted({v['stop'] for v in runs})}
    report=dict(status='PASS',data_status='SYNTHETIC SOFTWARE TEST ONLY',
                python=platform.python_version(),grid_cases=len(runs),grid_stop_counts=counts,
                grid_axes=dict(electric_W=[0,1,100,10000],k_per_s=[0,.0001,.004],
                               recovery_per_s=[0,log(2)/120,10],rest_s=[0,60],dt_s=[.5,30]),
                edge_checks=edges,invalid_rejected=invalid,convergence=convergence,
                exact_feedback_event_s=exact,wall_time_s=time.perf_counter()-started,
                source_hashes={n:hashlib.sha256(Path(__file__).with_name(n).read_bytes()).hexdigest()
                               for n in ['simulator.py','run_stress_tests.py']},runs=runs)
    (OUT/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k!='runs'},indent=2))


if __name__=='__main__':main()
