# SymPy：符号计算与公式转程序

- 流程位置：模型建立后、数值求解前。用于方程求解、求导、矩阵计算、验证公式，以及将可信表达式转换成数值函数或 LaTeX。
- 来源与固定版本：[K-Dense Scientific Agent Skills](https://github.com/K-Dense-AI/scientific-agent-skills/tree/c21d13b3cc2894680229ba9959a53281acb9200e/skills/sympy)，提交 `c21d13b3cc2894680229ba9959a53281acb9200e`；仓库 MIT 许可证随技能保留；SymPy 库本身有独立许可证。
- 依赖：Python 3.9+、SymPy 1.14.0；相关数值用途需 NumPy。项目环境已安装 SymPy 1.14.0。
- 审查：Codex，2026-11-28。技能目录为说明和参考材料，没有附带可执行脚本。`lambdify`、字符串解析可能执行代码，只接受可信表达式；安装和访问在线文档需联网。
- 实测：Python 3.13.17、SymPy 1.14.0；按技能建议对 x²−5x+6 在实数域求解，并将两个根代回验证，得到 {2, 3}；求导结果 2x−5。仅覆盖基础求解和求导，非全功能验证。
- 状态：可用（上述有限场景）；尚待队友复现。
- 技能入口：[SKILL.md](../../../.agents/skills/sympy/SKILL.md)。

## 2026-11-29｜005 网球真题复测

用决赛 334 分检验基础求导与实数域求解。发球方赢 204 分，恒定概率似然导数的唯一零点为 `102/167`，代回为零，二阶导数为负，与直接计数一致。此项覆盖 `diff`、`solveset` 和代回验证，待队友复现。完整报告位于本地 `results/005_2026-11-29_tennis-momentum/run-002_2026-11-29_Codex/REPORT.md`。
