"""Summarize shared-task first-limit evaluation without inventing probabilities."""
import argparse,json,csv,collections
from pathlib import Path

def main():
    p=argparse.ArgumentParser();p.add_argument('--run',type=Path,required=True);a=p.parse_args();report=json.loads((a.run/'report.json').read_text());audit=json.loads((a.run/'export-audit.json').read_text());assert report['passed'] and audit['passed']
    rows=list(csv.DictReader((a.run/'missions.csv').open(encoding='utf-8-sig')))
    lines=['# 共同任务终点下的断电暴露（2026-12-05）','', '这一轮只读取原90组Q2轨迹，并关联已核验的Q3下一平台结果。没有修改公式、参数、平台位置，也没有新增人体仿真。450项评价来自相同90组的5个任务终点，不是450组独立实验。',
    '', '## 任务定义','', '任务为首次达到指定累计正爬升高度，不要求终点恰好位于平台。1000/2000/3000m用于首轮任务长度对照，4000/5000m为按相同间隔延长的压力对照，均属构造评价场景而非景区需求或人体能力标定。不同地形的任务高度相同，路长和台阶数可不同；第四问在相同地形与初态下比较策略，不能把相同爬升当作完全相同工作量。',
    '', '## 结果','', '| 目标爬升/m | 首限前到目标 | 目标前先疲劳 | 目标前先电空 |','|---|---:|---:|---:|']
    for target in report['targets_ascent_m']:
        subset=[r for r in rows if float(r['target_ascent_m'])==target];counts=collections.Counter(r['status'] for r in subset);lines.append(f"| {target:g} | {counts['target_before_limit']} | {counts['fatigue_before_target']} | {counts['battery_before_target']} |")
    lines+=['', '每行同样90组。上述计数是未加权构造情景覆盖，不是人群风险概率。没有同时到目标/触限或截尾；通用分类函数仍保留这些状态，不把它们混入“有余量完成”。',
    '', '## 如何连接第三问与第四问','',
    '电空暴露：当Q2首先电空且H_depletion < H_task时，记录battery_before_target。若先疲劳，保留fatigue_before_target，不能再伪造未来电空。若先到目标，即使无限路线后续会电空，本任务也不算途中断电。',
    '', '断电后果：仅对目标前电空行关联既有下一平台可达性、疲劳余量、距离缺口和同状态携带/失去助力功率差。4000m任务下12组提前电空，其中8组能到下一平台、4组不能；这并不证明8组能够完成4000m任务。下一平台是局部恢复节点，不等于任务终点。本轮不擅自把续行目标扩展到整个任务。',
    '', '到达任务者记录目标处时间、电量、疲劳、人体代谢能量、行走/休息时间与休息次数，供第四问同任务比较能耗、体能收益和电量储备。未到达者的目标状态留空，只报告实际首限状态与距任务的几何缺口；不能填入跨越疲劳上限后的预测。',
    '', '固定任务目标补齐的是“电量耗尽发生在任务之前还是之后”，未覆盖步态失配或关节过载。因此不能用本表单独断言第三问整体主导风险。后续应将该任务窗口提供给其他风险模块，在相同时间/路程覆盖内计算冲击能耗和力矩超限。',
    '', '## 数值与来源核验','', f"提取核对{report['checks_passed']}/{report['checks_total']}项通过；独立轨迹速率复核{audit['checks_passed']}/{audit['checks_total']}项通过，复核{audit['goal_states']}个实际到目标的状态。目标时刻用Q2原分段冻结速率区间内线性求交，休息不增加高程；不是跨路段光滑拟合。来源哈希、分析源码快照保留。无随机过程，分析仅标准库，图表需Matplotlib/Numpy。",'',
    '程序：mission_api.py为可调用的分类、周期几何与区间状态接口；evaluate_missions.py提取；audit_missions.py独立复核；plot_missions.py绘图；summarize_missions.py生成本说明。missions.csv为450行可交接表，完整判定见report.json。',
    '', '图注：每个人员场景45个案例，同一批案例重复用于各目标。绿色为先到目标，黄色为先疲劳，红色为先电空；是案例数，不是概率。4/5km为压力对照。',
    '', '正式论文与远程尚未更新；原Q2首次停止结果和已确认休息策略保持不变。']
    (a.run/'REPORT.md').write_text('\n'.join(lines)+'\n',encoding='utf-8');print(a.run/'REPORT.md')
if __name__=='__main__':main()
