# Q3第一小问交付包 · 2026-12-05

本包量化断电后的被动负重代谢负担与助力损失；下一指定休息点可达性只作补充情景。不是第三问全部风险的最终结论。

## 先读什么
1. [论文初稿](../../../paper/exo-2027/q3-depletion-preview.pdf)：论文初稿。
2. [已确认协议](../../../code/exo/q3/depletion/PROTOCOL-2026-12-04.md)：已确认协议。
3. [程序接口](../../../code/exo/q3/depletion/README.md)、[任务接口](../../../code/exo/q3/depletion/MISSION-INTERFACE-2026-12-05.md)：函数调用和后续接口。
4. evidence：结果表、配置、验证报告和图；保留原文件名，映射见下文。

## 程序如何接手
程序已统一放在仓库根目录的 code 中，本交付目录不复制程序。更新仓库后，从仓库根目录运行以下命令。
Q2只有一个积分器 simulator.py，Q3调用它，不另建一套动态模型。
本交付目录不重复分发甲的Q1模型。须在仓库中保留 code/exo/q1/energy_model.py，版本哈希见 DEPENDENCIES.json；不一致先核对，不能静默复用旧检查点。
模拟和测试只用Python标准库；出图另需Matplotlib、NumPy。LaTeX预览用XeLaTeX及Times New Roman字体。无随机抽样，不涉及随机种子。

从合入后的仓库根目录执行（所有输出目录须不存在）：
```powershell
python -m unittest discover -s code/exo/q3/depletion -p 'test_*.py'
python code/exo/q3/depletion/run_one.py --output results/q3-new-single
python code/exo/q2/run_factorial90.py --output results/q2-new90 --workers 3
python code/exo/q3/depletion/run_batch.py --q2-run results/q2-new90 --output results/q3-new33
python code/exo/q3/depletion/run_sensitivity.py --q2-run results/q2-new90 --output results/q3-new36 --workers 3
```
单例用于快速验证调用；90组与36组为完整重放，耗时更长。完整轨迹未打包，可由程序重新生成；仅凭本包汇总表不能执行逐区间审计。

## 输入输出与对接
输入：人员体重/负重、初始疲劳F0与体能C、周期地形及休息节点、电池质量/容量、效率、助力规则；实际Q2断电检查点必须保留路线游标和全部状态。
API顺序：simulate_route → checkpoint_from_q2 → next_platform_target → simulate_depletion；compare_transition_power给同状态三种功率。
输出：初/末状态t(s)、E(Wh)、F、距离(m)、高程(m)、累计爬升(m)、累计代谢能(J)，目标位置、到达标记、停止原因、续行增量和最终疲劳余量；准确字段见 INTERFACE-DESIGN.md 与程序返回值。
丙在同一路线、同人员、同初始状态下评价同一个任务终点。不可将“到下一平台”当成“完成任务”，也不能将负重代谢指标当关节力矩或步态冲击。

## 结果及边界
- evidence/depletion33：原90组中实际电空的33组，29到平台、4疲劳先限；救援只有3个T1/C1.2样本，不能由条件筛选后计数比较人群安全概率。
- evidence/mechanism33：4个失败中2个已在平路但未到指定末端节点；保留此规则影响，未修改休息位置。
- evidence/missions450：同90条轨迹对5个构造目标的450次评价，不是450次新仿真。
- evidence/sensitivity36：36组单因素运行，电池质量与容量按180Wh/kg联动；不是全因子优化。
所有结果是耐力导向的简化模型情景；没有人体实验标定。高爬升结果不能用作现实能力承诺；未计入无依据的故障摩擦、下山、拆卸和换电。

## 本轮核验与审核
交付时重新运行Q3单元测试36项通过。既有报告记录33组495项检查、36组771项检查及各独立轨迹审计；这些是数值与实现核验，不是人体有效性证明。BUILD-REVIEW.md记录实际论文编译与页数。
团队下一步审核协议和解释，再由步态/关节模块补齐第三问综合风险；本包不指定未经确认的权重。本目录为本轮授权同步的交付版本。
MANIFEST-SHA256.json可核对文件完整性。源码原有许可证声明保留；本包不引入或执行外部Skills代码，也不另授予甲方模型许可。
