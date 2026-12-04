"""Read saved Q2 trajectories at common ascent targets; link conditional Q3 outcomes."""
import argparse,csv,gzip,json,hashlib,collections,platform,math
from pathlib import Path
from mission_api import classify_first_limit,task_distance,interpolate_walk

FIELDS=('time_s','distance_m','elevation_m','ascent_m','fatigue','battery_Wh','metabolic_J')
def main():
    p=argparse.ArgumentParser();p.add_argument('--q2-run',type=Path,required=True);p.add_argument('--q3-run',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--targets',type=float,nargs='+',default=[1000,2000,3000]);a=p.parse_args()
    targets=tuple(sorted(set(a.targets))) # Task-length sensitivity, not population calibration.
    if not targets or any(not math.isfinite(t) or t<=0 for t in targets):p.error('Positive finite targets required')
    if a.output.exists():p.error('Output directory exists; choose a new directory')
    assert json.loads((a.q2_run/'report.json').read_text())['passed'] and json.loads((a.q3_run/'export-audit.json').read_text())['passed']
    original=list(csv.DictReader((a.q2_run/'summary.csv').open(encoding='utf-8-sig')));assert len(original)==90
    continuation={r['case_id']:r for r in csv.DictReader((a.q3_run/'summary.csv').open(encoding='utf-8-sig'))}
    rows=[];checks=[];hashes={}
    for index,old in enumerate(original):
        cid=old['case_id'];folder=a.q2_run/'cases'/cid;case=json.loads((folder/'config.json').read_text());events=json.loads((folder/'events.json').read_text());last=events['final_state']
        assert events['stop_reason']==old['stop'] and all(abs(last[k]-float(old[k]))<1e-7 for k in ('time_s','fatigue','battery_Wh','ascent_m'))
        wanted=[t for t in targets if t<=last['ascent_m']+1e-6];states={};evidence={};previous=events['initial_state']
        path=folder/'trajectory.csv.gz';hashes[cid]=hashlib.sha256(path.read_bytes()).hexdigest()
        with gzip.open(path,'rt',encoding='utf-8',newline='') as f:
            for raw in csv.DictReader(f):
                end={k:float(raw[k]) for k in FIELDS}
                for target in wanted:
                    if target not in states and end['ascent_m']>=target-1e-8 and end['ascent_m']>previous['ascent_m']:
                        assert raw['mode']=='walk'
                        states[target],fraction=interpolate_walk(previous,end,target)
                        evidence[target]=dict(source_interval=int(raw['interval']),fraction=fraction,walk_time_s=float(raw['walking_time_s'])-(end['time_s']-states[target]['time_s']),rest_time_s=float(raw['rest_time_s']))
                previous=end
                if len(states)==len(wanted):break
        assert len(states)==len(wanted)
        for target in targets:
            reached=target in states;state=states[target] if reached else last;distance=task_distance(case['config']['route'],target)
            status=classify_first_limit(target,last['ascent_m'],old['stop'],target_time_s=state['time_s'] if reached else None,limit_time_s=last['time_s'])
            row=dict(case_id=cid,person=old['person'],terrain=old['terrain'],initial_fatigue=float(old['initial_fatigue']),capacity_scale=float(old['capacity_scale']),target_ascent_m=target,target_distance_m=distance,status=status,
                target_reached_by_q2=reached,battery_before_target=status=='battery_before_target',fatigue_before_target=status=='fatigue_before_target',
                q2_first_limit=old['stop'],q2_limit_ascent_m=last['ascent_m'],evaluation_time_s=state['time_s'],evaluation_distance_m=state['distance_m'],evaluation_ascent_m=state['ascent_m'],evaluation_metabolic_J=state['metabolic_J'],evaluation_fatigue=state['fatigue'],evaluation_battery_Wh=state['battery_Wh'],
                target_time_s=state['time_s'] if reached else '',target_fatigue=state['fatigue'] if reached else '',target_battery_Wh=state['battery_Wh'] if reached else '',
                target_metabolic_J=state['metabolic_J'] if reached else '',target_walking_time_s=evidence[target]['walk_time_s'] if reached else '',target_rest_time_s=evidence[target]['rest_time_s'] if reached else '',target_rest_count=sum(x['start']['time_s']<state['time_s']-1e-8 for x in events['rests']) if reached else '',
                remaining_ascent_at_limit_m=max(0,target-last['ascent_m']),remaining_distance_at_limit_m=max(0,distance-last['distance_m']),
                source_interval=evidence[target]['source_interval'] if reached else '',interval_fraction=evidence[target]['fraction'] if reached else '',
                next_platform_reached_after_depletion='',next_platform_fatigue_margin='',next_platform_unfinished_m='',delta_carry_W='',delta_loss_W='')
            if status=='battery_before_target':
                q3=continuation[cid];row.update(next_platform_reached_after_depletion=q3['target_reached'],next_platform_fatigue_margin=q3['fatigue_margin'],next_platform_unfinished_m=float(q3['required_distance_m'])-float(q3['distance_m']),delta_carry_W=q3['delta_carry_W'],delta_loss_W=q3['delta_loss_W'])
            valid=dict(target_geometry=not reached or abs(distance-state['distance_m'])<1e-4,
                admissible_state=0<=state['fatigue']<=1+1e-8 and state['battery_Wh']>=-1e-8,
                classification=reached==(status.startswith('target_')),
                consequence_scope=(row['next_platform_reached_after_depletion']!='')==(status=='battery_before_target'))
            if reached:valid['time_balance']=abs(evidence[target]['walk_time_s']+evidence[target]['rest_time_s']-state['time_s'])<1e-6
            assert all(valid.values()),(cid,target,valid);checks.append(valid);rows.append(row)
        print(f'{index+1}/90 {cid}',flush=True)
    a.output.mkdir(parents=True,exist_ok=False)
    with (a.output/'missions.csv').open('x',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
    counts=[]
    for target in targets:
        for person in ('tourist','rescue'):
            subset=[r for r in rows if r['target_ascent_m']==target and r['person']==person];counts.append(dict(target_ascent_m=target,person=person,cases=len(subset),statuses=dict(collections.Counter(r['status'] for r in subset))))
    source_paths=[Path(__file__),Path(__file__).with_name('mission_api.py'),Path(__file__).with_name('explain_batch.py')]
    analysis_hashes={source.name:hashlib.sha256(source.read_bytes()).hexdigest() for source in source_paths}
    for source in source_paths:
        dest=a.output/'source-snapshot'/source.name;dest.parent.mkdir(exist_ok=True);dest.write_bytes(source.read_bytes())
    result=dict(passed=True,cases=90,evaluations=len(rows),targets_ascent_m=targets,checks_passed=sum(sum(c.values()) for c in checks),checks_total=sum(len(c) for c in checks),counts=counts,analysis_source_hashes=analysis_hashes,
        method='Read-only evaluation of saved piecewise-frozen Q2 walking intervals at first target crossing; no rerun, no physiology change; goal is ascent, not a platform',
        q3_scope='Next-platform consequence is attached only if depletion is before the mission target; it does not establish arrival at the mission target',
        random_seed='not applicable',python=platform.python_version(),source_summary_sha256=hashlib.sha256((a.q2_run/'summary.csv').read_bytes()).hexdigest(),trajectory_hashes=hashes,script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    (a.output/'report.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps({k:v for k,v in result.items() if k!='trajectory_hashes'}))
if __name__=='__main__':main()
