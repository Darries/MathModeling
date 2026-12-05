"""Report only completed and independently audited B sensitivity outputs."""
import argparse,csv,json,hashlib
from pathlib import Path

def main():
    p=argparse.ArgumentParser();p.add_argument('--run',type=Path,required=True);a=p.parse_args()
    report=json.loads((a.run/'report.json').read_text());audit=json.loads((a.run/'export-audit.json').read_text());assert report['passed'] and audit['passed']
    rows=list(csv.DictReader((a.run/'summary.csv').open(encoding='utf-8-sig')));assert len(rows)==36
    baselines={r['baseline_case_id']:r for r in rows if r['parameter_id']=='BASE'};assert len(baselines)==4
    effects=[];lines=['# B工作包疲劳与恢复敏感性测试','',
        '日期：2026-12-06。已实际运行；构造数值压力测试，不是人体参数标定。独立配置不修改基准源码或默认假设。',
        '',f"36个案例（4基准＋32扰动）通过{report['checks_passed']}/{report['checks_total']}项检查；4个基准与既有结果重现。独立导出区间审计{audit['interval_count']}个区间通过。每例含粗/细步长计算，必要时细化；36不等于仅36次积分调用。",'',
        '共同条件：游客/救援、T0/T4、F0=.2、C=1，电池2kg360Wh，原休息与助力规则不变。P02改变累积系数；P03改变恢复半时并换算速率。',
        '', '表中H是首次触限累计爬升，E=电空，F=疲劳到限；休息数是实际轨迹段计数。','']
    for bid,b in baselines.items():
        lines.extend([f"## {b['person']} / {b['terrain']}",'','| 参数 | 实际值 | H/m | 时间/h | 休息数 | 停止 | 相对基准H/% |','|---|---:|---:|---:|---:|---|---:|'])
        selected=[b]+[r for r in rows if r['baseline_case_id']==bid and r['parameter_id']!='BASE']
        for r in selected:
            pct=100*(float(r['q2_ascent_m'])/float(b['q2_ascent_m'])-1)
            stop='E' if r['q2_stop']=='battery_depleted' else 'F' if r['q2_stop']=='fatigue_limit' else r['q2_stop']
            val='0.008/min;20min' if r['parameter_id']=='BASE' else r['parameter_value']+r['parameter_unit']
            lines.append(f"| {r['parameter_id']} | {val} | {float(r['q2_ascent_m']):.2f} | {float(r['q2_time_s'])/3600:.3f} | {r['q2_rests']} | {stop} | {pct:+.2f} |")
            effects.append(dict(case_id=r['case_id'],baseline_id=bid,parameter_id=r['parameter_id'],factor=r['parameter_factor'],ascent_change_percent=pct,stop_changed=r['q2_stop']!=b['q2_stop'],rest_count_change=int(r['q2_rests'])-int(b['q2_rests'])))
        lines.append('')
    counts={k:sum(r['q2_stop']==k for r in rows) for k in sorted({r['q2_stop'] for r in rows})}
    lines.extend(['## 核验与解释边界','',f'全部36组停止原因：{counts}。这是预设案例计数，不是人群概率。',
        f"相对各自基准，{sum(e['stop_changed'] for e in effects)}个扰动案例改变首次停止原因。",'',
        'P03仅在休息时直接起作用，未发生休息的情景可能完全不变。平台阈值与前瞻决策可引起非单调变化，应结合decision_log核对休息次数与时机，不能据此断言恢复更快/体能更强反而有生理劣势。',
        '本轮不改变人体助力映射0.41，不替代A的P01核验；不包含C的Q4重优化，不宣称全模型稳健或正式安全通过。断电后续行仅针对实际电空案例；下一节点只作辅助后果。',
        '保留源码快照、输入哈希、每例配置、步长核验、Q2/Q3压缩轨迹、停止状态、休息日志、功率差和构造任务评价。missions.csv是同轨迹目标评价，不是额外独立试验。',
        '本次没有上传远程或改写论文。'])
    (a.run/'REPORT.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    with (a.run/'effects.csv').open('w',encoding='utf-8-sig',newline='') as f:w=csv.DictWriter(f,fieldnames=effects[0]);w.writeheader();w.writerows(effects)
    print(json.dumps(dict(cases=36,stop_counts=counts,stop_switches=sum(e['stop_changed'] for e in effects),baseline_reproduced=sum(r['checks'].get('baseline_reproduced',False) for r in report['cases']),intervals=audit['interval_count']),ensure_ascii=False))

if __name__=='__main__':main()
