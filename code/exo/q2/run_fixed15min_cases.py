"""Replayable stdlib-only Q2 baseline; complete interval trajectories, no sampling."""
import argparse,csv,gzip,hashlib,json,platform,shutil,sys,gc
from pathlib import Path
from dataclasses import asdict,replace
from math import sin,radians,isclose,exp,log
from simulator import Config,Segment,StairSegment,Power,simulate
from q1_adapter import baseline_adapter
from fatigue_feedback import with_fatigue_feedback
from rest_mode import with_explicit_rest
from assistance_policy import AssistancePolicy
from fatigue_speed import FatigueSpeedPolicy
from fixed_duration_rest import FixedDurationRestPolicy
from route_api import prepare_simulation
from validation_api import check_simulation

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'code/exo/q1'))
from energy_model import energy_model
MANIFEST=ROOT/'code/exo/q2/configs/current-small4.json'
OUT=ROOT/'results/member-b-tests/Q2-current-replay'
APPROVAL='Shared constructed candidate: half-time20min fixed10min rest, .80/platform lookahead,2kg360Wh; Q1 exploratory domain retained; not human calibration'


def dump(path,value):
    with path.open('x',encoding='utf-8') as f:json.dump(value,f,indent=2,ensure_ascii=False)


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def run_case(case,out):
    prepared=prepare_simulation(case,dt_s=.5)
    c=prepared.config
    route=c.route
    rest_duration_s=case['rest']['duration_s']
    assert c.rest_duration_s==0 and rest_duration_s>0 and case['rest']['trigger']==.8
    assert c.device['battery_mass_kg']==2 and c.initial_battery_Wh==360
    callback=prepared.energy_callback
    assist=prepared.assistance_callback
    adaptive=prepared.rest_callback
    kwargs=prepared.kwargs
    coarse=simulate(replace(c,dt_s=1),callback,assist,**kwargs)
    coarse_state=coarse['final_state'];coarse_reason=coarse['stop_reason'];del coarse;adaptive.decisions.clear();gc.collect()
    fine=simulate(c,callback,assist,**kwargs);tr=fine['trajectory'];end=fine['final_state']
    duration=lambda i:i['end'].time_s-i['start'].time_s
    rests=[];phases=[];walk_s=rest_s=0.;energy=0.
    for j,i in enumerate(tr):
        dt=duration(i)
        if i['mode']=='rest':rest_s+=dt
        else:walk_s+=dt
        energy+=i['power'].P_electric_W*dt/3600
        last=j==len(tr)-1
        if i['mode']=='rest' and (j==0 or tr[j-1]['mode']!='rest'):rests.append(dict(start=asdict(i['start']),end=None))
        if i['mode']=='rest' and (last or tr[j+1]['mode']!='rest'):rests[-1]['end']=asdict(i['end'])
        if last or (i['mode'],i['segment_index'],i['cycle_index'])!=(tr[j+1]['mode'],tr[j+1]['segment_index'],tr[j+1]['cycle_index']):
            phases.append(dict(cycle=i['cycle_index'],segment=i['segment_index'],mode=i['mode'],state=asdict(i['end'])))
    checks=check_simulation(case,c,fine,coarse_state,coarse_reason,adaptive.decisions)
    folder=out/'cases'/case['case_id'];folder.mkdir(parents=True,exist_ok=False)
    dump(folder/'config.json',dict(case,config=asdict(c)))
    fields=['interval','time_start_s','time_s','dt_s','mode','distance_m','elevation_m','ascent_m','fatigue','battery_Wh','metabolic_J',
            'walking_time_s','rest_time_s','segment_index','cycle_index','terrain_kind','slope_deg','riser_m','speed_m_s','speed_ratio','cadence_risers_min',
            'P_met_W','P_assist_W','P_electric_W','domain_status','model_version','source_ids','reasons','stop_reason']
    walk=rest=0.
    with gzip.open(folder/'trajectory.csv.gz','xt',encoding='utf-8',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=fields);writer.writeheader()
        for j,i in enumerate(tr):
            dt=duration(i);walk+=dt if i['mode']=='walk' else 0;rest+=dt if i['mode']=='rest' else 0
            state=asdict(i['end']);state.pop('time_s');seg=route[i['segment_index']];p=i['power']
            writer.writerow(dict(interval=j,time_start_s=i['start'].time_s,time_s=i['end'].time_s,dt_s=dt,mode=i['mode'],**state,
                                 walking_time_s=walk,rest_time_s=rest,segment_index=i['segment_index'],cycle_index=i['cycle_index'],terrain_kind=seg.kind,
                                 slope_deg=seg.slope_deg,riser_m=seg.riser_m if isinstance(seg,StairSegment) else '',speed_m_s=i['speed_m_s'],speed_ratio=i['speed_ratio'],cadence_risers_min=i['cadence_risers_min'],
                                 P_met_W=p.P_met_W,P_assist_W=p.P_assist_W,P_electric_W=p.P_electric_W,domain_status=p.domain_status,model_version=p.model_version,
                                 source_ids=json.dumps(p.source_ids),reasons=json.dumps(p.reasons),stop_reason=fine['stop_reason'] if j==len(tr)-1 else ''))
    dump(folder/'decisions.json',adaptive.decisions)
    dump(folder/'events.json',dict(initial_state=asdict(tr[0]['start']),final_state=asdict(end),stop_reason=fine['stop_reason'],
                                  rests=rests,phase_endpoints=phases,stop_segment_index=tr[-1]['segment_index'],stop_cycle_index=tr[-1]['cycle_index']))
    summary=dict(case_id=case['case_id'],person=case['person'],terrain=case['terrain'],initial_fatigue=case['initial_fatigue'],capacity_scale=case['capacity_scale'],
                 sensitivity_group=case.get('sensitivity_group','baseline'),rest_duration_s=rest_duration_s,recovery_half_time_s=log(2)/c.recovery_per_s,
                 stop=fine['stop_reason'],height_m=end.elevation_m,ascent_m=end.ascent_m,distance_m=end.distance_m,time_s=end.time_s,walking_time_s=walk_s,rest_time_s=rest_s,
                 rest_count=len(rests),fatigue=end.fatigue,battery_Wh=end.battery_Wh,metabolic_J=end.metabolic_J,consumed_Wh=energy,interval_count=len(tr))
    evidence=dict(summary=summary,checks=checks,coarse_final=asdict(coarse_state),final=asdict(end),
                  files={p.name:dict(sha256=sha(p),bytes=p.stat().st_size) for p in folder.iterdir()})
    dump(folder/'validation.json',evidence)
    print(case['case_id'],summary['stop'],round(end.ascent_m,2),round(end.time_s/3600,3),round(rest_s/60,2),all(checks.values()),flush=True)
    return evidence


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--manifest',type=Path,default=MANIFEST);parser.add_argument('--output',type=Path,default=OUT);parser.add_argument('--case-id')
    args=parser.parse_args();args.manifest=args.manifest.resolve();design=json.loads(args.manifest.read_text(encoding='utf-8'))
    cases=[c for c in design['cases'] if args.case_id is None or c['case_id']==args.case_id]
    if not cases:parser.error('Unknown case id')
    args.output.mkdir(parents=True,exist_ok=False)
    dump(args.output/'manifest.json',dict(design,cases=cases,count=len(cases)))
    # Preserve only inspected project source, never private data, environments or caches.
    files=[Path(__file__),ROOT/'code/exo/q1/energy_model.py',args.manifest]+[ROOT/'code/exo/q2'/name for name in
        ('simulator.py','recovery.py','threshold_rest.py','lookahead_rest.py','fixed_duration_rest.py','q1_adapter.py','fatigue_feedback.py','rest_mode.py','fatigue_speed.py','assistance_policy.py','route_api.py','validation_api.py')]
    sources={}
    for p in files:
        rel=p.relative_to(ROOT);dest=args.output/'source-snapshot'/rel;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,dest);sources[str(rel)]=sha(p)
    dump(args.output/'run-metadata.json',dict(python=platform.python_version(),dependencies='Python standard library only',random_seed='not applicable',approval=design.get('approval',APPROVAL),source_hashes=sources,command=sys.argv))
    evidence=[]
    for case in cases:evidence.append(run_case(case,args.output));gc.collect()
    with (args.output/'summary.csv').open('x',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(evidence[0]['summary']));w.writeheader();w.writerows(e['summary'] for e in evidence)
    report=dict(status='endurance-oriented simplified fatigue; constructed cases; not human calibration',case_count=len(evidence),
                checks_passed=sum(sum(e['checks'].values()) for e in evidence),checks_total=sum(len(e['checks']) for e in evidence),cases=evidence)
    dump(args.output/'report.json',report)
    assert report['checks_passed']==report['checks_total'],'Review failed checks before use'


if __name__=='__main__':main()
