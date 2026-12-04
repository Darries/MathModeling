"""Independent arithmetic checks of all exported sensitivity intervals."""
import argparse,csv,gzip,json,math,hashlib
from pathlib import Path
from explain_batch import normalized_segment

def verify_trace(path,context):
    c=context['config'];previous=context['initial_state'];count=0;walk=rest=0.;fatigue_delta=0.;metabolic=0.
    for k in ('body_mass_kg','battery_mass_kg'):assert c['device'][k]>=0
    assert abs(sum(c['device']['mass_distribution_kg'].values())-c['device']['body_mass_kg']-c['device']['battery_mass_kg'])<1e-9
    with gzip.open(path,'rt',encoding='utf-8',newline='') as f:
        for r in csv.DictReader(f):
            state={k:float(r[k]) for k in previous};dt=float(r['dt_s']);p=float(r['P_met_W']);pa=float(r['P_assist_W']);pe=float(r['P_electric_W']);resting=r['mode']=='rest';count+=1
            _,_,sine=normalized_segment(c['route'][int(r['segment_index'])]);ds=0 if resting else float(r['speed_m_s'])*dt;dz=ds*sine
            expected_f=previous['fatigue']*math.exp(-c['recovery_per_s']*dt) if resting else previous['fatigue']+dt*c['accumulation_per_s']*max((p-c['resting_metabolic_W'])/c['reference_net_metabolic_W'],0)
            expected_pe=0 if not c['battery_enabled'] else (pa/c['device']['electromechanical_efficiency']+c['device']['auxiliary_W'])
            checks=[dt>=0,abs(float(r['time_start_s'])-previous['time_s'])<1e-7,abs(state['time_s']-previous['time_s']-dt)<1e-7,
                abs(state['distance_m']-previous['distance_m']-ds)<1e-6,abs(state['elevation_m']-previous['elevation_m']-dz)<1e-6,
                abs(state['ascent_m']-previous['ascent_m']-max(dz,0))<1e-6,abs(state['fatigue']-expected_f)<1e-8,
                abs(state['battery_Wh']-(previous['battery_Wh']-pe*dt/3600))<1e-7,abs(state['metabolic_J']-previous['metabolic_J']-p*dt)<1e-4,
                abs(pe-expected_pe)<1e-8,0<=state['fatigue']<=1+1e-8,state['battery_Wh']>=-1e-8]
            if not c['battery_enabled']:checks.extend([pa==0,pe==0,abs(state['battery_Wh'])<=1e-8])
            assert all(checks),(str(path),count,checks)
            if resting:rest+=dt
            else:walk+=dt
            metabolic+=p*dt;fatigue_delta+=state['fatigue']-previous['fatigue'];previous=state
    assert all(abs(previous[k]-context['final_state'][k])<1e-7 for k in previous)
    initial=context['initial_state'];final=context['final_state']
    assert abs(metabolic-(final['metabolic_J']-initial['metabolic_J']))<1e-3 and abs(walk+rest-final['time_s']+initial['time_s'])<1e-5
    return dict(intervals=count,passed=True)

def main():
    p=argparse.ArgumentParser();p.add_argument('--run',type=Path,required=True);a=p.parse_args();report=json.loads((a.run/'report.json').read_text());assert report['passed'];cases=[]
    for r in report['cases']:
        cid=r['summary']['case_id'];folder=a.run/'cases'/cid;results={}
        for prefix in ('q2','q3'):
            path=folder/(prefix+'-context.json')
            if path.exists():results[prefix]=verify_trace(folder/(prefix+'-trajectory.csv.gz'),json.loads(path.read_text()))
        cases.append(dict(case_id=cid,traces=results));print('Audited',len(cases),cid,flush=True)
    answer=dict(passed=True,case_count=len(cases),interval_count=sum(x['intervals'] for c in cases for x in c['traces'].values()),source_report_sha256=hashlib.sha256((a.run/'report.json').read_bytes()).hexdigest(),script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),method='Re-read all Q2/Q3 saved intervals; mass, electrical conversion, fatigue, time, route geometry and energy arithmetic; no simulator calls',cases=cases)
    (a.run/'export-audit.json').write_text(json.dumps(answer,indent=2),encoding='utf-8');print(json.dumps({k:v for k,v in answer.items() if k!='cases'}))
if __name__=='__main__':main()
