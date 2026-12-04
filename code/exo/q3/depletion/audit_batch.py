"""Independent audit of saved intervals, with no simulator calls."""
import argparse,csv,gzip,json,math
from pathlib import Path

def audit(run):
    report=json.loads((run/'report.json').read_text());assert report['passed']
    details=[]
    for case_result in report['cases']:
        cid=case_result['summary']['case_id'];folder=run/'cases'/cid
        r=json.loads((folder/'report.json').read_text());case=json.loads((folder/'case.json').read_text());cp=json.loads((folder/'checkpoint.json').read_text());c=r['off_config']
        counts=0;previous=cp['state'];total_j=0.;walk=rest=0.;errors=[]
        def close(a,b,tol=1e-6):return abs(a-b)<=tol
        assert all(c['device'][k]==case['config']['device'][k] for k in ('body_mass_kg','battery_mass_kg','mass_distribution_kg'))
        with gzip.open(folder/'q3-trajectory.jsonl.gz','rt',encoding='utf-8') as f:
            for line in f:
                x=json.loads(line);s=x['start'];e=x['end'];power=x['power'];dt=e['time_s']-s['time_s'];counts+=1
                seg=c['route'][x['segment_index']];resting=x['mode']=='rest'
                expected_ds=0 if resting else x['speed_m_s']*dt
                grade_sin=(seg['direction']*seg['riser_m']/math.hypot(seg['riser_m'],seg['tread_m'])) if 'riser_m' in seg else math.sin(math.radians(seg['slope_deg']))
                expected_dz=expected_ds*grade_sin
                expected_f=s['fatigue']*math.exp(-c['recovery_per_s']*dt) if resting else s['fatigue']+dt*c['accumulation_per_s']*max((power['P_met_W']-c['resting_metabolic_W'])/c['reference_net_metabolic_W'],0)
                good=(s==previous and dt>=0 and power['P_electric_W']==0 and power['P_assist_W']==0 and abs(s['battery_Wh'])<=1e-8 and s['battery_Wh']==e['battery_Wh'] and close(e['distance_m']-s['distance_m'],expected_ds) and close(e['elevation_m']-s['elevation_m'],expected_dz) and close(e['ascent_m']-s['ascent_m'],max(expected_dz,0)) and close(e['fatigue'],expected_f,1e-8) and close(e['metabolic_J']-s['metabolic_J'],power['P_met_W']*dt,1e-6) and e['fatigue']<=1+1e-8)
                if not good:errors.append(counts)
                previous=e;total_j+=power['P_met_W']*dt
                if resting:rest+=dt
                else:walk+=dt
        assert previous==r['final_state'] and not errors,(cid,errors[:5])
        assert close(total_j,r['summary']['metabolic_J'],1e-4) and close(walk,r['summary']['walking_time_s']) and close(rest,r['summary']['rest_time_s'])
        details.append(dict(case_id=cid,intervals=counts,passed=True))
    answer=dict(passed=True,case_count=len(details),interval_count=sum(x['intervals'] for x in details),method='saved interval arithmetic: continuity, zero supply, geometric/fatigue/energy updates, retained mass, endpoint and summary reconciliation; no simulator calls',cases=details)
    (run/'export-audit.json').write_text(json.dumps(answer,indent=2),encoding='utf-8');return answer

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--run',type=Path,required=True);a=p.parse_args();r=audit(a.run);print(json.dumps({k:v for k,v in r.items() if k!='cases'}))
