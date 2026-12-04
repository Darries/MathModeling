"""OAT reruns of the shared model; full traces and explicit mission outcomes."""
import argparse,csv,gzip,json,hashlib,subprocess,sys,copy,gc,time
from pathlib import Path
from dataclasses import asdict
from concurrent.futures import ProcessPoolExecutor,as_completed
from depletion_api import ROOT,checkpoint_from_q2,simulate_depletion,compare_transition_power,source_hashes
from route_api import prepare_simulation
from validation_api import validate_case
from sensitivity_design import build_cases
from mission_api import classify_first_limit,task_distance,interpolate_walk

TARGETS=(1000,2000,3000,4000,5000)
STATE_FIELDS=('time_s','distance_m','elevation_m','ascent_m','fatigue','battery_Wh','metabolic_J')
def dump(path,obj):path.write_text(json.dumps(obj,indent=2),encoding='utf-8')
def trace(path,trajectory):
    fields=['time_start_s','dt_s','mode','segment_index','cycle_index','speed_m_s',*STATE_FIELDS,'P_met_W','P_assist_W','P_electric_W']
    with gzip.open(path,'xt',encoding='utf-8',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=fields);writer.writeheader()
        for x in trajectory:writer.writerow(dict(time_start_s=x['start'].time_s,dt_s=x['end'].time_s-x['start'].time_s,mode=x['mode'],segment_index=x['segment_index'],cycle_index=x['cycle_index'],speed_m_s=x['speed_m_s'],**asdict(x['end']),P_met_W=x['power'].P_met_W,P_assist_W=x['power'].P_assist_W,P_electric_W=x['power'].P_electric_W))

def worker(case,output,old,commit):
    folder=Path(output)/'cases'/case['case_id'];folder.mkdir(parents=True,exist_ok=False);dump(folder/'case.json',case)
    validation=validate_case(case,include_trajectory=True);refinements=[]
    while not validation['passed'] and set(validation['failed_checks'])<= {'step_stop','step_time','step_height'} and validation['timesteps_s'][1]>.125:
        refinements.append({k:v for k,v in validation.items() if k!='simulation'});dt=validation['timesteps_s'][1];del validation;gc.collect();validation=validate_case(case,coarse_dt_s=dt,fine_dt_s=dt/2,include_trajectory=True)
    q2=validation.pop('simulation');dump(folder/'q2-validation.json',dict(validation,refinements=refinements));assert validation['passed'],validation['failed_checks']
    cfg=q2['config'];end=q2['final_state'];tr=q2['trajectory'];summary=q2['summary'];initial=q2['initial_state']
    baseline_match=None
    if case['sensitivity_group']=='baseline':
        baseline_match=old['stop']==q2['stop_reason'] and all(abs(summary[k]-float(old[k]))<1e-7 for k in ('ascent_m','time_s','fatigue','battery_Wh'));assert baseline_match
    missions=[]
    for target in TARGETS:
        goal=None
        for interval in tr:
            s,e=interval['start'],interval['end']
            if e.ascent_m>=target-1e-8 and e.ascent_m>s.ascent_m:
                goal,_=interpolate_walk(asdict(s),asdict(e),target);break
        status=classify_first_limit(target,end.ascent_m,q2['stop_reason'],target_time_s=goal['time_s'] if goal else None,limit_time_s=end.time_s)
        if goal:assert abs(goal['distance_m']-task_distance(cfg['route'],target))<1e-4
        missions.append(dict(case_id=case['case_id'],baseline_case_id=case['baseline_case_id'],person=case['person'],terrain=case['terrain'],battery_mass_kg=cfg['device']['battery_mass_kg'],efficiency=cfg['device']['electromechanical_efficiency'],target_ascent_m=target,status=status,
            target_time_s=goal['time_s'] if goal else '',target_battery_Wh=goal['battery_Wh'] if goal else '',target_fatigue=goal['fatigue'] if goal else '',target_metabolic_J=goal['metabolic_J'] if goal else ''))
    trace(folder/'q2-trajectory.csv.gz',tr);dump(folder/'q2-context.json',dict(config=cfg,initial_state=initial,final_state=asdict(end),summary=summary,decision_log=q2['decision_log']))
    cp=checkpoint_from_q2(case,q2,source_commit=commit) if q2['stop_reason'] in ('battery_depleted','simultaneous') else None
    del q2,tr;gc.collect();q3checks={};q3summary=None;transition=None
    if cp:
        coarse=simulate_depletion(case,cp,dt_s=1);fine=simulate_depletion(case,cp,dt_s=.5);a=coarse['final_state'];b=fine['final_state'];steps=fine['trajectory']
        q3checks=dict(step_stop=coarse['stop_reason']==fine['stop_reason'],step_time=abs(a.time_s-b.time_s)<=1,step_ascent=abs(a.ascent_m-b.ascent_m)<=.2,
            initial_state=not steps or asdict(steps[0]['start'])==cp['state'],all_off=all(x['power'].P_electric_W==0 and x['power'].P_assist_W==0 for x in steps),not_censored=not fine['censored'],
            mass_retained=all(fine['config']['device'][k]==cfg['device'][k] for k in ('body_mass_kg','battery_mass_kg','mass_distribution_kg')),
            no_target_overshoot=b.distance_m<=fine['target']['distance_m']+1e-6,
            metabolic_balance=abs(sum(x['power'].P_met_W*(x['end'].time_s-x['start'].time_s) for x in steps)-fine['summary']['metabolic_J'])<1e-4)
        q3summary=dict(fine['summary'],target_reached=fine['target_reached'],fatigue_margin=fine['fatigue_margin'],required_distance_m=fine['target']['distance_m']-cp['state']['distance_m'])
        transition=compare_transition_power(case,cp) if cp['mode']=='walk' else dict(status='not_applicable_during_rest')
        dump(folder/'checkpoint.json',cp);trace(folder/'q3-trajectory.csv.gz',steps)
        dump(folder/'q3-context.json',dict(config=fine['config'],initial_state=cp['state'],final_state=asdict(b),summary=q3summary,checks=q3checks,transition_power=transition))
    row=dict(case_id=case['case_id'],baseline_case_id=case['baseline_case_id'],person=case['person'],terrain=case['terrain'],sensitivity_group=case['sensitivity_group'],initial_fatigue=case['initial_fatigue'],capacity_scale=case['capacity_scale'],battery_mass_kg=cfg['device']['battery_mass_kg'],initial_battery_Wh=cfg['initial_battery_Wh'],device_total_mass_kg=cfg['device']['body_mass_kg']+cfg['device']['battery_mass_kg'],efficiency=cfg['device']['electromechanical_efficiency'],q2_stop=summary['stop_reason'],q2_ascent_m=summary['ascent_m'],q2_time_s=summary['time_s'],q2_fatigue=summary['fatigue'],q2_battery_Wh=summary['battery_Wh'],q2_rests=summary['rest_count'],q2_dt_s=validation['timesteps_s'][1],q3_stop=q3summary['stop_reason'] if cp else '',platform_reached=q3summary['target_reached'] if cp else '',platform_margin=q3summary['fatigue_margin'] if cp else '',platform_unfinished_m=q3summary['required_distance_m']-q3summary['distance_m'] if cp else '',delta_carry_W=transition.get('delta_carry_W','') if transition else '',delta_loss_W=transition.get('delta_loss_W','') if transition else '')
    checks=dict(validation['checks'],**{'q3_'+k:v for k,v in q3checks.items()});checks['battery_mass_bookkeeping']=abs(sum(cfg['device']['mass_distribution_kg'].values())-row['device_total_mass_kg'])<1e-9;checks['battery_energy_density']=cfg['initial_battery_Wh']==180*cfg['device']['battery_mass_kg']
    if baseline_match is not None:checks['baseline_reproduced']=baseline_match
    answer=dict(summary=row,missions=missions,checks=checks,passed=all(checks.values()),refinement_count=len(refinements));dump(folder/'report.json',answer);return answer

