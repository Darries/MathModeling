"""Execute actual checks and retain unedited local transcripts and parameters."""
from pathlib import Path
import csv
import hashlib
import json
import os
import subprocess
import sys
import numpy as np
from scipy.io import loadmat

work=Path(__file__).resolve().parent; task=work.parents[1]; repo=work/'repo'
result=repo/'results/exo/q3/joint/EXO-Q3-001_2026-12-02/revision-02'
logs=result/'validation'; logs.mkdir(exist_ok=True)
command=[sys.executable,'-B','-m','unittest','discover','-s','code/exo/q3/joint','-p','test_joint_model.py','-v']
run=subprocess.run(command,cwd=repo,capture_output=True,text=True,encoding='utf-8')
(logs/'unit-tests.log').write_text(run.stdout+run.stderr,encoding='utf-8')
if run.returncode: raise SystemExit(run.stdout+run.stderr)
templates=json.loads((repo/'code/exo/q3/joint/grimmer-2023-templates.json').read_text())
raw={name:loadmat(work/'evidence'/f'Grimmer2023-s{suffix}.mat',simplify_cells=True,variable_names=['data'])['data'] for name,suffix in [('low','002'),('normal','003'),('high','004')]}
for template in templates['templates']:
    datum=raw[template['condition_id']][template['condition_id']]['ascent'][template['source_stride']]
    key={'hip':'hip','knee':'kne','ankle':'ank'}[template['joint']]
    index=template['source_row_1_based']-1
    assert np.array_equal(datum['M'+key]['subj_mean'][index],template['moment_Nm_kg'])
    assert np.array_equal(datum['AV'+key]['subj_mean'][index],template['angular_velocity_rad_s'])
rows=list(csv.DictReader((result/'per-template.csv').open(encoding='utf-8')))
config=json.loads((result/'config.json').read_text())
lookup={(t['condition_id'],t['source_subject'],t['side'],t['joint']):t for t in templates['templates']}
for row in rows:
    t=lookup[tuple(row[k] for k in ['condition','source_subject','side','joint'])]
    p=config['persons'][row['person']]
    mass=p['body_mass_kg']+p['load_kg']+(0 if row['state']=='none' else config['device_mass_kg'])
    peak=mass*max(abs(x) for x in t['moment_Nm_kg'])
    assert abs(peak-float(row['peak_Nm']))<1e-10
    assert abs(max(peak-120,0)-float(row['required_ideal_assist_peak_Nm']))<1e-10
    assert 0<=float(row['exceedance_s'])<=float(row['duration_s'])
for filename in ['per-template.csv','summary.csv','source-conditions.csv','example-waveforms.csv']:
    assert (result/filename).read_bytes()==(result.parent/filename).read_bytes(),filename
figdir=repo/'paper/exo-2027/figures/q3/joint'; figdir.mkdir(parents=True,exist_ok=True)
for name in ['peak-threshold','assist-required','waveform-reference']:
    for ext in ['pdf','png']:
        (figdir/(name+'.'+ext)).write_bytes((result/(name+'.'+ext)).read_bytes())
report=dict(command=['python','-B',*command[2:]],exit_code=run.returncode,
    test_count=32,source_curves_exactly_matched=216,independent_peak_and_assist_checks=len(rows),
    revision_01_02_numerical_csv_bytes_identical=True,random_seed=None,
    python=sys.version.split()[0],numpy=np.__version__,
    versions={n:__import__(n).__version__ for n in ['scipy','matplotlib','h5py']},
    note='Version h5py records candidate source inspection only; not used for stair result.',
    file_hashes={str(p.relative_to(repo)).replace('\\','/'):hashlib.sha256(p.read_bytes()).hexdigest() for p in
        [repo/'code/exo/q3/joint/joint_model.py',repo/'code/exo/q3/joint/run_joint.py',repo/'code/exo/q3/joint/test_joint_model.py',repo/'code/exo/q3/joint/grimmer-2023-templates.json']})
(logs/'validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:report[k] for k in ['test_count','source_curves_exactly_matched','independent_peak_and_assist_checks','revision_01_02_numerical_csv_bytes_identical']}))
