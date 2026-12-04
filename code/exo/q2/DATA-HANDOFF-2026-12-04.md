# Q2 → Q3 数据交接清单（2026-12-04）

## 交接结论

本次补交已有数据接口与重放方法，不修改动态方程、已确认参数或共享配置，不发布实验数值、轨迹或私人材料。接收人可以在本地调用唯一仿真程序重建数据。当前模型是耐力导向的简化模型，不是人体实测或设备反馈记录。

## 已有数据与读取位置

| 内容 | 字段/位置 | 单位与含义 |
|---|---|---|
| 案例 | case['case_id']、result['summary']['case_id'] | 案例唯一标识；调用方需把它附到每条导出记录 |
| 原始输入 | case；result['config'] | case还保留休息、速度、助力协议，不能仅保存config代替完整输入 |
| 区间时间 | step['start'].time_s、step['end'].time_s | s；案例出发时为0，包含休息，跨路段与周期不清零 |
| 路段与周期 | step['segment_index']、step['cycle_index'] | 均为从0开始的索引；路段映射case['config']['route']，周期是整条配置路线的重复次数 |
| 地形 | case['config']['route'][segment_index] | 坡道/平台由坡角区分；台阶有riser_m、tread_m、riser_count等几何 |
| 行走/休息 | step['mode'] | walk/rest |
| 实际速度 | step['speed_m_s']、step['speed_ratio'] | m/s、无量纲；已含疲劳减速 |
| 台阶行进频率 | step['cadence_risers_min'] | 级/min；非台阶行走时为None；不是左右脚触地日志 |
| 疲劳与电量 | start/end.fatigue、start/end.battery_Wh | 无量纲、Wh |
| 位置 | start/end.distance_m、elevation_m、ascent_m | m；沿路距离、净高程、累计正爬升，不能混用 |
| 人体与设备功率 | step['power'].P_met_W、P_assist_W、P_electric_W | W；区间冻结的人体代谢、机械助力、电功率；不是电机实测反馈 |
| 功率来源 | power.domain_status、source_ids、model_version、reasons | 模型来源与适用域说明 |
| 休息决策 | result['decision_log'] | 平台触发/前视判断记录；不是触地事件 |
| 总结与首限 | result['summary']、final_state、stop_reason | 总时间、行走/休息时间、距离、高程、电量与疲劳等；首个电空/疲劳触限即停 |

唯一记录键建议为(case_id, cycle_index, segment_index, interval_index)。interval_index由调用者枚举trajectory获得，不是现有触地编号。

## 接收方直接重放

在仓库根目录执行：

```powershell
python code/exo/q2/example_api.py
python code/exo/q2/example_validation.py
```

自写脚本放在code/exo/q2下，可使用：

```python
from route_api import load_case, simulate_route
case = load_case('rescue-T4-F0.2')
result = simulate_route(case)
for interval_index, step in enumerate(result['trajectory']):
    key = (case['case_id'], step['cycle_index'], step['segment_index'], interval_index)
    start, end, power = step['start'], step['end'], step['power']
    # start.time_s / end.time_s、start.fatigue、power.P_assist_W等均可直接读取。
```

API只返回内存对象，不创建文件；State/Power用dataclasses.asdict转换为普通字典。完整导出按README运行run_current.py，并指定新的本地输出目录。保存完整case、源码提交号、步长和验证记录。current-small4是当前小样本配置；reference34是案例设计，不代表最新参数已全部跑完。

## 外部日志时间对齐：待双方确认

Q2的time_s为模拟经过时间，不是日期时间。外部设备日志尚无已确认对时协议，不可直接声称已对齐。建议接收方记录共同起点、时间单位、时钟偏移及漂移校正方法；未确认前只用Q2内部时间。步长不是传感器采样率；最后触限区间可以小于设定步长。

## 尚未产生的数据：不可作为已交付实测记录

- 逐次触地时间、左右脚、触地编号。
- 助力请求时间、左右侧、关节、请求编号及目标触地编号。
- 实际助力响应时间、反馈信号及其采样率。
- 信号有效/丢失区间。
- 经确认且有来源的关节目标助力相位。

接收方需先确认接受实测数据还是明确标注的构造事件。若采用模拟，应另行确认步态规则、目标相位、延迟和丢失机制；不能把平均功率或台阶频率当作真实事件。建议独立模块读取Q2轨迹，不回写Q2动力学；若要让失配反作用于能耗/疲劳，则须另行确认假设。

## 后续边界与验收

Q3断电继续负重的restart接口尚未实现，本次不声称交付。Q2首限状态可以交接，但E=0时不能直接调用当前Q2接口继续行走。

接收方核对：可运行示例、能识别案例/周期/路段、时间连续且含休息、单位一致、区分模拟与实测、明确缺失事件数据。不得为凑风险结论补造事件。入口：README.md、MODEL.md、INTERFACE.md及本清单。
