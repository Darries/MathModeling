# 第二问程序交付入口（2026-12-03）

先读[模型说明](MODEL.md)，再读[接口与协作协定](INTERFACE.md)。[地形路线说明与图](../../../results/member-b-tests/EXO-Q2-HANDOFF_2026-12-03/terrain/README.md)。

当前参数：恢复半时20min、每次固定休息10min，0.80触发并保留指定平台前视检查；2kg/360Wh电池，净代谢反馈方案二。定位是未经目标人体标定的“耐力导向简化疲劳模型”，不是实测耐力损失比例。

## 队友如何运行

先保留/拉取仓库现有`code/exo/q1/energy_model.py`。新版交付包只分发Q2，不再包含重复Q1模型；`q1_adapter.py`是Q2适配层，仍需保留。兼容版本见[Q1-DEPENDENCY.md](Q1-DEPENDENCY.md)。

### 将测试当函数调用

```python
from route_api import load_case
from validation_api import validate_case, validate_cases, run_unit_tests

single = validate_case(load_case("rescue-T4-F0.2"))
print(single["passed"], single["failed_checks"], single["summary"])

batch = validate_cases([load_case("rescue-T4-F0.2"),
                        load_case("tourist-T4-F0.2")])
tests = run_unit_tests()
print(batch["passed_cases"], tests["tests_run"], tests["passed"])
```

与下方仿真API一样，根目录脚本需先将`code/exo/q2`加入sys.path。`validate_case`自动对照1s与.5s，返回16项检查，不写文件；可传`include_trajectory=True`额外返回simulation。`validate_cases`保留每例检查状态，输入错误会抛异常；`run_unit_tests`返回实际运行数量、失败/错误和日志。软件检查通过不等同人体模型已校准。示例：`python code/exo/q2/example_validation.py`。

### 在其他程序里直接调用函数

核心封装在[route_api.py](route_api.py)，不强制写文件。若脚本放在仓库根目录：

```python
import sys
sys.path.insert(0, "code/exo/q2")
from route_api import load_case, simulate_route

case = load_case("rescue-T4-F0.2")
result = simulate_route(case)
print(result["summary"])
trajectory = result["trajectory"]
final_state = result["final_state"]
stop_reason = result["stop_reason"]
```

也可直接执行`python code/exo/q2/example_api.py`。函数使用当前公开配置，不读本地实验结果。单次调用默认dt=.5s，不自动进行步长对照；需要自动对照和文件导出时使用下方批量入口。改参数请修改load_case返回的副本，不能把F0/C和累积率关联改漏；详见INTERFACE。

### 命令行运行并导出

在仓库根目录，Python 3.10+，仿真只用标准库：

```powershell
python code/exo/q2/run_current.py --case-id rescue-T4-F0.2 --output results/member-b-tests/my-q2-replay
```

输出目录必须不存在。默认配置[configs/current-small4.json](configs/current-small4.json)为已做当前参数小样本的4个核心场景，省略--case-id跑全部4例。人体体重、随身负重、设备、电池、地形、F0/C与策略均显式记录。

完整[configs/reference34.json](configs/reference34.json)提供34组设计，但当前20min/10min参数仅完成4组小样本，不能声称完整34组已运行。需要自行运行时：

```powershell
python code/exo/q2/run_current.py --manifest code/exo/q2/configs/reference34.json --output results/member-b-tests/my-q2-full34
```

统一核心是simulator.py的simulate；run_current.py与历史命名的run_fixed15min_cases.py只负责装配/导出，后者时长从配置读取，并非固定15min。

输出config、完整trajectory.csv.gz、初末状态/休息事件、平台决策、汇总、来源哈希和验证。终态记录F/E/距离/净高程/累计爬升，三类功率和时间单位见INTERFACE。源码快照可用于之后重放，模型假设变更须团队确认。

```powershell
python -m unittest discover -s code/exo/q2 -p 'test_*.py'
python code/exo/q2/verify_fixed15_exports.py --output results/member-b-tests/my-q2-replay
```

本次上传程序、配置、模型/协议、地形说明与图；实验表与轨迹不上传。第三问断电后另开情景及LaTeX正文尚未交付，不把零电量直接传给Q2续跑。AI辅助记录见[AI-USE-HANDOFF.md](AI-USE-HANDOFF.md)。

---

## 以下保留此前历史设计记录，参数与状态以本页上方为准

# 乙：第二问动态仿真接口

## 当前运行入口（2026-12-02）

当前定位为“耐力导向的简化疲劳模型”，已接入甲的Q1 energy_model；F不是已标定的耐力损失百分比。下方旧设计记录保留作历史，不能将其中“未接入”描述当成当前状态。

当前34组配置：`problem/EXO-Q2-CASES_2026-12-02/fixed15min-baseline34-manifest.json`。统一积分器仍为`simulator.py`的`simulate`；`run_fixed15min_cases.py`负责配置、能耗适配、休息策略、数值检查和导出，不实现第二套积分算法。

