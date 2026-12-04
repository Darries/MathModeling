"""Run the approved full-factorial Q2 design via the existing exporter/integrator."""
import argparse,csv,json,hashlib,platform,shutil,subprocess
from concurrent.futures import ProcessPoolExecutor,as_completed
from pathlib import Path
from run_fixed15min_cases import run_case
from route_api import prepare_simulation
ROOT=Path(__file__).resolve().parents[3]

def worker(case,out):return run_case(case,Path(out))

def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--workers',type=int,default=3);args=p.parse_args()
 if not 1<=args.workers<=4:p.error('Use 1 to 4 workers')
 manifest=Path(__file__).parent/'configs/factorial90.json';design=json.loads(manifest.read_text(encoding='utf-8'));cases=design['cases']
 assert len(cases)==90 and len({c['case_id'] for c in cases})==90
 for case in cases:prepare_simulation(case)
 args.output.mkdir(parents=True,exist_ok=False)
 (args.output/'manifest.json').write_text(json.dumps(design,indent=2),encoding='utf-8')
 sources={}
 for source in [manifest,ROOT/'code/exo/q1/energy_model.py']+list(Path(__file__).parent.glob('*.py')):
  relative=source.relative_to(ROOT);dest=args.output/'source-snapshot'/relative;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,dest)
  sources[str(relative)]=hashlib.sha256(source.read_bytes()).hexdigest()
 meta=dict(python=platform.python_version(),dependencies='Python standard library only',workers=args.workers,random_seed='not applicable: deterministic',
  source_commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()+' + recorded factorial design/runner',source_hashes=sources)
 (args.output/'run-metadata.json').write_text(json.dumps(meta,indent=2),encoding='utf-8')
 evidence={};errors=[]
 with ProcessPoolExecutor(max_workers=args.workers) as pool:
  jobs={pool.submit(worker,c,str(args.output)):c['case_id'] for c in cases}
  for job in as_completed(jobs):
   cid=jobs[job]
   try:evidence[cid]=job.result()
   except Exception as error:errors.append(dict(case_id=cid,error=repr(error)))
   print('Progress',len(evidence)+len(errors),'/90',flush=True)
   with (args.output/'progress.jsonl').open('a',encoding='utf-8') as f:f.write(json.dumps(dict(case_id=cid,completed=len(evidence),errors=len(errors)))+'\n')
 ordered=[evidence[c['case_id']] for c in cases if c['case_id'] in evidence]
 if ordered:
  with (args.output/'summary.csv').open('x',encoding='utf-8-sig',newline='') as f:
   w=csv.DictWriter(f,fieldnames=list(ordered[0]['summary']));w.writeheader();w.writerows(x['summary'] for x in ordered)
 report=dict(status='Constructed scenarios, not human calibration',case_count=len(ordered),expected_case_count=90,errors=errors,
  checks_passed=sum(sum(x['checks'].values()) for x in ordered),checks_total=sum(len(x['checks']) for x in ordered),cases=ordered)
 report['passed']=not errors and len(ordered)==90 and report['checks_passed']==report['checks_total']
 (args.output/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
 print(json.dumps({k:v for k,v in report.items() if k!='cases'}),flush=True)
 if not report['passed']:raise SystemExit('Review errors or failed checks; outputs retained')

if __name__=='__main__':main()
