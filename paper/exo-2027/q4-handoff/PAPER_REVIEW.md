# Q4 独立数学与证据审查

审查日期 2026-12-06。审查对象为团队纸稿中的 Q4、Q1–Q3 对 Q4 的依赖及全文衔接，冻结基准为 2026-12-05 集成实验和随后修正的关节证据审查。本文给出修复要求。本次仅新增审查报告，未修改论文源文件、模型、代码、配置和实验输出。

## 评审判断

**可以保留有限网格上的条件性数学比较。实际安全放行、采购承诺与实时预测能力均为 Unsupported。** 精确嵌套和联合穷举在同一非空有限可行域上同值。短预算比较结果受查询顺序影响。换电优于整机充电的方向在本次七个派发规则中一致，但净收益增量和备用电池数量均有变化，无法据此推广到未测试的到达过程。

源定位使用 [Q4 正文](Q4_MANUSCRIPT.tex)、[符号表](Q4_NOTATION.csv)、[参数登记](Q4_PARAMETER_REGISTRY.csv)、[证据矩阵](Q4_EVIDENCE_MATRIX.csv)、[集成运行清单](../../../results/exo/q4/EXO-Q4-integrated-2026-12-05/run_manifest.json)和[关节修正结果](../../../results/exo/q4/EXO-Q4-joint-evidence-corrected-2026-12-05/joint_gate/summary.json)。报告中 **I** 指该集成运行目录。图表来源以[图表索引](Q4_FIGURE_INDEX.md)为准。复核用只读 CSV 运算和内存中调用现有求解、派发函数。现场数据与完整物理模型重跑不在本次证据内。

## Critical

### Q4-R01 · Critical · Unsupported

- **File and Section** — [正文，Joint battery and policy selection 及 Fleet selection and scale](Q4_MANUSCRIPT.tex)，[关节审查](../../../results/exo/q4/EXO-Q4-joint-evidence-corrected-2026-12-05/joint_gate/summary.json)。
- **Original Claim or Equation** — 预算 65,000 元、服务比例下限 25% 的条件情景给出 7 台游客设备和 1 台救援设备。
- **Mathematical or Evidential Problem** — 作为现场采购或安全放行结论时，该方案所需的关节证据尚未达到准入条件。56 个设计正式状态均为待核验，112 次零助力文献迁移是压力测试。120 N·m 是项目比较约束，无法由其推出通用伤害率。
- **Supporting Evidence** — 正式通过数 0，25 个候选保留作条件比较。I/q45/experiment_status.csv 的 certified_admission 为 infeasible。路线适配表的救援条目也全为 pending。
- **Impact on Conclusions** — 条件配置仍可保留，真实安全服务能力、实际采购量及可执行救援保障为 Unsupported。此次未发现使条件 MILP 数值解本身失效的反例。
- **Required Correction** — 摘要、正文、图题和结论统一标出条件可行域及正式准入结果。正式安全核验须覆盖同一设备、策略、使用者、路线前缀及六个关节侧别通道；明确绝对净力矩和同步数据的最大采样空档。另行校核实际需求、价格、周转与救援能力。
- **Whether Recalculation Is Necessary** — 限定现有措辞不需要；取得新证据后须重筛合规路线并复算 Q4.5–Q4.6。

## Major

### Q4-R02 · Major · 已复现反例

- **File and Section** — [正文，Joint versus hierarchical search](Q4_MANUSCRIPT.tex)，[compare_joint_solvers.py](../../../code/exo/q4/compare_joint_solvers.py)，I/q43。
- **Original Claim or Equation** — 相同 10 次查询下，游客 S1–S3 领先 J1 和截断 S4；穷举 S4 与 J1 同值。
- **Mathematical or Evidential Problem** — 数值排名依赖访问序列和起点。统一查询上限只衡量给定缓存和运行协议的成本，全可行网格预先给出了归一化边界。完整搜索用时不能从缓存计时推导为端到端物理计算量。
- **Supporting Evidence** — 复现原顺序和仅逆转策略顺序的对照如下。两组完整 S4 与 J1 仍同值。既有初始化表中，游客三种顺序方法各自都存在可达到 0.662439 的完整搜索起点。
- **Impact on Conclusions** — 原 10 查询排名适用于其确定的顺序；一般性的联合或分层优越性为 Unsupported。有限网格的分块等价关系仍成立。
- **Required Correction** — 明确策略与电池访问序列、共同预算、返回值语义和归一化前置成本。报告每个预算下的原顺序、逆序及多起点分布。区分全程最优访问值与算法最终返回值；图表分别标注。
- **Whether Recalculation Is Necessary** — 是，使用冻结目标表重算 Q4.3，物理仿真无需重跑。

