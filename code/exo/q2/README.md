# 乙：第二问动态仿真接口（设计稿）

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
