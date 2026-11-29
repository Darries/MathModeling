# scikit-learn：机器学习建模与验证

- 流程位置：数据整理之后、实验评估阶段。用于缺失值处理、特征缩放、分类/回归/聚类、训练测试划分和模型评价；预处理放进 Pipeline，避免数据泄漏。
- 来源与固定版本：[K-Dense Scientific Agent Skills](https://github.com/K-Dense-AI/scientific-agent-skills/tree/c21d13b3cc2894680229ba9959a53281acb9200e/skills/scikit-learn)，提交 `c21d13b3cc2894680229ba9959a53281acb9200e`；仓库 MIT 许可证随技能保留，scikit-learn 库使用 BSD-3-Clause。
- 依赖：Python 3.11+、scikit-learn 1.9.1、NumPy、SciPy；附带脚本还需 pandas、Matplotlib。项目环境中已有这些依赖。
- 审查：Codex，2026-11-28。两个附带脚本使用本地数据集；聚类脚本向当前目录写固定名称 PNG，可能覆盖同名图，应在独立目录运行；未发现联网代码。模型划分应按数据是否分组或具有时间顺序调整。
- 实测：使用 sklearn 内置 Iris 数据、随机种子 42；分层划分训练 120 行、测试 30 行，StandardScaler 和逻辑回归置于同一 Pipeline，准确率 0.9333。验证代码见仓库外的 `relay-experiment/skill-check-programming.py`；这不是全部算法或附带脚本的测试。
- 状态：可用（上述有限场景）；尚待队友复现。
- 技能入口：[SKILL.md](../../../.agents/skills/scikit-learn/SKILL.md)。

## 2026-11-29｜Iris 与 005 网球真题复测

种子 42。Iris 分层 120/30 划分、标准化和逻辑回归 Pipeline 的准确率为 28/30（93.33%）。网球用其他 30 场训练、单独留出决赛 334 分，准确率 204/334（61.08%），与发球方基线相同。该迁移测试覆盖按场次划分和训练集内预处理，待队友复现。完整报告位于本地 `results/005_2026-11-29_tennis-momentum/run-002_2026-11-29_Codex/REPORT.md`。