以下各格为返回的 J，依次对应 S1 / S2 / S3 / S4 / J1。空值表示该查询顺序暂未找到条件可行解。

| 查询上限 | 原策略顺序 | 逆转策略顺序 |
|---:|---|---|
| 5 | .338575 / .659309 / .338575 / — / .654967 | .338575 / .659309 / .338575 / — / .662439 |
| 10 | .659309 / .659309 / .659309 / .338090 / .654967 | .659309 / .659309 / .659309 / .111424 / .662439 |
| 15 | .659309 / .659309 / .659309 / .662439 / .662439 | .659309 / .659309 / .659309 / .563164 / .662439 |
| 28 | .659309 / .659309 / .659309 / .662439 / .662439 | .659309 / .659309 / .659309 / .662439 / .662439 |

复现时从 I/q43/utility_surface.csv 读取游客网格，保持初始设计为 2 kg、reference，保持升序质量。将策略列表的排序结果分别按原序及逆序传给 experiment，预算取 5、10、15、28。游客 1.6875 与 1.875 kg 的 early/reference 矩形混合差分独立复算为 0.1361129092。

### Q4-R03 · Major · 已复现反例

- **File and Section** — [正文，Operations and applicability](Q4_MANUSCRIPT.tex)，[operations.py](../../../code/exo/q4/operations.py:15)，I/q46/charging_vs_swapping.csv。
- **Original Claim or Equation** — 在假定派发过程下，换电的年服务量为 4,920，整机充电为 4,520，净收益差为 16,869.53 元/年。
- **Mathematical or Evidential Problem** — 同时到达的请求由路线名排序。竞争有限设备、工位及电池时，名字改变就会改变服务组合和收益。算法优化的是指定派发下的资源组合。
- **Supporting Evidence** — 使用原设备、路线数据、需求、价格、到达时刻和资源网格，独立改变且只改变并列到达的优先级，结果见下表。初审的 143,499.88 元可由种子 47 的优先级复现；直接反转路线名词典序得到 143,285.72 元。两种反转规则不得混用。
- **Impact on Conclusions** — 换电增益在这七个规则中为正，范围为 11,968.25–17,539.70 元/年。单点收益和 3 块备电池的配置无法概括这些测试。真实客流下能否保持该方向仍为 Unsupported。
- **Required Correction** — 发表采用的并列派发规则、资源上限和时间窗。补全同到达时刻排序对照，同时说明这不是跨所有排程的全局最优。
- **Whether Recalculation Is Necessary** — 是，复算 Q4.6 的派发与配置选择，Q4.2–Q4.5 不受此项敏感性测试影响。

| 并列到达优先规则 | 整机人次 / 净收益（元/年） | 换电人次 / 净收益（元/年） | 换电备电 | 换电增益（元/年） |
|---|---:|---:|---:|---:|
| 原路线名升序 | 4,520 / 130,201.80 | 4,920 / 147,071.33 | 3 | 16,869.53 |
| 路线名降序 | 4,470 / 131,317.47 | 4,820 / 143,285.72 | 4 | 11,968.25 |
| 旅行时间短的优先 | 4,470 / 131,317.47 | 4,820 / 143,285.72 | 4 | 11,968.25 |
| 旅行时间长的优先 | 4,420 / 129,531.63 | 4,920 / 147,071.33 | 3 | 17,539.70 |
| 随机路线优先序，种子 11 | 4,470 / 131,317.47 | 4,920 / 146,857.18 | 4 | 15,539.70 |
| 随机路线优先序，种子 29 | 4,470 / 131,317.47 | 4,820 / 143,285.72 | 4 | 11,968.25 |
| 随机路线优先序，种子 47 | 4,520 / 130,201.80 | 4,820 / 143,499.88 | 3 | 13,298.08 |

