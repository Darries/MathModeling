# Q4 交付入口

- [英文正文](Q4_MANUSCRIPT.tex)由原有 sections/q4-decision.tex 引入。
- [证据矩阵](Q4_EVIDENCE_MATRIX.csv) · [符号](Q4_NOTATION.csv) · [参数](Q4_PARAMETER_REGISTRY.csv)
- [论文图索引](Q4_FIGURE_INDEX.md) · [正文补充及摘要可用文字](Q4_KEY_RESULTS.md)
- [适用边界](Q4_LIMITATIONS.md) · [引用 BibTeX](Q4_REFERENCES.bib) · [AI 使用](Q4_AI_USAGE.md)
- [数学补充](Q4_MODEL_DETAILS.md) · [独立数值复核](Q4_VERIFICATION.json)
- [独立审查](PAPER_REVIEW.md) · [修复记录与复现](Q4_REVIEW_RESPONSE.md)

## 整合

带入 q4-handoff/、figures/q4/ 和 sections/q4-decision.tex。继续使用团队 main.tex 和 XeLaTeX。正文以自动编号引用 q3-joint-source-06（坡道数据）和 q4-deb2002nsga2（NSGA-II）。当前手工参考文献表在末尾引入 Q4_REFERENCE_ITEMS.tex。合并独立 BibTeX 时对齐已有 Grimmer 与 Reznick 键并去重。Grimmer 条目用于配套楼梯文献证据。使用模板原字号和交叉引用。团队负责全文的成员可从要点文件提取摘要及结论，并更新共享验证和 AI 披露。

Q4 正文包含四张图，覆盖游客 Pareto、联合与分层搜索、投放权衡及独立工况。详细计时、敏感性和其他三张图留在附件。若全文排版空间紧张，优先保留精确嵌套等价式、搜索对照图和条件部署边界。

## 计算和证据入口

从仓库根目录用 code/exo/q4/run_all.py 的默认种子及配置复现集成。修正版关节审查以同一入口的 joint_gate 子模块运行，指定集成实验为 upstream。证据矩阵以 results/exo/q4/EXO-Q4-integrated-2026-12-05 为根，关节采用另存的 corrected 目录。原运行清单与跨模块检查结果分别为 run_manifest.json 和 validation.json。

编辑器内已用现有 main.tex 编译成功，Q4 仿真回归 7 项通过。文件夹内团队原有的 main.pdf 是此前上传的快照，请在编辑器打开当前预览。编译返回未包含最终页数，需由团队核对题面页数、各问篇幅、上游版本及是否复跑最新版物理模型。现有选型结论属于条件仿真。
