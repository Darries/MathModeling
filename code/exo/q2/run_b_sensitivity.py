"""B-only P02/P03 OAT runner; reuses existing validated Q2/Q3 exporters."""
import argparse,copy,csv,hashlib,json,math,subprocess,sys,time
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor,as_completed
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'code/exo/q3/depletion'))
from run_sensitivity import worker,dump
from depletion_api import source_hashes
from route_api import prepare_simulation

DESIGN=ROOT/'code/exo/q2/configs/factorial90.json'
OLD=ROOT/'results/member-b-tests/EXO-Q3-DEPLETION-HANDOFF_2026-12-05/evidence/sensitivity36/summary.csv'

def build_cases(design):
    bases=[c for c in design['cases'] if c['terrain'] in ('T0','T4') and c['initial_fatigue']==.2 and c['capacity_scale']==1]
    assert len(bases)==4
    out=[]
    for base in bases:
        for param,factor in [('BASE',1)]+[(p,f) for p in ('P02','P03') for f in (.8,.9,1.1,1.2)]:
            case=copy.deepcopy(base);cfg=case['config'];case.update(baseline_case_id=base['case_id'],
                case_id=f"SENS001-B-{base['person']}-{base['terrain']}-{param}-{round(factor*100):03d}-v01",
                sensitivity_group='baseline' if param=='BASE' else param,parameter_id=param,parameter_factor=factor)
            if param=='P02':cfg['accumulation_per_s']*=factor
            if param=='P03':cfg['recovery_per_s']=math.log(2)/(1200*factor)
            case['parameter_value']=.008*factor if param=='P02' else (20*factor if param=='P03' else 1)
            case['parameter_unit']='/min' if param=='P02' else ('min' if param=='P03' else 'baseline')
            changed=[k for k in cfg if cfg[k]!=base['config'][k]]
            assert changed==(['accumulation_per_s'] if param=='P02' else ['recovery_per_s'] if param=='P03' else [])
            assert all(case[k]==base[k] for k in ('rest','speed_policy','platform_indices','assistance_mechanical_W'))
            assert math.isclose(cfg['accumulation_per_s'],.008/60*(factor if param=='P02' else 1),abs_tol=1e-15)
            assert math.isclose(cfg['recovery_per_s'],math.log(2)/(1200*(factor if param=='P03' else 1)),abs_tol=1e-15)
            out.append(case)
    assert len(out)==36 and len({c['case_id'] for c in out})==36
    return out

def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--workers',type=int,default=3);p.add_argument('--smoke',action='store_true');a=p.parse_args()
    if not 1<=a.workers<=3:p.error('workers 1..3')
    design=json.loads(DESIGN.read_text());cases=build_cases(design)
    if a.smoke:cases=[cases[0],cases[1],cases[-1]]
    for c in cases:prepare_simulation(c)
    old={r['baseline_case_id']:dict(stop=r['q2_stop'],**{k:r['q2_'+k] for k in ('ascent_m','time_s','fatigue','battery_Wh')}) for r in csv.DictReader(OLD.open(encoding='utf-8-sig')) if r['sensitivity_group']=='baseline'}
    assert all(c['baseline_case_id'] in old for c in cases)
    a.output.mkdir(parents=True,exist_ok=False)
    hashes=source_hashes()
    for f in [Path(__file__),ROOT/'code/exo/q3/depletion/run_sensitivity.py',ROOT/'code/exo/q3/depletion/mission_api.py',ROOT/'code/exo/q3/depletion/explain_batch.py',ROOT/'code/exo/q2/validation_api.py',DESIGN,OLD]:hashes[str(f.relative_to(ROOT))]=hashlib.sha256(f.read_bytes()).hexdigest()
    for rel in hashes:
        target=a.output/'source-snapshot'/rel;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes((ROOT/rel).read_bytes())
    commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    dump(a.output/'manifest.json',dict(cases=cases,source_commit=commit,source_hashes=hashes,random_seed='not applicable',protocol='EXO-SENS-001 B P02/P03 only; user authorized local test; perturbation is numerical stress range, not physiological calibration',smoke=a.smoke))
    results={};errors=[];start=time.monotonic()
    with ProcessPoolExecutor(max_workers=a.workers) as pool:
        jobs={pool.submit(worker,c,str(a.output),old[c['baseline_case_id']],commit+' + recorded B sensitivity runner'):c for c in cases}
        for job in as_completed(jobs):
            case=jobs[job]
            try:
                r=job.result();folder=a.output/'cases'/case['case_id'];ctx=json.loads((folder/'q2-context.json').read_text());cfg=ctx['config']
                r['summary'].update({k:case[k] for k in ('parameter_id','parameter_factor','parameter_value','parameter_unit')})
                r['summary'].update(accumulation_per_s=cfg['accumulation_per_s'],recovery_half_min=math.log(2)/cfg['recovery_per_s']/60)
                r['checks']['parameter_accumulation_applied']=cfg['accumulation_per_s']==case['config']['accumulation_per_s']
                r['checks']['parameter_recovery_applied']=cfg['recovery_per_s']==case['config']['recovery_per_s']
                r['passed']=all(r['checks'].values());dump(folder/'report.json',r);results[case['case_id']]=r
            except Exception as e:errors.append(dict(case_id=case['case_id'],error=repr(e)))
            print(f'{len(results)+len(errors)}/{len(cases)} {case["case_id"]}',flush=True)
    ordered=[results[c['case_id']] for c in cases if c['case_id'] in results]
    for name,rows in [('summary.csv',[r['summary'] for r in ordered]),('missions.csv',[m for r in ordered for m in r['missions']])]:
        if rows:
            with (a.output/name).open('x',encoding='utf-8-sig',newline='') as f:w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
    report=dict(passed=not errors and len(ordered)==len(cases) and all(r['passed'] for r in ordered),case_count=len(ordered),expected_count=len(cases),errors=errors,checks_passed=sum(sum(r['checks'].values()) for r in ordered),checks_total=sum(len(r['checks']) for r in ordered),elapsed_s=time.monotonic()-start,cases=ordered)
    dump(a.output/'report.json',report);print(json.dumps({k:v for k,v in report.items() if k!='cases'}),flush=True)
    if not report['passed']:raise SystemExit('Checks failed; retained for review')

if __name__=='__main__':main()
