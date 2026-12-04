# 断电重启接口设计 v1（附首版实现状态）

## 首版实现更新（2026-12-04）

四个公开函数已在depletion_api.py实现并完成首轮验证，详见README与IMPLEMENTATION-RECORD。下面保留原设计作为接口依据；其中更远目标尚未开放，target只接受next_platform_target生成的下一平台。现有Q2 API已增加resume_context及shared_default策略标记；旧结果需重放。默认max_duration_s取原配置的时长数值，但按断电后经过时间计数。

## 1. 计划公开函数

以下为公开签名；调用示例与运行方式见README：

```python
checkpoint = checkpoint_from_q2(case, q2_result, *, source_commit)
target = next_platform_target(case, checkpoint)
result = simulate_depletion(case, checkpoint, *, target=None,
                            dt_s=0.5, max_duration_s=None)
comparison = compare_transition_power(case, checkpoint)
```

checkpoint_from_q2只接受battery_depleted，或含电空的simultaneous；后者若F已到限，续行立即终止。fatigue_limit/route_completed/time_limit须拒绝。模拟提前断电未来另设显式入口，不能伪造Q2停止原因。函数不写文件、不改输入。首次小样本max_duration_s可沿用Q2配置的数值时长上限，但必须记录其为“从重启开始的时长”，不能用已累计t直接扣剩余48h。

## 2. 检查点：版本化、可JSON序列化

| 字段 | 内容 |
|---|---|
| schema_version | q3-depletion-checkpoint-v1 |
| case_id / case_sha256 | 原始完整case标识与规范化JSON哈希 |
| source_commit / model_hashes | 实际源码版本和Q1/Q2关键文件哈希 |
| origin | q2_first_limit；保留原stop_reason，不能重写 |
| state | time_s, distance_m, elevation_m, ascent_m, fatigue, battery_Wh, metabolic_J |
| cursor | segment_index, cycle_index, segment_offset_m |
| mode | walk或rest |
| mode_remaining_s | 当前模式尚余时长，尤其是未完成休息 |
| rest_context | 当前休息起点、计划/已用时长；若非休息则null |
| cumulative_times | walking_time_s, rest_time_s；不由总t猜测 |
| source_event | 原始停止路段、周期与事件容差 |

时间和距离均为全局累计值，跨周期不清零。新增输出另提供since_depletion_s/distance_m/ascent_m/metabolic_J。Q1/Q2对象需要dataclasses.asdict后序列化。

Q2当前API未直接导出全部checkpoint字段。应先扩展只读导出；从旧trajectory/events恢复字段时要与case几何和完整休息记录交叉核对，缺失则报错，不能默认从route[0]或walk重新开始。

## 3. 位置与模式一致性

令L为一个完整配置周期长度，l_j为路段长度：

s = cycle_index*L + sum(l_j for j<segment_index) + segment_offset_m。

接受旧Q2“在终点先触限，因此仍标上一段”的表示，但须保留source_event并将恢复cursor规范化为下一段offset=0，周期末端相应加1。状态s/z/H不改。target根据绝对s计算，不能只比较路段序号。

mode=rest时保存精确剩余休息时长。若目标已到达立即结束；若以后使用更远目标则仅补完原休息剩余时间，不能再休息一整次。正在行走的周期计时也继承，不私自重置。初始0<=F<=1、E约为0、状态有限且符合单位和几何、质量一致必须校验。F=1只允许记录立即疲劳停止（或同时到达），不得继续积分。

## 4. 共用积分器扩展方案

计划给现有simulate增加可选initial_state、initial_cursor/mode_context、target_distance_m和明确的续行时长保护。没有这些参数时保持原Q2行为。Q3装配器关闭battery_enabled，且电功率回调必须严格为0；不得让“E=0且电池启用”的原Q2首限判据失效。断电后保留E=0但通过显式无电模式运行。

目标事件与路段/模式/疲劳事件一起截断积分步；目标平台处不额外休息。前视与真实轨迹使用同一无动力回调、疲劳反馈、减速及恢复率。源代码仍只有一个simulate积分器，不复制为q3_simulator。

## 5. 输出

- initial_checkpoint / target / final_state：完整输入检查点、目标绝对坐标、终态。
- stop_reason：target_reached、fatigue_limit、simultaneous_target_fatigue、time_limit、target_already_reached。
- target_reached / fatigue_hit / censored：独立布尔；不能用一个success掩盖同时触限或截尾。
- fatigue_margin=1-F_end；零余量不能描述为安全到达。
- summary：断电后距离、净高程变化、累计正爬升、经过/行走/休息时间、休息次数、人体代谢能量增量。
- trajectory / decision_log：格式兼容Q2，保留全局时间、路段/周期、全部来源及适用域标志；明确unpowered分支。
- transition_power：同状态P_none/P_off/P_on和两种差值；记录用于比较的速度、地形与F。
- provenance：协议版本、case/源码哈希、步长、容差、实际验证项及失败项。

量纲：s、m、W、J、Wh、kg、无量纲F。不产生未经校准的风险概率；unsupported输入拒绝并保留原因。

## 6. 原验收计划（首轮执行情况见IMPLEMENTATION-RECORD）

1. 原Q2默认调用回归：原测试及代表终点不变。
2. 断电前后状态连续；设备/电池质量未重复添加，F和J不清零。
3. 同状态功率与Q1 unpowered/off直调一致，疲劳修正只一次；P_assist=P_electric=0。
4. 原路段中点、路段末端、周期末端及台阶连续等效位置都能恢复正确几何。
5. 电空发生在休息中、已到目标平台、同时疲劳到限等边界均有明确结果。
6. 下一平台跨周期时目标计算正确；目标到达与疲劳同刻单独标识。
7. 1秒/0.5秒比较停止分类和终态；时间、代谢积分、几何和恢复闭合；电量始终为0。
8. time_limit不能当作任务成功或已证实不可达；非法检查点/不同case哈希/unsupported地形应报错。
9. 前视使用无动力回调，预测不修改实际状态或累计日志。

先实现上述边界与一个已有电空案例重放，再批量运行。数值检查不等于人体验证。此处是原计划；首版实现已完成原Q2回归与小样本验证，不能据此声称未实现的更远目标也已通过。
