"""Read exported CSV independently and audit every interval plus source replay."""
from pathlib import Path
import csv,gzip,json,hashlib
from math import exp,isclose
import argparse

ROOT=Path(__file__).resolve().parents[3]
DEFAULT=ROOT/'results/member-b-tests/EXO-Q2-033_2026-12-02_fixed15min-baseline34'


def audit(folder):
    v=json.loads((folder/'validation.json').read_text(encoding='utf-8'))
    events=json.loads((folder/'events.json').read_text(encoding='utf-8'))
    c=json.loads((folder/'config.json').read_text(encoding='utf-8'))['config']
    prev=events['initial_state'];energy=met=walk=rest=0.;n=0
    previous_walk=previous_rest=0.
    with gzip.open(folder/'trajectory.csv.gz','rt',encoding='utf-8',newline='') as f:
        for row in csv.DictReader(f):
            dt=float(row['dt_s']);t=float(row['time_s'])
            assert abs(float(row['time_start_s'])-prev['time_s'])<1e-8
            assert dt>0 and abs(t-prev['time_s']-dt)<1e-8
            state={k:float(row[k]) for k in prev}
            energy+=float(row['P_electric_W'])*dt/3600
            met+=float(row['P_met_W'])*dt
            if row['mode']=='rest':
                rest+=dt
                assert abs(state['fatigue']-prev['fatigue']*exp(-c['recovery_per_s']*dt))<1e-10
                for k in ('distance_m','elevation_m','ascent_m'):assert state[k]==prev[k]
            else:walk+=dt
            assert abs(float(row['walking_time_s'])-walk)<1e-6 and abs(float(row['rest_time_s'])-rest)<1e-6
            assert state['fatigue']<=c['fatigue_limit']+1e-8 and state['battery_Wh']>=0
            assert abs(state['battery_Wh']-max(0,prev['battery_Wh']-float(row['P_electric_W'])*dt/3600))<1e-9
            prev=state;n+=1
    for key,value in events['final_state'].items():assert prev[key]==value
    assert row['stop_reason']==events['stop_reason']
    assert n==v['summary']['interval_count']
    assert abs(met-prev['metabolic_J'])<1e-5 and abs(energy-(c['initial_battery_Wh']-prev['battery_Wh']))<1e-6
    assert abs(walk+rest-prev['time_s'])<1e-6
    for name,meta in v['files'].items():assert hashlib.sha256((folder/name).read_bytes()).hexdigest()==meta['sha256']
    return dict(case_id=folder.name,intervals=n,all_export_checks_passed=True)


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,default=DEFAULT);args=parser.parse_args()
    report=json.loads((args.output/'report.json').read_text(encoding='utf-8'))
    cases=[audit(args.output/'cases'/c['summary']['case_id']) for c in report['cases']]
    result=dict(cases=cases,case_count=len(cases),total_intervals=sum(c['intervals'] for c in cases),all_export_checks_passed=True)
    with (args.output/'export-audit.json').open('x',encoding='utf-8') as f:json.dump(result,f,indent=2)
    print(json.dumps(result),flush=True)


if __name__=='__main__':main()
