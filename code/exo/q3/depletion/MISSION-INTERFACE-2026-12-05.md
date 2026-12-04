# 共同任务终点评价接口（构造对照草案）

## 在做什么

将“无限路线最终在哪里触限”转换成“给定任务完成之前，是否先断电”。只读取既有Q2状态，不修改动力学、疲劳/恢复、助力或休息点。任务以首次达到累计正爬升H_task定义，不要求位于平台。

初轮目标1000/2000/3000m未出现提前断电；另以同间隔4000/5000m作长任务压力对照。全部是情景评价目标，不是实测景区服务需求或已校准人体任务强度。正式运营目标仍需题意与实际服务需求确定。不同地形同一周期对应不同高程，因此本轮不用“周期数相同”假装任务爬升相同。

## 可调用函数

mission_api.py提供：

```python
classify_first_limit(target_ascent_m, final_ascent_m, stop_reason,
                     target_time_s=None, limit_time_s=None)
task_distance(route, target_ascent_m)
interpolate_walk(start_state, end_state, target_ascent_m)
```

classify只比较目标与真实首次触限，不要求调用新仿真。例如目标4000m、最终电空3474m，得到battery_before_target；若任务3000m则为target_before_limit。at_limit与before_limit单独分开，time_limit不当疲劳或成功。task_distance按周期路线几何求首次达到正爬升目标的位置，平路末端不重复算为首次到达。interpolate仅在一个Q2分段冻结速率的上升行走区间内求精确交点，不跨休息或路段做光滑拟合。

当目标高程与首限高程相同，必须同时给出首次到目标时间和触限时间：若先到高度后在平路继续行走才断电，仍记target_before_limit；未提供时间则拒绝猜测。目标到达不要求走完整个平台平路。本轮450项结果不存在等高时序歧义，扩展后的分类仍逐行重核一致。

## 命令行

```powershell
python code/exo/q3/depletion/evaluate_missions.py --q2-run <90组原结果> --q3-run <有效33组续行> --output <新目录> --targets 1000 2000 3000 4000 5000
python code/exo/q3/depletion/audit_missions.py --run <新目录> --q2-run <90组原结果>
python code/exo/q3/depletion/summarize_missions.py --run <新目录>
python code/exo/q3/depletion/plot_missions.py --run <新目录>
```

前三项只需标准库，最后绘图用既有Matplotlib/Numpy环境。拒绝覆盖已有目录。无随机过程，源码快照、输入SHA和区间号/交点比例都记录，源轨迹不重复上传。

## 输出与单位

- status：target_before_limit、battery_before_target、fatigue_before_target、both_limits_before_target；另保留目标恰与限制同时触发、时间截尾、路线路径不足等状态。
- target_ascent_m / target_distance_m：共同爬升任务及其在各路线的几何终点，单位m。
- target_time_s、target_battery_Wh、target_fatigue、target_metabolic_J：仅真实到目标者有值；分别为s、Wh、无量纲、J。target_walking_time_s、target_rest_time_s、target_rest_count记录任务时间构成。
- evaluation_*：实际评价点状态；未到目标时为首限终态，绝不冒充目标状态。
- remaining_ascent_at_limit_m / remaining_distance_at_limit_m：到首限时距任务的几何缺口，不是已模拟断电后必然无法完成的缺口。
- next_platform_*、delta_carry_W / delta_loss_W：只对任务前实际电空者关联既有Q3局部续行结果；W为同状态功率差，两个差值不相加。

## 如何服务第四问

丙在同地形、同人员初态、同任务高度下改变电池/策略，使用唯一simulate得到真实轨迹后，按同样任务口径比较目标处电量、疲劳、人体总代谢能耗与时间。若先电空，则继续报告局部平台后果；局部平台可达不证明整个任务可完成。不同地形虽共同爬升相同，但坡道、路长和台阶不同，不能当作工作量全部匹配。

本轮90组重复评价5次=450项评价，不是450次独立实验。计数不当作人群概率；先疲劳会阻止后续继续行进，不能把潜在后续电空加为一个新的真实事件。该接口不含步态失配和关节风险，不能单凭电空数量确定Q3总体主导风险。

有效结果目录results/q3-fixed-missions-20261205-final，完整表missions.csv与REPORT.md。初轮三目标和中间长任务运行保留作历史，当前以final为准。正式论文和远程尚未更新。

## 实际核验与结果

90个既有案例在5个目标下共450项评价：提取1959/1959项检查、独立轨迹速率复核1563/1563项检查通过，复核159个先到目标的实际状态。平路时序边界补强后450项分类再次逐行核对未变；记录见classification-recheck.json。Q3全套测试32项通过。

| 目标/m | 首限前到目标 | 目标前先疲劳 | 目标前先电空 |
|---|---:|---:|---:|
|1000|65|25|0|
|2000|40|50|0|
|3000|33|57|0|
|4000（压力对照）|21|57|12|
|5000（压力对照）|0|57|33|

4000m任务前电空12例中，8例可到下一指定平台、4例不能；5000m前电空33例中，29可到下一平台、4不能。平台可达仅为断电后局部处境，不把它重标为整个任务完成。短任务下无电空事件不表示无关节/步态或疲劳风险，也不证明人群安全。
