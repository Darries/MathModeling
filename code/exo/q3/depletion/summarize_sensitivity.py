"""Paired scenario effects and task outcomes from validated OAT runs."""
import argparse,csv,json,collections,hashlib
from pathlib import Path

def main():
    p=argparse.ArgumentParser();p.add_argument('--run',type=Path,required=True);a=p.parse_args();report=json.loads((a.run/'report.json').read_text());audit=json.loads((a.run/'export-audit.json').read_text());assert report['passed'] and audit['passed']
    rows=list(csv.DictReader((a.run/'summary.csv').open(encoding='utf-8-sig')));missions=list(csv.DictReader((a.run/'missions.csv').open(encoding='utf-8-sig')))
    bases={(r['person'],r['terrain']):r for r in rows if r['sensitivity_group']=='baseline'};effects=[]
    for r in rows:
        base=bases[r['person'],r['terrain']];h=float(r['q2_ascent_m']);h0=float(base['q2_ascent_m']);effects.append(dict(case_id=r['case_id'],person=r['person'],terrain=r['terrain'],group=r['sensitivity_group'],battery_mass_kg=r['battery_mass_kg'],efficiency=r['efficiency'],ascent_m=h,baseline_ascent_m=h0,ascent_change_pct=100*(h/h0-1),stop_changed=r['q2_stop']!=base['q2_stop'],stop=r['q2_stop']))
    with (a.run/'effects.csv').open('x',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=effects[0]);w.writeheader();w.writerows(effects)
    lines=['# Q3电池规格与机电效率：36组单因素筛查（2026-12-05）','', '模型公式、F0=.2、C=1、休息和助力策略均不改；取游客/救援×T0/T1/T4共6个环境。电池1/2/3/4kg按180Wh/kg配电量，重量计入腰部；效率.55/.60/.70另行变化。共用6个基准，实际36次仿真，不是全因子优化。','',f"数值检查{report['checks_passed']}/{report['checks_total']}通过，6个基准与旧90组完全重现。独立轨迹复核{audit['interval_count']}个区间通过。",'',
    '## 电池规格效应（效率0.60）','', '| 人员/地形 | 1kg/180Wh | 2kg/360Wh | 3kg/540Wh | 4kg/720Wh |','|---|---:|---:|---:|---:|']
    for person in ('tourist','rescue'):
        for terrain in ('T0','T1','T4'):
            subset=sorted([r for r in rows if r['person']==person and r['terrain']==terrain and float(r['efficiency'])==.6],key=lambda x:float(x['battery_mass_kg']))
            cells=[f"{float(r['q2_ascent_m']):.1f} ({'E' if r['q2_stop']=='battery_depleted' else 'F'})" for r in subset];lines.append('| '+person+'/'+terrain+' | '+' | '.join(cells)+' |')
    lines+=['', '表内为首次触限累计爬升/m；E电量耗尽、F疲劳到限。不是经人体标定的现实攀登能力。游客T0/T1受电量限制，增加规格延后触限；游客T4在2–4kg受疲劳限制，加重电池降低爬升；救援本轮C=1全部疲劳先触限，较轻电池表现更好。只是在这6类条件下观察到的规律。',
    '', '## 效率效应（2kg/360Wh）','', '| 人员/地形 | 0.55 | 0.60 | 0.70 |','|---|---:|---:|---:|']
    for person in ('tourist','rescue'):
        for terrain in ('T0','T1','T4'):
            subset=sorted([r for r in rows if r['person']==person and r['terrain']==terrain and float(r['battery_mass_kg'])==2],key=lambda x:float(x['efficiency']))
            lines.append('| '+person+'/'+terrain+' | '+' | '.join(f"{float(r['q2_ascent_m']):.1f} ({'E' if r['q2_stop']=='battery_depleted' else 'F'})" for r in subset)+' |')
    lines+=['', '机电效率只改变同机械助力所需的电功率，不改变.41的人体助力映射。游客T0/T1爬升随效率提高；游客T4和本轮救援因疲劳先触限，三档效率的最大爬升相同，电量储备仍可能不同。不能将其解释成提高效率普遍无价值。',
    '', '## 同任务评价','', '| 单因素配置 | 目标/m | 首限前到目标 | 先电空 | 先疲劳 |','|---|---:|---:|---:|---:|']
    task_counts=[]
    for group,levels in [('battery_mass_kg',(1,2,3,4)),('efficiency',(.55,.6,.7))]:
        for level in levels:
            subset_ids={r['case_id'] for r in rows if float(r[group])==level and (float(r['efficiency'])==.6 if group=='battery_mass_kg' else float(r['battery_mass_kg'])==2)}
            assert len(subset_ids)==6
            for target in (1000,2000,3000,4000,5000):
                count=collections.Counter(r['status'] for r in missions if r['case_id'] in subset_ids and float(r['target_ascent_m'])==target)
                assert sum(count.values())==6
                lines.append(f"| {group}={level:g} | {target} | {count['target_before_limit']} | {count['battery_before_target']} | {count['fatigue_before_target']} |")
                task_counts.append(dict(factor=group,level=level,target_ascent_m=target,counts=dict(count)))
    lines+=['', '各行是6个环境的案例数，不是人口概率；两个单因素表会重复展示共用基准，不合并为42组实验。1/2/3km是构造任务对照，4/5km是压力对照；所有任务高度均不代表实际运营需求。完整180行任务状态见missions.csv。',
    '', '## 断电后果与解释边界','', f"本轮{sum(r['q2_stop']=='battery_depleted' for r in rows)}组真实电空才计算关机续行，{sum(r['platform_reached']=='True' for r in rows)}组到下一平台、{sum(r['platform_reached']=='False' for r in rows)}组未到。不能因较重电池令更多案例改为先疲劳，就声称总体更安全；先电空的样本群也随规格变化，不能直接比较其条件到达率并作因果结论。",'',
    '电池规格变化同时改变电量和携带代价，不是纯电量效应。未改变电池能量密度、人体疲劳/恢复、休息点或助力指令；没有开展因素交互、联合最优、电池生命周期或临床安全验证。Q1既有坡道外推、台阶迁移和简化耐力假设仍适用；长时大爬升结果仅为模型条件输出，不作真实攀登建议。',
    '', '关键交接：以共同任务的提前断电/先疲劳、目标处电量与疲劳、最大爬升、局部平台后果共同判断。effects.csv按同一人员/地形列相对基准变化；不把各场景的变化平均成唯一敏感度排序。正式论文和远程尚未更新。']
    (a.run/'task-counts.json').write_text(json.dumps(task_counts,indent=2),encoding='utf-8');(a.run/'REPORT.md').write_text('\n'.join(lines)+'\n',encoding='utf-8');print(a.run/'REPORT.md')
if __name__=='__main__':main()
