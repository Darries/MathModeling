# Q3 步态失配构造实验复现

本目录记录游客与救援、T0/T4 的构造步态匹配和坡道碰撞敏感性。输入不包含现场观测。速度及助力来自 Q2 固定提交 b0b1aac57f219523f1cf5497f8ac868fae7cf90d，周期和触地/执行起点采用构造设定。handoff-replay.json 仅导出步态复现实际读取的字段，保留四个构造案例的配置和坡道/台阶窗口。无需随机种子。

| 文件 | 内容 |
|---|---|
| gait-phase-scenarios.csv | 112 条构造相位偏移与恢复误差，单位为周期百分点 |
| gait-collision-sensitivity.csv | 1,008 条矩形脉冲坡道代理和 28 条台阶仅相位记录 |
| gait-collision-pulse-comparison.csv | 2,044 条波形对照及台阶仅相位记录 |
| gait-collision-sensitivity.svg | 对应主表的标称 T0 基准图 |
| SHA256.csv | 输入与输出哈希 |

碰撞损失和补偿代理单位为 J/次步间转换。台阶不求碰撞能；缺测不填零。本次结果不能用于确定真实人体代谢、峰值冲击或事故概率。正文的出版图复用同一 T0 名义子集。

## 运行

从仓库根目录运行，使用 Python 3.13 与完整 Git 历史。核心计算和基准 SVG 使用 Python 标准库。新建输出目录，复制本目录的 handoff-replay.json 到该目录，给以下命令传入新目录。

```powershell
python -B -m unittest discover -s code/exo/q3/gait -v
python -B code/exo/q3/gait/phase_scenarios.py <output>
python -B code/exo/q3/gait/collision_sensitivity.py <output>
python -B code/exo/q3/gait/collision_sensitivity.py <output> --compare-shapes
python -B code/exo/q3/gait/plot_collision_sensitivity.py <output>
```

2026-12-05 本轮在独立副本执行 10 项单元测试并重放三张 CSV 和 SVG；四份结果与已审核冻结输出的 SHA-256 完全一致。Codex 参与代码和数据整理、重放与文档编写。主责为 Q3 步态失配负责组，团队审阅人待指定。
