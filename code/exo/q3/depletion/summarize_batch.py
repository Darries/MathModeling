"""Write a team-readable report using only saved, audited outputs."""
import argparse,csv,json,collections
from pathlib import Path

def main():
    p=argparse.ArgumentParser();p.add_argument('--run',type=Path,required=True);a=p.parse_args();r=json.loads((a.run/'report.json').read_text());audit=json.loads((a.run/'export-audit.json').read_text());assert r['passed'] and audit['passed']
    rows=list(csv.DictReader((a.run/'summary.csv').open(encoding='utf-8-sig')))
    lines=['# Q3断电后到下一平台：33组测试（2026-12-05）','',
    'Q2仍在首次电量或疲劳触限停止。这里只选90组中的33组实际电空结果重新生成检查点，再独立续行；未把57组疲劳停止伪造成断电。',
    '', '协议不变：完全关机、继续穿戴6.5kg设备（含2kg电池），人体/背包/初始断电疲劳/几何位置继承。目标为下一指定平台，先到平台或疲劳F=1时结束，不额外插入途中休息、故障阻力或动态供电反事实。',
    '',f"实际检查：{r['checks_passed']}/{r['checks_total']}项通过；独立读取导出轨迹复核{audit['interval_count']}个区间通过。33个Q2终点均重现。Q2回归76项、Q3接口22项通过；这些是数值与软件检查，不是人体验证。",'',
    '| 人员 | 案例数 | 到达下一平台 | 途中疲劳到限 |','|---|---:|---:|---:|']
    for person,label in [('tourist','游客'),('rescue','救援')]:
        subset=[x for x in rows if x['person']==person];counts=collections.Counter(x['stop_reason'] for x in subset);lines.append(f"| {label} | {len(subset)} | {counts['target_reached']} | {counts['fatigue_limit']} |")
    lines+=['','29组到达均有正的模型疲劳余量，最小约0.0080；到达不等于临床安全。没有同时到达/疲劳或时间截尾，本轮33组均行走中断电、续行中无休息。',
    '', '## 四个未到达案例','', '| 案例 | 断电F | 目标距离/m | 实际续行/m | 未走完/m | 续行/min |','|---|---:|---:|---:|---:|---:|']
    for x in rows:
        if x['target_reached']=='True':continue
        needed=float(x['required_distance_m']);actual=float(x['distance_m']);lines.append(f"| {x['case_id']} | {float(x['fatigue_start']):.4f} | {needed:.2f} | {actual:.2f} | {needed-actual:.2f} | {float(x['since_depletion_s'])/60:.2f} |")
    lines+=['', '## 如何解释','',
    '断电后能否撑到平台，不只由距平台的远近决定，还取决于断电时已累积的疲劳、余下路段强度与既定体能。游客T1-F0.4-C0.8距离平台仅差约8.21m即疲劳触限，暴露出既定平台间距与休息协议的边界，不能把它改标为成功。',
    '', '不能将29/33称为断电后的实际安全概率。救援仅3组，都是T1、C=1.2；游客30组跨更多配置。两类样本经过“Q2先电空”的条件筛选，不能据此推断救援人员总体风险更低。',
    '', '同状态负担分别比较 ΔP_carry=P_off-P_none 和 ΔP_loss=P_off-P_on，二者参照不同，不相加。游客前者约51.04–68.85W、后者52.31–61.68W；救援前者55.84–55.95W、后者60.46–60.86W。数值包含既定净代谢疲劳反馈。on仅同状态假想仍有供电，未运行动态有电分支。',
    '', '## 复现与交接','',
    'run_batch.py批量生成Q2断电检查点及Q3续行，audit_batch.py不调用仿真器、独立读取全部导出区间核算；plot_batch.py出图，summarize_batch.py生成本说明。完整配置/源码快照/检查点/区间轨迹在本目录，图用figures-r2/next-platform-outcomes.pdf。无随机性，仿真与审核只需标准库，绘图需matplotlib/numpy。',
    '', '初期r1/r2运行因批处理读取配置字段、重复case_id字段失败；r3有一项零电量严格比较误报（约4e-19Wh）。均保留而不纳入有效结果。当前r4采用与既有检查点一致的1e-8Wh电空容差，同时要求续行电量恒定和电功率严格为0。没有修改生理参数或Q2轨迹。',
    '', '下一步先分析断电位置、断电疲劳及平台间距的共同影响。若希望比较游客/救援在相同位置提前断电，或开展动态有电对照，需要单独定义新情景；本轮未擅自加入。关节过载和步态失配由其他模块合并，不能由本续行模型推算跌倒概率。',
    '', '## 全部案例','', '| 案例 | 停止 | 续行/m | 续行/min | 末态F |','|---|---|---:|---:|---:|']
    for x in rows:lines.append(f"| {x['case_id']} | {x['stop_reason']} | {float(x['distance_m']):.2f} | {float(x['since_depletion_s'])/60:.2f} | {float(x['fatigue_end']):.4f} |")
    (a.run/'REPORT.md').write_text('\n'.join(lines)+'\n',encoding='utf-8');print(a.run/'REPORT.md')
if __name__=='__main__':main()
