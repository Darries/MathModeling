"""Replay actual Q2 depletion cases; continue the approved next-platform task."""
import argparse,csv,gzip,json,copy,subprocess,hashlib,time
from pathlib import Path
from dataclasses import asdict
from concurrent.futures import ProcessPoolExecutor,as_completed
from depletion_api import checkpoint_from_q2,next_platform_target,simulate_depletion,compare_transition_power,source_hashes,ROOT
from route_api import simulate_route

def worker(case,old,output,commit):
    q2=simulate_route(case);cp=checkpoint_from_q2(case,q2,source_commit=commit)
    q2_match=q2['stop_reason']==old['stop'] and all(abs(q2['summary'][k]-float(old[k]))<1e-7 for k in ('ascent_m','time_s','fatigue','battery_Wh'))
    coarse=simulate_depletion(case,cp,dt_s=1);fine=simulate_depletion(case,cp,dt_s=.5)
    start=cp['state'];end=asdict(fine['final_state']);tr=fine['trajectory'];target=fine['target']
    checks=dict(q2_endpoint_reproduced=q2_match,initial_state=not tr or asdict(tr[0]['start'])==start,
        state_continuity=all(tr[i]['end']==tr[i+1]['start'] for i in range(len(tr)-1)),
        fully_off=all(x['power'].P_electric_W==0 and x['power'].P_assist_W==0 for x in tr),
        zero_battery=all(abs(x['start'].battery_Wh)<=1e-8 and x['end'].battery_Wh==x['start'].battery_Wh for x in tr),
        metabolic_balance=abs(sum(x['power'].P_met_W*(x['end'].time_s-x['start'].time_s) for x in tr)-fine['summary']['metabolic_J'])<1e-4,
        time_balance=abs(fine['summary']['walking_time_s']+fine['summary']['rest_time_s']-fine['summary']['since_depletion_s'])<1e-6,
        no_fatigue_overshoot=all(x['end'].fatigue<=1+1e-9 for x in tr),
        step_stop=coarse['stop_reason']==fine['stop_reason'],step_time=abs(coarse['final_state'].time_s-end['time_s'])<=1,
        step_ascent=abs(coarse['final_state'].ascent_m-end['ascent_m'])<=.2,
        not_censored=not fine['censored'],target_not_overshot=end['distance_m']<=target['distance_m']+1e-6,
        mass_retained=fine['config']['device']['body_mass_kg']==q2['config']['device']['body_mass_kg'] and fine['config']['device']['battery_mass_kg']==q2['config']['device']['battery_mass_kg'],
        target_classification=fine['target_reached']==(abs(end['distance_m']-target['distance_m'])<1e-6))
    transition=compare_transition_power(case,cp) if cp['mode']=='walk' else dict(status='not_applicable_during_rest')
    summary=dict(person=case['person'],terrain=case['terrain'],initial_fatigue=case['initial_fatigue'],capacity_scale=case['capacity_scale'],
        q2_stop=q2['stop_reason'],depletion_time_s=start['time_s'],depletion_distance_m=start['distance_m'],depletion_ascent_m=start['ascent_m'],depletion_fatigue=start['fatigue'],depletion_mode=cp['mode'],
        target_distance_m=target['distance_m'],required_distance_m=target['distance_m']-start['distance_m'],target_reached=fine['target_reached'],positive_fatigue_margin=fine['target_reached'] and fine['fatigue_margin']>1e-9,
        fatigue_margin=fine['fatigue_margin'],fatigue_hit=fine['fatigue_hit'],censored=fine['censored'],**fine['summary'])
    if cp['mode']=='walk':summary.update(delta_carry_W=transition['delta_carry_W'],delta_loss_W=transition['delta_loss_W'])
    else:summary.update(delta_carry_W='',delta_loss_W='')
    folder=Path(output)/'cases'/case['case_id'];folder.mkdir(parents=True,exist_ok=False)
    for name,obj in [('case.json',case),('checkpoint.json',cp),('report.json',dict(summary=summary,passed=all(checks.values()),checks=checks,target=target,final_state=end,off_config=fine['config'],coarse_summary=coarse['summary'],transition_power=transition,q2_summary=q2['summary']))]:
        (folder/name).write_text(json.dumps(obj,indent=2),encoding='utf-8')
    with gzip.open(folder/'q3-trajectory.jsonl.gz','wt',encoding='utf-8') as f:
        for x in tr:f.write(json.dumps({k:(asdict(v) if k in ('start','end','power') else v) for k,v in x.items()})+'\n')
    return dict(summary=summary,passed=all(checks.values()),checks=checks)

def main():
    p=argparse.ArgumentParser();p.add_argument('--q2-run',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--workers',type=int,default=3);a=p.parse_args()
    if not 1<=a.workers<=4:p.error('workers 1..4')
    design=json.loads((ROOT/'code/exo/q2/configs/factorial90.json').read_text(encoding='utf-8'));old=list(csv.DictReader((a.q2_run/'summary.csv').open(encoding='utf-8-sig')))
    assert json.loads((a.q2_run/'report.json').read_text())['passed'] and len(old)==90
    selected={r['case_id']:r for r in old if r['stop']=='battery_depleted'};cases=[copy.deepcopy(c) for c in design['cases'] if c['case_id'] in selected];assert len(cases)==len(selected)==33
    a.output.mkdir(parents=True,exist_ok=False);commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    hashes=source_hashes();hashes[str(Path(__file__).relative_to(ROOT))]=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    for rel in hashes:
        dest=a.output/'source-snapshot'/rel;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/rel).read_bytes())
    (a.output/'manifest.json').write_text(json.dumps(dict(protocol='fully-off retained-mass next-platform v1; no new physiological assumptions',cases=cases,selection='actual battery_depleted cases in Q2 factorial90',count=len(cases),source_commit=commit,source_hashes=hashes,random_seed='not applicable'),indent=2),encoding='utf-8')
    started=time.monotonic();results={};errors=[]
    with ProcessPoolExecutor(max_workers=a.workers) as pool:
        jobs={pool.submit(worker,c,selected[c['case_id']],str(a.output),commit+' + recorded batch runner'):c['case_id'] for c in cases}
        for job in as_completed(jobs):
            cid=jobs[job]
            try:results[cid]=job.result()
            except Exception as e:errors.append(dict(case_id=cid,error=repr(e)))
            print(f'{len(results)+len(errors)}/{len(cases)} {cid}',flush=True)
    ordered=[results[c['case_id']] for c in cases if c['case_id'] in results]
    if ordered:
        with (a.output/'summary.csv').open('x',encoding='utf-8-sig',newline='') as f:
            w=csv.DictWriter(f,fieldnames=ordered[0]['summary'].keys());w.writeheader();w.writerows(r['summary'] for r in ordered)
    report=dict(passed=not errors and len(ordered)==len(cases) and all(r['passed'] for r in ordered),case_count=len(ordered),expected_count=len(cases),errors=errors,checks_passed=sum(sum(r['checks'].values()) for r in ordered),checks_total=sum(len(r['checks']) for r in ordered),elapsed_s=time.monotonic()-started,model_status='constructed endurance surrogate, not human/device validation',cases=ordered)
    (a.output/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps({k:v for k,v in report.items() if k!='cases'}),flush=True)
    if not report['passed']:raise SystemExit('Review failures; evidence retained')
if __name__=='__main__':main()
