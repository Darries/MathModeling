# 甲—乙—丙接口与交付协定（2026-12-03）

## 共同计算入口

推荐外部程序调用`route_api.load_case(case_id, manifest_path=None)`与`route_api.simulate_route(case, *, dt_s=.5, assistance_policy=None)`。前者返回可编辑的独立配置字典；后者在内存返回结果，不创建输出文件，且不修改输入配置。当前默认参数仍为20min半恢复时间、10min休息。

返回字典保留底层`final_state`（State对象）、`stop_reason`、完整`trajectory`，并增加`summary`（普通字典）、`config`、`initial_state`和`decision_log`。单个trajectory区间中的start/end为State，power为Power对象，访问如`step['end'].fatigue`。需要JSON时用dataclasses.asdict转换这些对象，不能假设整个结果已经是JSON字符串。

自定义助力通过`assistance_policy(state, actual_segment, mode)`传入，返回含`mechanical_W`及`mapping_efficiency`的字典；actual_segment已应用疲劳减速。回调须为无副作用函数，前视会在预测状态上额外调用，不可在回调中累计实际耗电或计数当真实步数。该接口没有暗中优化策略或改变人体方程，不能将自定义电机命令自动认定为已获安全验证。

共享装配函数`prepare_simulation`同时被公开API与批量导出入口使用；唯一积分器仍为下面的simulate。函数调用不自动做1s/.5s误差检查，批量导出入口会做。API保持起点初始化和Q2首限边界，尚不是Q3状态重启接口。

唯一积分器是`simulator.py`中的`simulate(config, energy_model, policy, *, rest_after_segments=None, extrapolation_approval=None, speed_ratio_model=None, repeat_route=False, node_rest_model=None)`。不另建丙专用续航公式。运行入口`run_current.py`把公开配置、甲的能耗适配、疲劳反馈、休息协议、检查和导出接起来；脚本名`run_fixed15min_cases.py`为历史名，时长实际从配置读取，当前默认10min。

Config/Segment/StairSegment/State/Power在simulator.py。Python调用时让`code/exo/q2`在模块搜索路径中；无需安装包或复制公式。

```python
from simulator import simulate
# callbacks与Config参考run_fixed15min_cases.run_case的构造
result = simulate(config, energy_callback, assist_callback,
                  repeat_route=True, node_rest_model=rest_callback,
                  speed_ratio_model=motion_callback,
                  extrapolation_approval=explicit_approval)
```

## 模块边界

甲：维护无疲劳energy_model；人体质量、随身负重、设备与电池质量、安装分布和效率分开；返回人体/机械/电功率及来源。乙：维护一次性疲劳修正、F/E/位置演化、速度反馈、恢复、平台协议、首次停止定位及记录。丙：可改变候选助力、电池等输入调用同一接口，比较结果；不可另造与甲乙不一致的能耗或续航算法。

改参数时维护关联：电池容量=能量密度×电池质量×初始SOC，总设备质量/安装分布同步；只改初始SOC时质量不变。随身负重不含设备。恢复率、助力或休息待机功率改变时实际回调与预测均需统一，不能只改文字。当前固定休息预测从device.auxiliary_W读取5W，实际休息回调也用同一值。

## 输出与单位

`validation_api.validate_case(case, *, coarse_dt_s=1, fine_dt_s=.5, assistance_policy=None, include_trajectory=False)`封装案例测试，返回passed/checks/failed_checks/summary和粗步终态；默认不保留大体积轨迹，要求时通过simulation返回。`validate_cases(cases, **kwargs)`返回case_count/passed_cases/passed/cases，不忽略失败检查，不写文件。

`run_unit_tests(pattern='test_*.py')`执行当前实际安装的测试文件，返回实际tests_run、passed、failures、errors、skipped及文本log。测试文件仍为可审查的独立源码，函数是统一调用入口，不把所有测试塞入一个不可维护的大函数。

案例16项检查由`check_simulation`统一供函数与导出程序调用，包括步长、首限、能量/时间闭合、休息位置/时长/恢复、周期几何、连续性、适用域和来源。保护时间截尾会令first_limit失败，不能被包装为已经找到能力上限。输入校验失败会抛异常，不返回伪通过。

结果有final_state、stop_reason、trajectory、repeat_route与completed_cycles。每个trajectory区间包含start/end State、mode、power、segment_index/cycle_index、实际speed/speed_ratio和台阶cadence_risers_min。区间功率为步起点冻结值，不是终态重新估计的瞬时功率。

State：time_s、distance_m、elevation_m、ascent_m、fatigue、battery_Wh、metabolic_J。CSV另记录time_start_s/dt_s、累计walking_time_s/rest_time_s、三类功率W、地形、来源。完整初态和终态、全部休息起止、路段/模式末状态见events.json；逐平台可达性与触发理由见decisions.json。可达性是确定性判断，不是概率。

停止原因battery_depleted/fatigue_limit/simultaneous；time_limit/route_completed属于保护截尾或有限路线完成，不表示人体能力已耗尽。CSV保留全部积分区间，不只是抽样结果；最后一行标实际停止原因。

单位固定：时间s、质量kg、距离/高程m、功率W、电量Wh、代谢能J、坡角deg、步频级/min。净高程与累计爬升分开。压缩CSV用标准库gzip/csv即可读取，源文件及输入哈希随每次运行输出。

## 第二问与第三问边界

第二问到首限立即停。若电空，Q3从保存的断电状态另开分支，必须保留F、位置、净高程、累计爬升、已用时、人员与设备质量；关闭助力并明确断电后电源/附加功耗、速度、休息及新停止条件。不能直接把E0=0传给Q2期待继续，它会正确立即终止。

2026-12-04已新增独立的Q3断电接口，见`../q3/depletion/README.md`。Q2的simulate_route仍从起点运行并在首限停止；Q3通过检查点调用同一simulate续行，不使用另一个积分器。旧结果缺少重启上下文时必须重放。第三问的步态失配/关节力矩风险也不由本批第二问程序自动给出。

## 给丙的使用协议

1. 拉取当前main，先看README、MODEL、本文件和地形说明。
2. 用`run_current.py --case-id rescue-T4-F0.2 --output <新目录>`重放核心案例；不能只接收一张终点表。
3. 修改配置副本并显式传--manifest，不覆盖共享配置/历史结果；参数变更记录原因和影响，数学假设变更先团队确认。
4. 结果按配置/源码哈希归档；作图同时交数据与脚本。公开上传仍需指定文件授权。

本次范围仅程序、配置、说明/协定、地形说明与地形图；实验轨迹、终点表、结果图、原始题目与参考PDF留在本地。q2-dynamics.tex、q3-depletion.tex本次未编辑，不把它们列为已交付。

## Q3断电协议设计更新（2026-12-04）

已确认的全关机、继续穿戴、继承状态与下一平台目标见[断电协议](../q3/depletion/PROTOCOL-2026-12-04.md)；计划字段与函数见[接口设计](../q3/depletion/INTERFACE-DESIGN.md)。首版已实现并通过小样本衔接验证，详见该目录README和IMPLEMENTATION-RECORD；以上Q2首限行为不变。
