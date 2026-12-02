"""Synthetic integration test; no physiological or endurance evidence."""
from pathlib import Path
from dataclasses import asdict, replace
from math import log, sin, radians, isclose, exp
import csv
import json
import hashlib
import platform
import html
from simulator import Config, Segment, Power, simulate

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / 'results/exo/q2/EXO-Q2-001_2026-12-02/revision-02'


def test_stub(person, segment, device, state, mode, assist):
    # Arbitrary deterministic inputs, deliberately not calibrated physiology.
    if mode == 'rest':
        return Power(78, 0, 5, 'in_domain', ('synthetic_test_stub',))
    met = {5: 200, 15: 300, 25: 400}[segment.slope_deg]
    return Power(met, 60, 100, 'in_domain', ('synthetic_test_stub',))


def points(result):
    rows = []
    for i, interval in enumerate(result['trajectory']):
        if i == 0:
            rows.append(dict(asdict(interval['start']), mode=interval['mode'],
                             segment_index=interval['segment_index'],
                             **asdict(interval['power'])))
        rows.append(dict(asdict(interval['end']), mode=interval['mode'],
                         segment_index=interval['segment_index'],
                         **asdict(interval['power'])))
    return rows


def svg_plot(cases, path):
    # Standalone vector plotting: each panel states units, thresholds and rest intervals.
    w, h = 1200, 1020
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">',
           '<rect width="100%" height="100%" fill="white"/>',
           '<g font-family="Arial,sans-serif" fill="#263746">',
           '<text x="60" y="35" font-size="23" font-weight="bold">Constructed-route software test</text>',
           '<text x="60" y="62" font-size="16">SYNTHETIC INPUTS — not human endurance predictions. Grey bands: rest.</text>']
    colors = ['#2E5D87', '#F8924C', '#EF6F6C']
    labels = ['Route completed', 'Battery depleted', 'Fatigue limit']
    panels = [('elevation_m', 'Elevation (m)', 160),
              ('battery_Wh', 'Battery energy (Wh)', 21),
              ('fatigue', 'Test fatigue state (dimensionless)', 1.05)]
    x0, width, ph, tmax = 90, 1040, 210, 720
    for j, (key, title, ymax) in enumerate(panels):
        top = 140+j*280
        X = lambda t: x0+width*t/tmax
        Y = lambda value: top+ph-ph*value/ymax
        out.append(f'<text x="{x0}" y="{top-18}" font-size="18">{title}</text>')
        for a,b in [(250,310),(560,620)]:
            out.append(f'<rect x="{X(a)}" y="{top}" width="{X(b)-X(a)}" height="{ph}" fill="#eceff1"/>')
        for k in range(5):
            value=ymax*k/4
            out.append(f'<path d="M {x0} {Y(value)} H {x0+width}" stroke="#dce2e6"/>')
            out.append(f'<text x="{x0-12}" y="{Y(value)+5}" text-anchor="end" font-size="13">{value:.2g}</text>')
        for t in range(0,721,120):
            out.append(f'<text x="{X(t)}" y="{top+ph+22}" text-anchor="middle" font-size="13">{t}</text>')
        if key=='fatigue':
            out.append(f'<path d="M {x0} {Y(1)} H {x0+width}" stroke="#75818a" stroke-dasharray="5 5"/>')
        for i,(name,result,rows) in enumerate(cases):
            coords=' '.join(f'{X(row["time_s"]):.3f},{Y(row[key]):.3f}' for row in rows)
            dash=['',' stroke-dasharray="9 5"',' stroke-dasharray="3 5"'][i]
            out.append(f'<polyline points="{coords}" fill="none" stroke="{colors[i]}" stroke-width="2.7"{dash}/>')
            final=rows[-1]
            out.append(f'<circle cx="{X(final["time_s"])}" cy="{Y(final[key])}" r="5" fill="{colors[i]}"/>')
        out.append(f'<text x="{x0+width/2}" y="{top+ph+46}" text-anchor="middle" font-size="15">Elapsed time (s)</text>')
    for i,label in enumerate(labels):
        x=85+i*360
        out.append(f'<path d="M{x} 94 h35" stroke="{colors[i]}" stroke-width="3"/><text x="{x+45}" y="100" font-size="15">{html.escape(label)}</text>')
    out.extend(['<text x="60" y="1000" font-size="14">Slope segments: 5°, 15°, 25°; 200 m each. Speed: 1 m/s. All three power inputs are artificial.</text>', '</g></svg>'])
    path.write_text('\n'.join(out),encoding='utf-8')