```powershell
python code/exo/q2/run_fixed15min_cases.py
python code/exo/q2/run_fixed15min_cases.py --case-id tourist-T0-F0.2 --output results/member-b-tests/replay-fixed15-tourist-T0
```

输出目录必须不存在，旧结果不会覆盖。默认批次033输出每例完整`.csv.gz`轨迹、配置、事件、决策与校验；字段单位和功率区间口径见该批次`DATA-DICTIONARY.md`，实际运行完成与检查以`report.json`为准，不能从本入口说明推定已成功完成。

本轮协议：指定平台、0.80触发并保留下一平台前视判断，每次休息900s；无固定恢复目标。恢复半时900s仍为未校准构造参数，无累计行走时间降低恢复速率的新项。设备电池2kg/360Wh，总设备6.5kg，助力5/20/23W。Q1的来源和外推标签原样保留，未声称模型已有人体标定。

此入口只完成Q2首次触限计算。Q3断电后分支与两份LaTeX正文仍是独立后续工作，不能把本轮轨迹导出当成Q3已交付。实际使用无第三方Python依赖。

## 以下为历史设计与演进记录

状态：基准结构已获用户同意，已实现标准库测试原型 simulator.py；未接入甲的正式能耗模型，不提供人体续航结果。先阅读 problem/EXO-Q2-PLAN_2026-12-02/README.md。

调用入口：simulate(config, energy_model, policy) -> result。具体类型见 simulator.py。energy_model(person, segment, device, state, mode, assist) 返回 Power；policy(state, segment, mode) 返回助力设置。

- config：人员体重与负重、设备本体与电池质量、效率、初始电量/疲劳、疲劳参数、路线、行走/休息计划、求解容差和最大时间；每项参数有来源或情景标签。
- energy_model：由乙用疲劳修正层包装甲的无疲劳基准，读取人员、当前路段、速度、设备、助力和疲劳，返回 P_met_W、P_assist_W、P_electric_W、domain_status、source_ids。休息模式也须明确耗电与代谢口径。
- policy：由丙传入的函数，读取当前状态与地形，返回助力设置。乙不另写优化器。
- result：状态轨迹、每步三类功率、停止事件、配置、模型版本、来源、数值诊断。停止原因为 battery_depleted、fatigue_limit、simultaneous、route_completed 或 time_limit；后两者不能误写最大续航。

轨迹列：time_s、distance_m、elevation_m、ascent_m、fatigue、battery_Wh、mode、P_met_W、P_assist_W、P_electric_W。累计代谢能量另按 J 记录。

接口的具体 Python 类型、台阶几何与甲的签名待对齐。没有甲的模型时仅可使用明确命名为 test_stub 的测试替身检查积分与事件，输出不得作为比赛结果。

## 运行和数值边界

仓库根目录运行 `python -m unittest discover -s code/exo/q2 -p test_simulator.py -v`。依赖仅 Python 标准库，实际使用 Python 3.15.2；未安装第三方依赖或执行外部 Skill 脚本。

行走使用步内冻结功率的一阶方法，休息疲劳用指数解析更新；截断步长对齐路段、休息切换和时间上限，首次阈值事件定位采用当前步冻结速率。反馈非线性情况下需通过减半步长验证精度，这不是自适应高阶求解器。事件同时性使用显式秒容差，输出保留实际停止状态，不为凑阈值改写状态。

支持连续坡道及StairSegment台阶等效几何；坡道速度来自路段，台阶速度由显式步频与几何导出，策略仅调整助力设置。定时休息以行走时间累计，休息后重新计时。甲负责无疲劳能耗、设备重量与机电效率；乙的反馈层只修正人体净运动代谢，随后用修正后净功率更新疲劳。详见 DECISION-FEEDBACK-02.md。超域输出会拒绝。Config 中疲劳参数、功率参考量、恢复率和所有时间控制均需显式指定；测试值仅为解析软件算例。

trajectory 中每条记录包含 start/end State、mode、Power 和 segment_index；无初始事件时区间连续，初始已触限则轨迹为空。result.final_state 始终保留起点或终点。累计代谢能量为 J；电量为 Wh。

本次没有承诺甲已接受 Python 签名。甲的实现交付后先做适配与共用算例检查，再供丙调用。

第三问断电后另从 battery_depleted 终态初始化扩展情景，不改第二问首次触限停止规则。其实现属于 code/exo/q3/depletion。

2026-12-02：方案二已由用户确认，反馈层与既有仿真共11项单元检查通过。g(F)形式与人体参数仍待核验。

台阶几何：StairSegment输入步高、踏面、级数、步频、跨级数及上下方向。甲回调必须按kind区分台阶能耗，不能直接套普通坡道公式。新增8项几何检查通过，总计19项；完整记录见 results/member-b-tests/EXO-Q2-003_2026-12-02/README.md。正式场景仍待审核。
