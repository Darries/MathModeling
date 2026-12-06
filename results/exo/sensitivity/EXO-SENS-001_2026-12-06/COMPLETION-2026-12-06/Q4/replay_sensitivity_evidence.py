"""Replay frozen decision evidence, comparing numerical rows without solver timing."""
import json,csv,math,hashlib
from pathlib import Path
from lifecycle_economics import evaluate,read,write
from operations import optimize
R=Path('results/exo/q4/EXO-Q4-integrated-2026-12-05')
O=Path('results/exo/q4/EXO-SENS-001-economic-replay-v02-20261206');O.mkdir(exist_ok=False)
settings=json.loads((R/'q44/economics.yaml').read_text());groups={}
for row in read(R/'q44/m0_route_inputs.csv'):
    r={k:(v=='True' if k=='certified' else v if k in ('design','person','roles','route','joint_status') else float(v)) for k,v in row.items()}
    groups.setdefault(r['design'],[]).append(r)
rows=[];checks=[]
for old in read(R/'q44/economic_sensitivity.csv'):
    p=dict(settings['scenarios']['reference']);p[old['parameter']]=int(float(old['value'])) if old['parameter'] in ('years','battery_EFC') else float(old['value'])
    out,account,_=evaluate(old['design'],groups[old['design']],p,settings['route_weights'],settings['reference_utilization'])
    checks.append(all(math.isclose(float(old[k]),out[k],rel_tol=1e-12,abs_tol=1e-7) for k in ('annual_cost_CNY','annual_net_CNY') if old[k]))
    rows.append(dict(old,replayed_annual_cost_CNY=out['annual_cost_CNY'],matched=checks[-1]))
write(O/'lifecycle_cost.csv',rows)
util=[]
for design,group in groups.items():
    for u in settings['utilizations']:
        out,_,_=evaluate(design,group,settings['scenarios']['reference'],settings['route_weights'],u);util.append(out)
write(O/'utilization.csv',util)
cfg=json.loads((R/'q46/operations.json').read_text());dep=json.loads((R/'q45/deployment.json').read_text());p=json.loads((R/'q45/economics.yaml').read_text())['scenarios']['reference'];original={}
for r in read(R/'q45/equipment_route_compatibility.csv'):
    if r['person']=='tourist':original.setdefault(r['design'],{})[r['route']]=dict(travel_h=float(r['travel_h']),electrical_Wh=float(r['electrical_Wh']),saved_kJ=float(r['saved_kJ'] or 0),nominal_Wh=float(r['nominal_Wh']),valid=r['conditional']=='True')
economic=[]
for old in read(R/'q46/economic_sensitivity.csv'):
    key=old['parameter'];v=float(old['test_value']);cp,cc=dict(p),dict(cfg)
    if key in ('body_CNY','rental_CNY'):cp[key]*=v
    elif key in ('years','battery_EFC'):cp[key]=int(v)
    elif key=='charge_time_multiplier':cp['charger_kW']/=v
    else:cc[key]=v
    row,_=optimize(original[old['design']],dep,cc,cp,old['mode'],key,old['design'])
    ok=all(math.isclose(float(old[k]),row[k],rel_tol=1e-12,abs_tol=1e-7) for k in ('annual_services','annual_net_CNY','annual_cost_CNY','initial_CNY'));checks.append(ok)
    economic.append(dict(parameter=key,test_value=v,matched=ok,**row))
write(O/'dispatch_economic.csv',economic)
comparisons={}
for folder,names in [('EXO-SENS-001-weights-replay-20261206',['utility_weight_sensitivity.csv','utility_surface.csv']),('EXO-SENS-001-review-replay-20261206',['query_sensitivity.csv','dispatch_sensitivity.csv'])]:
    prior=R/'q43' if 'weights' in folder else Path('results/exo/q4/EXO-Q4-review-sensitivity-2026-12-06')
    for name in names:
        a=read(Path('results/exo/q4')/folder/name);b=read(prior/name);ok=a==b;checks.append(ok);comparisons[name]=dict(rows=len(a),identical=ok)
r=dict(passed=all(checks),checks=len(checks),lifecycle_rows=len(rows),utilization_rows=len(util),dispatch_economic_rows=len(economic),comparisons=comparisons,source_commit='adb5b92bbb52d836d23fc55e0a995ac04f5f427e',new_dynamic_simulations=0,limitations='Frozen historical Q4 policies; conditional joint evidence remains pending. Replays are not new physical experiments.',input_sha256={str(f):hashlib.sha256(f.read_bytes()).hexdigest() for f in R.rglob('*') if f.is_file() and f.suffix in ('.csv','.json','.yaml')})
(O/'report.json').write_text(json.dumps(r,indent=2),encoding='utf-8');print(json.dumps({k:v for k,v in r.items() if k!='input_sha256'},indent=2));assert r['passed']