def main():
    OUT.mkdir(parents=True, exist_ok=False)
    base = Config(tuple(Segment(200, a, 1) for a in (5,15,25)),
                  {'mass_kg':65,'load_kg':2},
                  {'body_mass_kg':4.5,'battery_mass_kg':2,
                   'note':'test_stub ignores device and person mass'},
                  .1, 1, 20, True, 78, 200,
                  .0001, log(2)/120, 250, 60, 1, 2000, 1e-8)
    configs = dict(route_completed=base,
                   battery_depleted=replace(base,initial_battery_Wh=10),
                   fatigue_limit=replace(base,accumulation_per_s=.004))
    cases=[]
    checks={}
    for name,c in configs.items():
        result=simulate(c,test_stub,lambda *args:{'test_assist_W':60})
        rows=points(result)
        cases.append((name,result,rows))
        (OUT/f'{name}-config.json').write_text(json.dumps(asdict(c),indent=2),encoding='utf-8')
        with (OUT/f'{name}-trajectory.csv').open('w',newline='',encoding='utf-8') as f:
            writer=csv.DictWriter(f,fieldnames=rows[0].keys());writer.writeheader();writer.writerows(rows)
        checks[name+'_trigger']=result['stop_reason']==name
        checks[name+'_monotone_energy']=all(i['end'].battery_Wh<=i['start'].battery_Wh for i in result['trajectory'])
        checks[name+'_rest_stationary']=all(i['end'].distance_m==i['start'].distance_m for i in result['trajectory'] if i['mode']=='rest')
        checks[name+'_states_bounded']=all(0<=row['fatigue']<=1+1e-9 and row['battery_Wh']>=0 for row in rows)
    full=cases[0][1]['final_state']
    checks['completion_time_720s']=isclose(full.time_s,720,abs_tol=1e-7)
    checks['completion_distance_600m']=isclose(full.distance_m,600,abs_tol=1e-7)
    checks['height_geometry']=isclose(full.elevation_m,200*sum(sin(radians(a)) for a in (5,15,25)),abs_tol=1e-7)
    checks['electric_energy_balance']=isclose(full.battery_Wh,20-(600*100+120*5)/3600,abs_tol=1e-7)
    checks['metabolic_energy_balance']=isclose(full.metabolic_J,200*(200+300+400)+120*78,abs_tol=1e-6)
    # Independently calculate depletion time after 250s walk + 60s rest.
    expected_battery_time=310+(10*3600-250*100-60*5)/100
    checks['depletion_analytic']=isclose(cases[1][1]['final_state'].time_s,expected_battery_time,abs_tol=1e-7)
    # Independent piecewise solution includes the scheduled 60-second recovery.
    f_before_rest=.1+.004*(200-78)/200*200+.004*(300-78)/200*50
    f_after_rest=f_before_rest*exp(-log(2)/120*60)
    expected_fatigue_time=310+(1-f_after_rest)/(.004*(300-78)/200)
    checks['fatigue_analytic']=isclose(cases[2][1]['final_state'].time_s,expected_fatigue_time,abs_tol=1e-7)
    for name,c in configs.items():
        fine=simulate(replace(c,dt_s=.5),test_stub,lambda *args:{})
        coarse=next(r for n,r,rows in cases if n==name)
        checks[name+'_halved_step_same_event']=fine['stop_reason']==coarse['stop_reason']
        checks[name+'_halved_step_time']=isclose(fine['final_state'].time_s,coarse['final_state'].time_s,abs_tol=1e-7)
    summary={n:dict(stop_reason=r['stop_reason'],**asdict(r['final_state'])) for n,r,rows in cases}
    report=dict(data_status='SYNTHETIC SOFTWARE TEST ONLY',python=platform.python_version(),
                model='test_stub; no physiological calibration',
                checks=checks,summary=summary,
                source_hashes={n:hashlib.sha256(Path(__file__).with_name(n).read_bytes()).hexdigest()
                               for n in ('simulator.py','run_constructed_route.py')})
    (OUT/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    svg_plot(cases,OUT/'test-trajectories.svg')
    print(json.dumps(report,indent=2))
    if not all(checks.values()):raise AssertionError('See report.json')


if __name__=='__main__':main()