复现时使用 tourist-1.6875-early 的 I/q45/equipment_route_compatibility.csv、经济及派发配置。按规则给路线名添加两位优先序号，同时映射路线数据，但保持配置的原路线索引与需求向量配对。随机优先序从排序后的路线名用 Python 固定种子洗牌，每一组优先级在当次资源搜索中固定。分别调用 optimize 重选两种模式的设备、工位与备电数量。这是确定性的顺序敏感性实验。

### Q4-R04 · Major · Unsupported

- **File and Section** — [正文，Operations and applicability](Q4_MANUSCRIPT.tex)，[operations.py，policy_samples](../../../code/exo/q4/operations.py:143)，I/q46/maintenance_policy.csv。
- **Original Claim or Equation** — 电量裕度为剩余能量减去剩余预测用电，以其配合疲劳和关节状态发出预警。
- **Mathematical or Evidential Problem** — 参考轨迹用于构造预测，也提供终点电量。无能量折减时，裕度确切等于参考终点余电，存在代数自消。加入可用系数后只得到指定扣减压测。
- **Supporting Evidence** — 四个位置均为 58.4004606065 Wh。代码计算剩余用电为当前电量减终点电量；预测疲劳同样取参考终态。
- **Impact on Conclusions** — 现有输出支持预警条件的行为检查。实时预测精度、临界提前量与野外干预效益为 Unsupported。
- **Required Correction** — 定位为参考轨迹的警报逻辑试验。若需要预测能力，先固定预测器及预测时点，再在独立路线和载荷上用未来时段仿真结果检验误差。
- **Whether Recalculation Is Necessary** — 修改文字不需要；验证预测能力必须重新设计并运行独立预测实验。

### Q4-R05 · Major · 版本差异已核对

- **File and Section** — [主文稿](../main.tex)，[Q4 正文](Q4_MANUSCRIPT.tex)，I/run_manifest.json，修正版关节审查。
- **Original Claim or Equation** — 正文使用继承的动态模型与既有校验输出。
- **Mathematical or Evidential Problem** — 冻结运行和当前代码具有不同证据身份。全文摘要的 Q4、总验证和结论仍有待写内容，整体研究证据尚未闭环。
- **Supporting Evidence** — joint_optimization.py、compare_joint_solvers.py、deployment_milp.py 和 operations.py 的哈希与 I 一致；simulation.py、q3_screen.py、joint_route_adapter.py、run_all.py 不一致。Q4 仿真固定上游版本 b0b1aac、72852ca、cb9bf66。
- **Impact on Conclusions** — 用冻结 CSV 可复算现有数值。尚不能据此断言当前源码逐项再现所有原数值，也不能直接替换成最新 Q1–Q3 模型的结论。
- **Required Correction** — 在正文和附录建立冻结仿真、修正版关节审查和现行入口的版本映射。团队复核全文衔接后再完成摘要及公共验证章节。
- **Whether Recalculation Is Necessary** — 先读差异并运行最小回归。若共同任务、物理停止或候选筛选改变，按依赖重跑 Q4.2 至 Q4.6。

### Q4-R06 · Major · 冻结数据可复算，推广范围受限

- **File and Section** — [正文，Fleet selection and scale](Q4_MANUSCRIPT.tex)，[deployment_routes.py](../../../code/exo/q4/deployment_routes.py:20)，I/q45/experiment_status.csv。
- **Original Claim or Equation** — 参考 MILP 选择 303.75 Wh 早启游客设备；单游客设备类型与混合配置同值。
- **Mathematical or Evidential Problem** — 组合选择仅覆盖代表性子库。完整 Pareto 集以及三目标下被支配的设备未进入经济模型，后者仍可能有更低采购成本或更适合短线。MILP 的零间隙只能说明给定候选库及日程集合中的最优性。
- **Supporting Evidence** — 路线适配只从 representative_designs.csv 引入三类游客与两类救援设计。参考情景中 1.6875 kg/早启与下一单类型 1.875 kg/早启的年净收益仅差 **22.69 元**，年服务数都是 4,670。
- **Impact on Conclusions** — 当前设备首选在代表库内成立。采购选型对成本、客流或库扩展稳健的说法为 Unsupported。
- **Required Correction** — 在正文限定“代表库内”。如需比较选型稳健性，补齐近优、非代表候选的短中长路线数据，统一通行和核算口径，报告赢家及近优差值。
- **Whether Recalculation Is Necessary** — 收窄主张不需要；扩大选型结论须补齐路线库并复算 Q4.4–Q4.6。

