"""Deterministic dense sampling of continuous personal inputs on fixed T0."""
import argparse,copy,csv,hashlib,json,platform,shutil,time
from concurrent.futures import ProcessPoolExecutor,as_completed
from pathlib import Path
from validation_api import validate_case
ROOT=Path(__file__).resolve().parents[3]

def worker(case):
    result=validate_case(case)
    result['summary'].update(person=case['person'],terrain=case['terrain'],initial_fatigue=case['initial_fatigue'],capacity_scale=case['capacity_scale'])
    return result

def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--points',type=int,default=9);p.add_argument('--workers',type=int,default=3);a=p.parse_args()
    if not 3<=a.points<=21 or not 1<=a.workers<=4:p.error('points 3..21; workers 1..4')
    source=Path(__file__).parent/'configs/factorial90.json';base=json.loads(source.read_text(encoding='utf-8'));cases=[]
    for person in ('tourist','rescue'):
        template=next(c for c in base['cases'] if c['person']==person and c['terrain']=='T0' and c['initial_fatigue']==0 and c['capacity_scale']==1)
        for i in range(a.points):
            for j in range(a.points):
                f=round(.4*i/(a.points-1),12);c=round(.8+.4*j/(a.points-1),12);case=copy.deepcopy(template)
                case.update(case_id=f'{person}-T0-F{f:g}-C{c:g}',initial_fatigue=f,capacity_scale=c,sensitivity_group='continuous_input_grid')
                case['config'].update(initial_fatigue=f,accumulation_per_s=(.008/60)/c)
                cases.append(case)
    a.output.mkdir(parents=True,exist_ok=False)
    (a.output/'manifest.json').write_text(json.dumps(dict(status='Constructed sampling, not human calibration',points=a.points,count=len(cases),terrain='T0',protocol='All baseline assumptions unchanged; only F0 and C vary; C scales fatigue accumulation only',cases=cases),indent=2),encoding='utf-8')
    hashes={}
    for path in [source,ROOT/'code/exo/q1/energy_model.py']+list(Path(__file__).parent.glob('*.py')):
        rel=path.relative_to(ROOT);dest=a.output/'source-snapshot'/rel;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(path,dest);hashes[str(rel)]=hashlib.sha256(path.read_bytes()).hexdigest()
    start=time.monotonic();results={};errors=[]
    with ProcessPoolExecutor(max_workers=a.workers) as pool:
        jobs={pool.submit(worker,c):c['case_id'] for c in cases}
        for job in as_completed(jobs):
            cid=jobs[job]
            try:
                results[cid]=job.result()
                (a.output/(cid+'.json')).write_text(json.dumps(results[cid],indent=2),encoding='utf-8')
            except Exception as e:errors.append(dict(case_id=cid,error=repr(e)))
            print(f'{len(results)+len(errors)}/{len(cases)} {cid}',flush=True)
    ordered=[results[c['case_id']] for c in cases if c['case_id'] in results]
    with (a.output/'summary.csv').open('x',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=ordered[0]['summary'].keys());w.writeheader();w.writerows(r['summary'] for r in ordered)
    report=dict(passed=not errors and len(ordered)==len(cases) and all(r['passed'] for r in ordered),case_count=len(ordered),errors=errors,checks_passed=sum(sum(r['checks'].values()) for r in ordered),checks_total=sum(len(r['checks']) for r in ordered),elapsed_s=time.monotonic()-start,python=platform.python_version(),random_seed='not applicable',source_hashes=hashes,note='Complete intervals integrated for validation; per-point summary, checks, coarse endpoint and config retained. Full trajectories not exported; replay manifest with route_api.')
    (a.output/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report),flush=True)
    if not report['passed']:raise SystemExit('Review failed checks')
if __name__=='__main__':main()