def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--q2-run',type=Path,required=True);p.add_argument('--workers',type=int,default=3);p.add_argument('--smoke',action='store_true');a=p.parse_args()
    if not 1<=a.workers<=4:p.error('workers 1..4')
    design_path=ROOT/'code/exo/q2/configs/factorial90.json';design=json.loads(design_path.read_text());cases=build_cases(design)
    if a.smoke:cases=[cases[0]]
    for c in cases:prepare_simulation(c)
    old={r['case_id']:r for r in csv.DictReader((a.q2_run/'summary.csv').open(encoding='utf-8-sig'))};a.output.mkdir(parents=True,exist_ok=False)
    hashes=source_hashes()
    for path in [Path(__file__),Path(__file__).with_name('sensitivity_design.py'),Path(__file__).with_name('mission_api.py'),Path(__file__).with_name('explain_batch.py'),design_path]:hashes[str(path.relative_to(ROOT))]=hashlib.sha256(path.read_bytes()).hexdigest()
    for rel in hashes:
        dest=a.output/'source-snapshot'/rel;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/rel).read_bytes())
    commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip();dump(a.output/'manifest.json',dict(cases=cases,source_commit=commit,source_hashes=hashes,random_seed='not applicable',protocol='OAT: body/backpack, F0=.2,C=1, terrain/rest/assist unchanged; battery180Wh/kg, battery waist allocation; efficiency varied separately',targets_ascent_m=TARGETS))
    start=time.monotonic();results={};errors=[]
    with ProcessPoolExecutor(max_workers=a.workers) as pool:
        jobs={pool.submit(worker,c,str(a.output),old[c['baseline_case_id']],commit+' + recorded OAT runner'):c['case_id'] for c in cases}
        for job in as_completed(jobs):
            cid=jobs[job]
            try:results[cid]=job.result()
            except Exception as e:errors.append(dict(case_id=cid,error=repr(e)))
            print(f'{len(results)+len(errors)}/{len(cases)} {cid}',flush=True)
    ordered=[results[c['case_id']] for c in cases if c['case_id'] in results]
    for filename,rows in [('summary.csv',[r['summary'] for r in ordered]),('missions.csv',[m for r in ordered for m in r['missions']])]:
        if rows:
            with (a.output/filename).open('x',encoding='utf-8-sig',newline='') as f:w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
    report=dict(passed=not errors and len(ordered)==len(cases) and all(x['passed'] for x in ordered),case_count=len(ordered),expected_count=len(cases),errors=errors,checks_passed=sum(sum(r['checks'].values()) for r in ordered),checks_total=sum(len(r['checks']) for r in ordered),elapsed_s=time.monotonic()-start,cases=ordered)
    dump(a.output/'report.json',report);print(json.dumps({k:v for k,v in report.items() if k!='cases'}),flush=True)
    if not report['passed']:raise SystemExit('Review failed checks; outputs retained')
if __name__=='__main__':main()
