"""Audit the 1,296 published-device reference rows by closed-form arithmetic."""
import csv
import hashlib
import json
from pathlib import Path

work = Path(__file__).resolve().parent
repo = work / 'repo'
code = repo / 'code/exo/q3/joint'
result = repo / 'results/exo/q3/joint/EXO-Q3-002_2026-12-02/revision-02'


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def read_csv(path):
    with path.open(encoding='utf-8', newline='') as stream:
        return list(csv.DictReader(stream))


devices = {item['id']: item for item in read_json(code/'device-references.json')['devices']}
cases = read_json(code/'joint-cases.json')
templates = {(row['condition_id'], row['source_subject'], row['joint'], row['side']): row
             for row in read_json(code/'grimmer-2023-templates.json')['templates']}
threshold = cases['threshold_Nm']
rows = read_csv(result/'device-reference-results.csv')
summaries = read_csv(result/'device-reference-summary.csv')
assert len(rows) == len(devices) * len(cases['persons']) * len(templates) == 1296
assert len(summaries) == 54
keys = set()
for row in rows:
    fields = ['device','person','condition','source_subject','joint','side']
    keys.add(tuple(row[key] for key in fields))
    device = devices[row['device']]
    person = cases['persons'][row['person']]
    mass = person['body_mass_kg'] + person['load_kg'] + device['worn_mass_kg']
    moment = templates[tuple(row[key] for key in fields[2:])]['moment_Nm_kg']
    minimum = mass*min(moment)
    maximum = mass*max(moment)
    lower, upper = device['bounds_Nm'][row['joint']]
    # Zero belongs to all three reference intervals. Each endpoint's distance
    # to the interval gives its unavoidable residual magnitude independently
    # of which feasible minimum-effort command the calculation chooses.
    assert lower <= 0 <= upper
    unavoidable = max(0, lower-minimum, maximum-upper)
    relaxed_pass = unavoidable <= threshold
    assert abs(float(row['unassisted_peak_Nm'])-max(-minimum,maximum))<1e-10
    assert abs(float(row['residual_excess_Nm'])-max(0,unavoidable-threshold))<1e-10
    assert (row['all_sampled_peak_constraints_satisfied']=='True') == relaxed_pass
assert len(keys) == len(rows)

for row in summaries:
    fields = ('device','person','condition','joint')
    group = [r for r in rows if all(r[k]==row[k] for k in fields)]
    assert len(group)==24
    peak = max(float(r['screen_reference_peak_Nm']) for r in group)
    assert peak == float(row['worst_screen_reference_peak_Nm'])

report_path = result/'report.json'
report = read_json(report_path)
for name, digest in report['sha256'].items():
    assert hashlib.sha256((code/name).read_bytes()).hexdigest()==digest
for name in ['device-reference-results.csv','device-reference-summary.csv']:
    earlier = read_csv(result.parent/name)
    current = read_csv(result/name)
    assert len(earlier)==len(current)
    for old,new in zip(earlier,current):
        old = {k.replace('best_peak_bound','screen_reference_peak'): v for k,v in old.items()}
        assert old==new

audit = dict(device_rows_verified=len(rows),summary_rows_verified=len(summaries),
             revision_01_02_same_values=True, check='endpoint distance to constant torque interval',
             scope='amplitude-only algebra, with source template mass scaling')
(result/'verification.json').write_text(json.dumps(audit,indent=2)+'\n',encoding='utf-8')
print(json.dumps(audit))
