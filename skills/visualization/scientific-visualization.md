# Scientific Visualization｜科学图表设计与校验

- 来源为 [K-Dense Scientific Agent Skills 的 Scientific Visualization v1.4](https://github.com/K-Dense-AI/scientific-agent-skills/tree/c21d13b3cc2894680229ba9959a53281acb9200e/skills/scientific-visualization)，固定提交 `c21d13b3cc2894680229ba9959a53281acb9200e`。[上游仓库 MIT 许可](https://github.com/K-Dense-AI/scientific-agent-skills/tree/c21d13b3cc2894680229ba9959a53281acb9200e/LICENSE.md)
- 审查范围为 Skill 主文档及出版图表原则中的数据保真、色标、缺失显示和导出建议。本轮使用自行编写的绘图程序，套件附带脚本待审查。
- 2026-11-29 实测。将原 36 个数值字段的相关矩阵改为下三角，色标固定 −1 至 1，保留所有非重复变量对，仅给绝对值大于 0.70 的 23 对标注数值，用 × 标记 2 对未定义值。附全量系数及逐对有效样本数。
- 状态为有限场景实测通过，待队友复现和完整技能审查。完整报告位于本地 `results/005_2026-11-29_tennis-momentum/run-003_2026-11-29_Codex/REPORT.md`。
