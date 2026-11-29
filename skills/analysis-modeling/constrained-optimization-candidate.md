# constrained-optimization 审查记录

- 用途：在求解前明确决策变量、目标与硬约束；求解后区分求解状态、可行性、目标值和最优性证据。它提供方法和记录模板，不是具体求解器的操作指南。
- 来源与版本：[magnus919/agent-skills](https://github.com/magnus919/agent-skills/tree/0f83b91d44d692a665b6f487c4f60fac07e632cb/constrained-optimization)，提交 `0f83b91d44d692a665b6f487c4f60fac07e632cb`；仓库 MIT，版权 Magnus Hedemark，复制时须保留许可证。
- 文件：SKILL.md、README、两份模板、三份参考资料、评估 JSON；该目录没有可执行脚本。此技能为方法说明，无单独运行时或账号；实际求解器依题目而定。
- 审查：Codex，2026-11-28。已阅读技能目录全部说明、参考、模板与评估文件；强调约束独立验证、证明最优与可行候选的区别；技能目录没有脚本。参考资料涉及多种求解器，具体版本和状态含义仍须核对。
- 实测：Codex 使用公开 [SciPy 接力分配例题](https://docs.scipy.org/doc/scipy/tutorial/optimize.html#linear-sum-assignment-problem-example)，依据其流程列出每种泳姿恰选一人、每名学生最多一项，目标为总秒数最小。运行 `relay-experiment/solve.py`：SciPy 返回 A/C/D/B，总计 163.9 秒；独立枚举 120 种合法分配，最小值同为 163.9 秒。穷举为此有限实例提供最优性证据；本次未测试超时、不可行、多目标或求解器间公平比较。
- 补充实测：按两份模板填写 `relay-experiment/optimization-audit.md`，明确变量、约束、单位、核验及不可获得的求解状态和 gap。
- 状态：可用（限上述建模和核验场景，尚待团队复核）；[技能入口](../../.agents/skills/constrained-optimization/SKILL.md)。可与编程求解器技能配合，不能替代求解器。
