# Q3断电负担：首版接口（2026-12-04）

## 最新进展（2026-12-05，本地待团队审阅）

电池/效率首轮敏感性已完成：SENSITIVITY-PLAN-2026-12-05.md与SENSITIVITY-REVIEW-2026-12-05.md。36组771项检查、2245175个导出区间复核通过，6基准重现；Q3测试现36项。有效结果results/q3-oat36-20261205。新增run_sensitivity.py、audit_sensitivity.py、plot_sensitivity.py、summarize_sensitivity.py；不修改Q2主参数，未推送原始轨迹或写入正式论文。

共同任务终点评价已建立：见MISSION-INTERFACE-2026-12-05.md。从原90组轨迹提取1000/2000/3000m任务状态，另补4000/5000m长任务压力对照；不是修改Q2或新增人体参数。提供任务前电空、任务前疲劳、首限前到达及到目标时能耗/时间/电量/疲劳。450项评价、1959项提取检查和1563项独立核对通过。电空后果只对任务前电空者关联，下一平台到达不等于完成整个任务。含平路时序边界的测试现32项，任务高度为构造目标，不是景区运营建议。

机制解释已完成：见MECHANISM-REVIEW-2026-12-05.md。剩余地形与实际疲劳消耗33组198项核对通过，Q3测试现25项通过。4个未到案例中2个在台阶触限，2个已经进入平路但未到指定末端休息点。仅揭示规则边界，未修改已确认的休息位置。新增explain_batch.py（--run <33组目录> --output <新解释目录>）与plot_mechanism.py（--run <解释目录>）。

从90组Q2中选择33组实际电空案例，完整重放Q2断电状态并续行到下一平台；495/495项检查通过，独立导出审计48623个区间通过。游客26/30到达、4/30途中疲劳到限，救援3/3到达。救援均为T1、C=1.2条件，不能将这一条件筛选结果当作人群风险比较或安全概率。未更改数学参数。Q2原76项测试、Q3增至22项测试通过。

本地有效证据：results/q3-depletion-batch33-20261205-r4/REPORT.md、summary.csv、manifest.json、report.json、export-audit.json，以及cases下完整检查点/配置/导出轨迹。图为figures-r2/next-platform-outcomes.pdf。早期失败记录留存但不计入结果。

新增入口run_batch.py（--q2-run <原90组目录> --output <新目录>）、audit_batch.py/plot_batch.py/summarize_batch.py（--run <批量目录>）。续行API新增config只读输出以核验质量与关机配置，不改变计算。电空接受既有1e-8Wh容差，续行电量保持常量，电功率严格为0。原始批量轨迹未推送；本轮结果未写入正式论文结论。

## 已完成

用户已确认全关机、继续穿戴、继承Q2状态、前方下一平台为目标。已实现checkpoint_from_q2、next_platform_target、simulate_depletion、compare_transition_power。共用code/exo/q2/simulator.py的唯一积分器，Q2默认首次停止行为不变。

原Q2的76项回归测试通过；新增20项Q3测试通过。一个tourist-T0-F0.2重放案例与原Q2终点一致，续行13项检查及6项导出复核通过。结果仍为构造情景，非人体或设备标定。

## 文件

- PROTOCOL-2026-12-04.md：已确认数学与操作协议。
- INTERFACE-DESIGN.md：原设计及边界，阅读顶部首版实现范围。
- depletion_api.py：可调用API，不自动写文件。
- run_one.py：小样本重放与导出，输出目录必须不存在。
- test_restart.py、test_depletion_api.py：人工解析边界与接口测试。
- IMPLEMENTATION-RECORD.md：实际运行、结果位置与限制。

## 从仓库根目录运行

```powershell
python -m unittest discover -s code/exo/q2 -p 'test_*.py'
python -m unittest discover -s code/exo/q3/depletion -p 'test_*.py'
python code/exo/q3/depletion/run_one.py --output <新的本地输出目录>
```

仅Python标准库，不需要新安装依赖。确定性计算，无随机种子。run_one内默认重放游客T0、初始疲劳0.2；可选--baseline-summary指向此前Q2 summary.csv以核对旧终点。所用Q2案例为configs/current-small4.json。

调用顺序：load_case/ simulate_route生成新版Q2结果 → checkpoint_from_q2保存存档 → next_platform_target确定目标 → simulate_depletion续行。Q3脚本旁可直接导入depletion_api；其余位置应将本目录加入模块搜索路径。

注意：旧Q2结果未保存resume_context不能直接读档，需用当前程序重放；自定义助力策略尚未接入检查点协议。检查点绑定case与源码哈希，源码改变须重放，不可静默复用。

## 首版范围

仅支持下一指定平台，不自动进行更远任务、下山、拆卸、换电或提前断电情景。目标到达和疲劳同刻单独记录；时间保护为截尾，不能当作成功。E=0不表示设备质量为0。Q1不增加无依据故障摩擦。不能把人工构造的13/34计数当概率，也不能将疲劳余量称为临床安全余量。

首次验证数据留本地，尚未推送。结果与假设须由团队审核。
