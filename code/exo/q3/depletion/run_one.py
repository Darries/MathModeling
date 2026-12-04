"""Replay one approved Q2 depletion and Q3 continuation; output is never overwritten."""
import argparse,csv,json,gzip,hashlib,subprocess
from pathlib import Path
from dataclasses import asdict
from depletion_api import checkpoint_from_q2,next_platform_target,simulate_depletion,compare_transition_power,source_hashes,ROOT
from route_api import load_case,simulate_route

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,required=True);parser.add_argument('--baseline-summary',type=Path)
    args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=False)
    case=load_case('tourist-T0-F0.2')
    q2=simulate_route(case)
    commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    cp=checkpoint_from_q2(case,q2,source_commit=commit+' + reviewed working-tree implementation')
    target=next_platform_target(case,cp)
    print('Q2 replay',q2['summary'],flush=True)
    coarse=simulate_depletion(case,cp,dt_s=1);fine=simulate_depletion(case,cp,dt_s=.5)
    a=coarse['final_state'];b=fine['final_state'];tr=fine['trajectory'];s=cp['state']
    checks=dict(initial_state=not tr or asdict(tr[0]['start'])==s,
        state_continuity=all(tr[j]['end']==tr[j+1]['start'] for j in range(len(tr)-1)),
        all_off=all(x['power'].P_electric_W==0 and x['power'].P_assist_W==0 for x in tr),
        battery_zero=all(x['start'].battery_Wh==0 and x['end'].battery_Wh==0 for x in tr),
        metabolic_balance=abs(sum(x['power'].P_met_W*(x['end'].time_s-x['start'].time_s) for x in tr)-(b.metabolic_J-s['metabolic_J']))<1e-4,
        time_balance=abs(fine['summary']['walking_time_s']+fine['summary']['rest_time_s']-fine['summary']['since_depletion_s'])<1e-6,
        no_fatigue_overshoot=all(x['end'].fatigue<=1+1e-9 for x in tr),
        step_stop=coarse['stop_reason']==fine['stop_reason'],step_time=abs(a.time_s-b.time_s)<=1,
        step_ascent=abs(a.ascent_m-b.ascent_m)<=.2,
        not_censored=not fine['censored'],target_not_overshot=b.distance_m<=target['distance_m']+1e-6)
    if args.baseline_summary:
        old=next(r for r in csv.DictReader(args.baseline_summary.open(encoding='utf-8-sig')) if r['case_id']==case['case_id'])
        checks['q2_baseline_unchanged']=old['stop']==q2['stop_reason'] and all(abs(float(old[k])-q2['summary'][v])<1e-7 for k,v in [('time_s','time_s'),('ascent_m','ascent_m'),('fatigue','fatigue'),('battery_Wh','battery_Wh')])
    try:transition=compare_transition_power(case,cp)
    except ValueError:
        if cp['mode']!='rest':raise
        transition=dict(status='not_applicable_during_rest')
    report=dict(status='constructed case, numerical/interface checks only; not human validation',q2_summary=q2['summary'],checkpoint=cp,target=target,
        q3_summary=fine['summary'],final_state=asdict(b),target_reached=fine['target_reached'],fatigue_hit=fine['fatigue_hit'],censored=fine['censored'],
        fatigue_margin=fine['fatigue_margin'],transition_power=transition,checks=checks,passed=all(checks.values()),coarse_summary=coarse['summary'],
        source_hashes=source_hashes())
    for name,obj in [('case.json',case),('checkpoint.json',cp),('report.json',report)]:
        (args.output/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf-8')
    fields=['start','end','mode','power','segment_index','cycle_index','speed_m_s','speed_ratio','cadence_risers_min']
    with gzip.open(args.output/'q3-trajectory.jsonl.gz','wt',encoding='utf-8') as f:
        for x in tr:
            row={k:(asdict(x[k]) if k in ('start','end','power') else x[k]) for k in fields};f.write(json.dumps(row)+'\n')
    # A complete Q2 trajectory supports independent checkpoint extraction audits.
    with gzip.open(args.output/'q2-trajectory.jsonl.gz','wt',encoding='utf-8') as f:
        for x in q2['trajectory']:
            f.write(json.dumps({k:(asdict(v) if k in ('start','end','power') else v) for k,v in x.items()})+'\n')
    (args.output/'q2-context.json').write_text(json.dumps(dict(resume_context=q2['resume_context'],decision_log=q2['decision_log']),indent=2),encoding='utf-8')
    print(json.dumps(dict(q3=fine['summary'],target=target,target_reached=fine['target_reached'],transition_power=transition,checks=checks,passed=report['passed']),indent=2),flush=True)
    if not report['passed']:raise SystemExit('Review failed checks; results retained')

if __name__=='__main__':main()