### Q4-R07 · Major · 当前账目可加总，跨模块口径待对齐

- **File and Section** — [正文，Life-cycle cost and benefit、Fleet selection and scale、Operations and applicability](Q4_MANUSCRIPT.tex)，[lifecycle_economics.py](../../../code/exo/q4/lifecycle_economics.py:62)，[deployment_milp.py](../../../code/exo/q4/deployment_milp.py:95)，[operations.py](../../../code/exo/q4/operations.py:66)。
- **Original Claim or Equation** — 设备账按日期安排更换并计一次费用；投放和运维使用剩余循环准备金。
- **Mathematical or Evidential Problem** — Q4.4 使用更换时点的现金流折现，Q4.5/Q4.6 用累计使用强度减去首批电池的直线分摊抵扣。两种计量对同一工况可能不同。Q4.6 的默认救援采购额为 6,950 元，扰动游客设备体或电池价格时应说明这笔费用固定。
- **Supporting Evidence** — 参考设备成本分项独立加总为 4,316.30396 元/年，180 次服务的平衡租价为 23.97947 元。账内未发现直接重复加入电池更换成本。各模块循环抵扣、基础设施及资源定义见上述实现。
- **Impact on Conclusions** — 各模块原情景值可用。将设备单台账、投放净收益和运维净收益直接按同一成本模型比较，证据不足。
- **Required Correction** — 并列费用项、折现及损耗规则。用相同服务量、放电量、初始电池、备用包和寿命对算一个共同案例；若统一账本，再核对排名。
- **Whether Recalculation Is Necessary** — 披露原账边界不需要；跨模块排名或统一口径时需要。

### Q4-R08 · Major · 潜在边界错误，当前冻结结果未触发

- **File and Section** — [正文，Joint battery and policy selection 与 Fleet selection and scale](Q4_MANUSCRIPT.tex)，[joint_route_adapter.py](../../../code/exo/q4/joint_route_adapter.py:146)，[deployment_routes.py](../../../code/exo/q4/deployment_routes.py:37)。
- **Original Claim or Equation** — 同候选、同工况、全前缀证据决定关节判定，长路线兼容性取自 Q4.4 重放。
- **Mathematical or Evidential Problem** — 证据索引使用候选 ID、案例 ID、相位和步长，并校验结束时刻；接口仍允许改写人群和地形，索引没有绑定完整配置指纹。长线和救援分支将条件适配设为真并沿用历史关节状态，缺少对历史 fail 的明确拒绝。
- **Supporting Evidence** — 从代码可核对证据键及长线分支。当前长线、救援 CSV 没有 fail，故没有证据表明这一路径改变本轮配置。
- **Impact on Conclusions** — 当前结果可维持。日后输入实测或经批准的情景数据时，可能跨工况套用证据，或把已失败的候选带入条件投放库。
- **Required Correction** — 方案、轨迹前缀、上游版本和工况配置使用可复算的身份键。为历史 fail、前缀不一致、证据覆盖不足及同 ID 不同配置设置反例。长线、短线与救援统一准入判据。
- **Whether Recalculation Is Necessary** — 获准修代码后跑针对性测试。若现有准入状态改变，重算路线适配、MILP 和运维。

## Minor

### Q4-R09 · Minor · 数学定义可收紧

