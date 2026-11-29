# Matplotlib｜静态数值图与导出

- 来源为 [K-Dense Scientific Agent Skills 的 Matplotlib v1.4](https://github.com/K-Dense-AI/scientific-agent-skills/tree/c21d13b3cc2894680229ba9959a53281acb9200e/skills/matplotlib)，固定提交 `c21d13b3cc2894680229ba9959a53281acb9200e`。[上游仓库 MIT 许可](https://github.com/K-Dense-AI/scientific-agent-skills/tree/c21d13b3cc2894680229ba9959a53281acb9200e/LICENSE.md)
- 审查范围为 Skill 主文档中的面向对象接口、子图、分布图、Agg 和导出说明。本轮使用自行编写的绘图程序，套件附带脚本待审查。
- 2026-11-29 实测。以网球真题 7,284 分绘制五面板分布图，离散字段按整数计数，双方盘数图使用共同纵轴，计数经独立实现核对。300 DPI PNG 和单页 PDF 已生成，PNG 已目视检查。
- 状态为有限场景实测通过，待队友复现和完整技能审查。完整报告位于本地 `results/005_2026-11-29_tennis-momentum/run-003_2026-11-29_Codex/REPORT.md`。
