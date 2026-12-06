"""P01 Q2-only sensitivity; no implicit custom-policy Q3 restart."""
import sys,json,csv,copy,hashlib,subprocess,gc
from pathlib import Path
from dataclasses import asdict
from concurrent.futures import ProcessPoolExecutor,as_completed
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'code/exo/q3/depletion'))
from run_sensitivity import trace,dump
from validation_api import validate_case
from route_api import prepare_simulation
from assistance_policy import AssistancePolicy
from depletion_api import source_hashes
PROTOCOL=ROOT/'problem/EXO-SENS-001_2026-12-06/EXO-SENS-001_P01_B调用配置.json'
OUT=ROOT/'results/exo/sensitivity/EXO-SENS-001_2026-12-06/P01/full20-v02'
def worker(case,eta,baseline,old):
    folder=OUT/'cases'/case['case_id'];folder.mkdir(parents=True,exist_ok=False)
    policy=AssistancePolicy(**dict(baseline,mapping_efficiency=eta))
    v=validate_case(case,assistance_policy=policy,include_trajectory=True);ref=[]
    while not v['passed'] and set(v['failed_checks'])<={'step_stop','step_time','step_height'} and v['timesteps_s'][1]>.125:
        ref.append({k:x for k,x in v.items() if k!='simulation'});dt=v['timesteps_s'][1];del v;gc.collect()
        v=validate_case(case,coarse_dt_s=dt,fine_dt_s=dt/2,assistance_policy=policy,include_trajectory=True)
    q=v.pop('simulation');s=q['summary'];checks=dict(v['checks'])
    checks['policy_mapping']=policy.mapping_efficiency==eta
    if eta==.41:checks['baseline_reproduced']=s['stop_reason']==old['q2_stop'] and all(abs(s[k]-float(old['q2_'+k]))<1e-7 for k in ('ascent_m','time_s','fatigue','battery_Wh'))
    segments=prepare_simulation(case,assistance_policy=policy).config.route
    checks['mechanical_commands']=all(abs(x['power'].P_assist_W-policy(x['start'],segments[x['segment_index']],x['mode'])['mechanical_W'])<1e-8 for x in q['trajectory'])
    trace(folder/'q2-trajectory.csv.gz',q['trajectory'])
    dump(folder/'q2-context.json',dict(config=q['config'],initial_state=q['initial_state'],final_state=asdict(q['final_state']),summary=s,decision_log=q['decision_log']))
    dump(folder/'case.json',dict(case=case,assistance_policy=asdict(policy)))
    dump(folder/'q2-validation.json',dict(v,refinements=ref))
    row=dict(case_id=case['case_id'],baseline_case_id=case['baseline_case_id'],mapping_efficiency=eta,**{'q2_'+k:s[k] for k in ('stop_reason','ascent_m','time_s','distance_m','fatigue','battery_Wh','rest_count')})
    r=dict(summary=row,checks=checks,passed=all(checks.values()),q3_status='not_run_custom_restart_protocol_not_approved')
    dump(folder/'report.json',r);return r

def main():
    p=json.loads(PROTOCOL.read_text(encoding='utf-8-sig'));design=json.loads((ROOT/p['case_manifest']).read_text())
    bases=[c for c in design['cases'] if c['case_id'] in p['case_ids']];assert len(bases)==4
    old={r['baseline_case_id']:r for r in csv.DictReader((ROOT/'results/exo/sensitivity/EXO-SENS-001_2026-12-06/B/full36-v01/summary.csv').open(encoding='utf-8-sig')) if r['sensitivity_group']=='baseline'}
    jobs=[]
    for base in bases:
        for eta in p['proposed_mapping_efficiencies']:
            c=copy.deepcopy(base);c['baseline_case_id']=base['case_id'];c['case_id']=f"P01-{base['case_id']}-eta{eta:.3f}-v01";jobs.append((c,eta))
    assert len(jobs)==20
    OUT.mkdir(parents=True,exist_ok=False);hashes=source_hashes()
    for f in [Path(__file__),PROTOCOL,ROOT/p['case_manifest'],ROOT/'code/exo/q2/validation_api.py',ROOT/'code/exo/q3/depletion/audit_sensitivity.py']:
        hashes[str(f.relative_to(ROOT))]=hashlib.sha256(f.read_bytes()).hexdigest()
    for rel in hashes:
        target=OUT/'source-snapshot'/rel;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes((ROOT/rel).read_bytes())
    dump(OUT/'manifest.json',dict(source_commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),source_hashes=hashes,authorization='User authorized completing missing sensitivity tests on 2026-12-06; original proposal preserved',scope='P01 Q2 only, four reproduced baselines + sixteen perturbations; numerical stress not physiological calibration',random_seed='not applicable',cases=[dict(case=c,mapping_efficiency=e) for c,e in jobs]))
    results=[];errors=[]
    with ProcessPoolExecutor(max_workers=3) as pool:
        futures={pool.submit(worker,c,e,p['baseline'],old[c['baseline_case_id']]):c['case_id'] for c,e in jobs}
        for f in as_completed(futures):
            try:results.append(f.result())
            except Exception as e:errors.append(dict(case_id=futures[f],error=repr(e)))
            print(len(results)+len(errors),futures[f],flush=True)
    results.sort(key=lambda r:r['summary']['case_id'])
    if results:
        with (OUT/'summary.csv').open('x',encoding='utf-8-sig',newline='') as f:
            w=csv.DictWriter(f,fieldnames=results[0]['summary']);w.writeheader();w.writerows(r['summary'] for r in results)
    r=dict(passed=len(results)==20 and not errors and all(x['passed'] for x in results),case_count=len(results),errors=errors,checks_passed=sum(sum(x['checks'].values()) for x in results),checks_total=sum(len(x['checks']) for x in results),cases=results)
    dump(OUT/'report.json',r);print(json.dumps({k:v for k,v in r.items() if k!='cases'}),flush=True)
if __name__=='__main__':main()