- **File and Section** — [正文，式 q4-control 和 q4-objectives](Q4_MANUSCRIPT.tex)，[checkpoint_contingency.py](../../../code/exo/q4/checkpoint_contingency.py:20)，[simulation.py](../../../code/exo/q4/simulation.py:139)。
- **Original Claim or Equation** — 分段控制律、到达电量和疲劳储备、首限高程。
- **Mathematical or Evidential Problem** — 文字解释了分支优先级，但分段条件仍有重叠。关节阈值应明确为绝对峰值。目标时点、疲劳上限、容差和截尾规则需在正文可定位。
- **Supporting Evidence** — 控制代码休息输出为零，行走按 if/elif 实现电量降额优先。检查点代码分别处理未达、储备不足和触限到达。Q4.4 旅行重放均复算出基准代谢减助力代谢等于节省 kJ 乘以 1000。
- **Impact on Conclusions** — 影响公式复现及边界解释。已有共同任务代谢差未发现量纲或配对矛盾。不同人群的分母与距离不能直接混比。
- **Required Correction** — 将上坡增益的条件写为行走且电量高于降额阈值。写明初始状态、目标前缀、同点到达、停止事件、时间截尾和容差。缺少共同任务结果时保留标识，禁止用提前终止的总能耗差代替节能。
- **Whether Recalculation Is Necessary** — 补定义不需要。如更改判定，先检验边界、等号、同时触限及 0.25 s 重放。

### Q4-R10 · Minor · 零工位超出当前网格

- **File and Section** — [operations.py，dispatch](../../../code/exo/q4/operations.py:15)，I/q46/operations.json。
- **Original Claim or Equation** — 运维派发在有限设备、工位及电池组下执行。
- **Mathematical or Evidential Problem** — 无设备与零需求可输出零服务，零工位配正需求时会访问空的工位堆。
- **Supporting Evidence** — 同一个合成短路线试验中，零设备和零需求各输出 0 次服务；一个设备、正需求、零工位触发 IndexError。当前配置工位从 1 起步。
- **Impact on Conclusions** — 当前运维结果不受影响。不能把工位方案外推到零。
- **Required Correction** — 明确工位搜索下界。若将来允许零工位，先定义零工位服务语义并补输入验证和边界测试。
- **Whether Recalculation Is Necessary** — 当前不需要。

## Editorial

### Q4-R11 · Editorial · 全文及图表口径

- **File and Section** — [Q4 图表索引](Q4_FIGURE_INDEX.md)，[摘要](../sections/00-abstract.tex)，[公共验证](../sections/03-validation.tex)，[结论](../sections/04-conclusion.tex)。
- **Original Claim or Equation** — 四张 Q4 图支撑前沿、搜索路径、投放权衡和目标工况比较。
- **Mathematical or Evidential Problem** — 图注应统一说明离散网格、收益单位和条件可行。ε 表示最高模型节能的要求比例，不能解释为净收益百分比、事故概率或连续响应曲线。公共章节仍有占位。
- **Supporting Evidence** — I/q45/deployment_tradeoff.csv 五个 ε 设置仅产生三组坐标。A/B/C 分别约为 283.51/321.92/357.24 MJ、139,207.95/139,154.80/110,242.98 元和 4,670/4,670/3,870 人次，可直接与图核对。四张图均对应正文论点。
- **Impact on Conclusions** — 风险主要在图义误读和全文未完成，现有四图均有可追溯用途。
- **Required Correction** — 图注写明数据状态、单位和条件。全文统一使用冻结数据对应的数值。经团队协调补全摘要、验证、结论和 AI 记录，并核验题面篇幅。
- **Whether Recalculation Is Necessary** — 不需要；正文数字或图源替换时重新核对。

## 修复队列与验收

1. **P0 · Q4-R01、R04** — 限定实际准入、采购与预测断言，保留条件情景结果。验收时查摘要、正文、结论和图注。
2. **P1 · Q4-R02、R03** — 加入查询与派发顺序敏感性。附冻结数据、顺序规则、种子、预算与返回值说明。验收以能复现原运行和反例、精确嵌套同值仍成立为准。
3. **P1 · Q4-R05–R08** — 对齐版本，明确选型库及三个经济模块的口径，给未来关节证据入口补反例。代码和计算修复另行确认。
4. **P2 · Q4-R09–R11** — 完成分支、单位、停止边界、图注及全文衔接。复查零工位是否仍为范围外，最后检查主文档编译和篇幅。
