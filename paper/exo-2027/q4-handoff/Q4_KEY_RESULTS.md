# Q4 要点与可选材料

**数学比较。** 按电池质量分解同一条件可行集，可证联合最优与精确嵌套同值。游客等权下，完整 S4 和 J1 均为 1.875 kg/早启，J = 0.662439；S1–S3 为 2 kg/延后，J = 0.659309。10 查询时 J1 为 0.654967。救援五法同为 0.666667，但同值不等于唯一设计。游客一处混合差分为 0.136113。各组独立归一化，绝对分数不宜跨组比较。

**补充计时。** 完整游客 S1/S2/S3/S4/J1 的缓存搜索用时分别为 0.0097、0.0109、0.0205、0.0400、0.0386 ms，救援为 0.0105、0.0136、0.0232、0.0567、0.0483 ms。对应查询数 10/10/16/28/28，折算独立物理重算 40/40/64/112/112 次，这一阶段实际 M0 调用为零。计时取自当次运行并受系统波动影响。共同起点以外的结果见 q43/initialization_sensitivity.csv。

**设备。** 游客三个代表方案的细步长最小节能率分别为 0.9076%、0.6786%、0.5048%，最小首限高程为 3248.71、3568.09、3576.62 m。后两配置最短首限时间为 8.31、8.34 h。180 Wh 救援早启配置最小节能率为 0.7117%，最小首限高程为 1065.09 m。关节正式判定全部待核验。

**经济和运维。** 参考情景下，303.75 Wh 早启在 75% 使用率时单台年成本 4316.30 元、租赁净收益 2883.70 元。65000 元预算、25% 日服务比例下限得到 7 台游客设备和 1 台独立救援设备。淡季、常规、高峰单季对照分别为 4、8、8 台，单季解不可直接相加。利润最高到体能收益最大端点，净收益下降约 28965 元/年，体能收益增加约 73.73 MJ/年。常规日整机充电和换电周转分别约 4.09 h、3.40 h，派发遵守有限库存、工位和次日就绪条件。

摘要可用：

> Exact nesting matched joint enumeration on the tested grid. The unrestricted tourist score was 0.66244 versus 0.65931 for sequential methods at the published start. Reversing the policy visit order reversed the ranking at ten queries.

> Under constructed demand, the conditional fleet comprised seven tourist units and one rescue reserve. Across seven tie-priority rules, the modeled annual swap advantage ranged from about CNY 11,968 to CNY 17,540. Certified admission remained infeasible with the available joint evidence.

全文结论可用：

> The heavier battery changed both energy supply and carried mass. Results depended on which state first reached its limit, the search budget and the preference weights. Deployment quantities should be revised with field demand, turnaround and synchronized joint-moment evidence.
