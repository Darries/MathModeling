"""Geometry and fatigue-budget accounting of audited runs; no new simulation."""
import argparse,csv,gzip,json,math,hashlib
from pathlib import Path

def normalized_segment(segment):
    if 'riser_m' in segment:
        length=segment['riser_count']*math.hypot(segment['riser_m'],segment['tread_m'])
        return 'stairs',length,segment['direction']*segment['riser_m']/math.hypot(segment['riser_m'],segment['tread_m'])
    return ('level' if abs(segment['slope_deg'])<1e-12 else 'ramp'),segment['length_m'],math.sin(math.radians(segment['slope_deg']))

def remaining_profile(route,start,target):
    if not 0<=start<=target:raise ValueError('Require nonnegative ordered absolute distances')
    segments=[normalized_segment(s) for s in route];period=sum(x[1] for x in segments)
    if period<=0:raise ValueError('Positive route length required')
    chunks=[];cycle=int(start//period)
    while cycle*period<target-1e-8:
        pos=cycle*period
        for i,(kind,length,sin_slope) in enumerate(segments):
            left=max(start,pos);right=min(target,pos+length)
            if right-left>1e-8:chunks.append(dict(kind=kind,segment_index=i,cycle_index=cycle,start_m=left-start,end_m=right-start,length_m=right-left,ascent_m=max(0,(right-left)*sin_slope)))
            pos+=length
        cycle+=1
    assert abs(sum(x['length_m'] for x in chunks)-(target-start))<1e-6
    return chunks

def main():
    p=argparse.ArgumentParser();p.add_argument('--run',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    audit=json.loads((a.run/'export-audit.json').read_text());report=json.loads((a.run/'report.json').read_text());assert audit['passed'] and report['passed']
    rows=[];details=[];checks=[]
    for result in report['cases']:
        cid=result['summary']['case_id'];folder=a.run/'cases'/cid;r=json.loads((folder/'report.json').read_text());s=r['summary'];route=r['off_config']['route'];profile=remaining_profile(route,s['depletion_distance_m'],s['target_distance_m'])
        costs={k:dict(distance_m=0.,time_s=0.,fatigue_increment=0.,metabolic_J=0.) for k in ('ramp','stairs','level','rest')};last_kind=None
        with gzip.open(folder/'q3-trajectory.jsonl.gz','rt',encoding='utf-8') as f:
            for line in f:
                x=json.loads(line);kind='rest' if x['mode']=='rest' else normalized_segment(route[x['segment_index']])[0];v=costs[kind];first=x['start'];end=x['end'];dt=end['time_s']-first['time_s']
                v['distance_m']+=end['distance_m']-first['distance_m'];v['time_s']+=dt;v['fatigue_increment']+=end['fatigue']-first['fatigue'];v['metabolic_J']+=x['power']['P_met_W']*dt;last_kind=kind
        budget=1-float(s['fatigue_start']);used=sum(v['fatigue_increment'] for v in costs.values());remaining=budget-used
        own_checks=dict(distance=abs(sum(v['distance_m'] for v in costs.values())-s['distance_m'])<1e-6,time=abs(sum(v['time_s'] for v in costs.values())-s['since_depletion_s'])<1e-6,
            fatigue=abs(used-(s['fatigue_end']-s['fatigue_start']))<1e-9,margin=abs(remaining-s['fatigue_margin'])<1e-9,
            energy=abs(sum(v['metabolic_J'] for v in costs.values())-s['metabolic_J'])<1e-4,
            geometry=abs(sum(x['length_m'] for x in profile)-s['required_distance_m'])<1e-6)
        assert all(own_checks.values()),cid
        row=dict(case_id=cid,person=s['person'],terrain=s['terrain'],initial_fatigue=s['initial_fatigue'],capacity_scale=s['capacity_scale'],stop_reason=s['stop_reason'],fatigue_at_depletion=s['fatigue_start'],fatigue_budget=budget,fatigue_used=used,fatigue_remaining=remaining,
            required_distance_m=s['required_distance_m'],actual_distance_m=s['distance_m'],uncompleted_distance_m=s['required_distance_m']-s['distance_m'],end_terrain_kind=last_kind)
        for kind in ('ramp','stairs','level'):
            row[f'required_{kind}_m']=sum(x['length_m'] for x in profile if x['kind']==kind);row[f'required_{kind}_ascent_m']=sum(x['ascent_m'] for x in profile if x['kind']==kind)
            for k,v in costs[kind].items():row[f'actual_{kind}_{k}']=v
        levels=[x for x in profile if x['kind']=='level'];row['distance_to_first_level_m']=levels[0]['start_m'] if levels else ''
        rows.append(row);details.append(dict(summary=row,profile=profile,costs=costs));checks.append(own_checks)
    a.output.mkdir(parents=True,exist_ok=False)
    with (a.output/'factors.csv').open('x',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
    (a.output/'details.json').write_text(json.dumps(details,indent=2),encoding='utf-8')
    meta=dict(passed=True,cases=len(rows),checks_passed=sum(sum(c.values()) for c in checks),checks_total=sum(len(c) for c in checks),source_summary_sha256=hashlib.sha256((a.run/'summary.csv').read_bytes()).hexdigest(),script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),random_seed='not applicable',method='Saved geometry intersection and interval summation, not new simulation; no counterfactual beyond fatigue limit')
    (a.output/'verification.json').write_text(json.dumps(meta,indent=2),encoding='utf-8')
    lines=['# Q3续行机制核算（2026-12-05）','', '沿用已通过审计的33组结果，不更改模型，不重跑仿真。将剩余路程按地形拆分，并按实际轨迹核算疲劳增量。模型余量B=1-F_depletion，实际消耗D=F_end-F_depletion，末态余量=B-D。未到目标的案例不外推目标处疲劳。','', '| 案例 | 断电F | 模型余量 | 尚余坡道/m | 尚余台阶/m | 尚余平路/m | 实际续行/m | 停止地形 | 未走完/m |','|---|---:|---:|---:|---:|---:|---:|---|---:|']
    for x in rows:
        if x['stop_reason']!='fatigue_limit':continue
        lines.append(f"| {x['case_id']} | {x['fatigue_at_depletion']:.4f} | {x['fatigue_budget']:.4f} | {x['required_ramp_m']:.2f} | {x['required_stairs_m']:.2f} | {x['required_level_m']:.2f} | {x['actual_distance_m']:.2f} | {x['end_terrain_kind']} | {x['uncompleted_distance_m']:.2f} |")
    lines+=['', '休息点位置是解释结果的关键：既定协议只在指定平路段末端触发平台休息，而不是进入平路段便休息。有的未到达者已经走到平路，但在抵达指定点前疲劳触限。这是当前路线与休息点抽象的影响，不能解释为现实中平路不允许休息。此处仅识别边界，不擅自把休息点前移。','', '33个案例均有不同的Q2历史，断电位置和疲劳不是独立操控的因素。本核算解释路径和预算，不估计二者的独立因果效应，也不比较人群安全概率。','', f"全部{len(rows)}组、{meta['checks_passed']}/{meta['checks_total']}项分解核对通过。完整每组地形和消耗见factors.csv、details.json。"]
    (a.output/'REPORT.md').write_text('\n'.join(lines)+'\n',encoding='utf-8');print(json.dumps(meta));print('\n'.join(lines[4:10]))
if __name__=='__main__':main()
