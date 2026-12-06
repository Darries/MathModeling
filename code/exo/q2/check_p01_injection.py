import json,sys,math
from pathlib import Path
sys.path.insert(0,'code/exo/q2')
from route_api import prepare_simulation
from assistance_policy import AssistancePolicy
from simulator import State
R=Path('results/exo/sensitivity/EXO-SENS-001_2026-12-06/P01/full20-v02')
p=json.load(open('problem/EXO-SENS-001_2026-12-06/EXO-SENS-001_P01_B调用配置.json',encoding='utf-8-sig'))
cases=json.load(open(p['case_manifest']))['cases'];checks=[]
for case in cases:
    if case['case_id'] not in p['case_ids']:continue
    default=prepare_simulation(case);cfg=default.config;s=State(0,0,0,0,.2,cfg.initial_battery_Wh,0)
    for seg in cfg.route:
        values=[]
        for eta in p['proposed_mapping_efficiencies']:
            pol=AssistancePolicy(**dict(p['baseline'],mapping_efficiency=eta));a=prepare_simulation(case,assistance_policy=pol)
            x=a.energy_callback(cfg.person,seg,cfg.device,s,'walk',pol(s,seg,'walk'));values.append((eta,x))
            if eta==.41:
                d=default.energy_callback(cfg.person,seg,cfg.device,s,'walk',default.assistance_callback(s,seg,'walk'));assert x==d;checks.append(True)
        e0,x0=values[0]
        for eta,x in values[1:]:
            assert x.P_assist_W==x0.P_assist_W and x.P_electric_W==x0.P_electric_W
            expected=x0.P_assist_W*(1/e0-1/eta)*(1+.1*s.fatigue)
            assert math.isclose(x.P_met_W-x0.P_met_W,expected,abs_tol=1e-8);checks.append(True)
r=dict(passed=True,checks=len(checks),method='Same-state actual Q1/Q2 callback comparison; default equals explicit .41; delta Pmet=Pa*(1/eta_low-1/eta_high)*(1+.1F); mechanical/electrical unchanged')
(R/'parameter-injection-audit.json').write_text(json.dumps(r,indent=2));print(r)
