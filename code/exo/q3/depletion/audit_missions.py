"""Reconcile extracted task states against saved interval rates, independently."""
import argparse,csv,gzip,json,hashlib,collections
from pathlib import Path

def main():
    p=argparse.ArgumentParser();p.add_argument('--run',type=Path,required=True);p.add_argument('--q2-run',type=Path,required=True);a=p.parse_args();report=json.loads((a.run/'report.json').read_text());assert report['passed']
    rows=list(csv.DictReader((a.run/'missions.csv').open(encoding='utf-8-sig')));groups=collections.defaultdict(list)
    for r in rows:groups[r['case_id']].append(r)
    total=states=0
    for cid,case_rows in groups.items():
        folder=a.q2_run/'cases'/cid;config=json.loads((folder/'config.json').read_text())['config'];path=folder/'trajectory.csv.gz'
        assert hashlib.sha256(path.read_bytes()).hexdigest()==report['trajectory_hashes'][cid]
        needed=collections.defaultdict(list)
        for r in case_rows:
            assert (r['battery_before_target']=='True')==(r['status']=='battery_before_target');total+=1
            if r['target_reached_by_q2']=='True':needed[int(r['source_interval'])].append(r)
        if not needed:continue
        with gzip.open(path,'rt',encoding='utf-8',newline='') as f:
            for interval in csv.DictReader(f):
                idx=int(interval['interval'])
                if idx not in needed:continue
                for r in needed.pop(idx):
                    t=float(r['target_time_s']);delta=float(interval['time_s'])-t;dt=float(interval['dt_s']);rate=config['accumulation_per_s']*max((float(interval['P_met_W'])-config['resting_metabolic_W'])/config['reference_net_metabolic_W'],0)
                    checks=[interval['mode']=='walk',-1e-8<=delta<=dt+1e-8,
                        abs(float(r['target_battery_Wh'])-(float(interval['battery_Wh'])+float(interval['P_electric_W'])*delta/3600))<1e-7,
                        abs(float(r['target_fatigue'])-(float(interval['fatigue'])-rate*delta))<1e-8,
                        abs(float(r['target_metabolic_J'])-(float(interval['metabolic_J'])-float(interval['P_met_W'])*delta))<1e-4,
                        abs(float(r['target_distance_m'])-(float(interval['distance_m'])-float(interval['speed_m_s'])*delta))<1e-4,
                        abs(float(r['target_walking_time_s'])+float(r['target_rest_time_s'])-t)<1e-6]
                    assert all(checks),(cid,r['target_ascent_m'],checks);total+=len(checks);states+=1
                if not needed:break
        assert not needed
    answer=dict(passed=True,cases=len(groups),evaluations=len(rows),goal_states=states,checks_passed=total,checks_total=total,method='Re-read source intervals; verify hashes and reconstruct E/F/J/distance from interval endpoint and rates; verify goal time partition. No simulator calls.')
    (a.run/'export-audit.json').write_text(json.dumps(answer,indent=2),encoding='utf-8');print(json.dumps(answer))
if __name__=='__main__':main()
