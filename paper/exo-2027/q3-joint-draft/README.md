# 第三问关节力矩审阅稿

本目录提供中英文审阅稿和独立编译入口。正式论文段落是 `../sections/q3-joint.tex`，配图在 `../figures/q3/joint/`。模型、文献来源、AI 使用记录与甲乙丙交接见 [`code/exo/q3/joint`](../../../code/exo/q3/joint/README.md)。

从仓库根目录运行以下命令。每个入口运行两次，使用 XeLaTeX 与 Times New Roman。中文入口使用 ctex 的 Windows 字体配置。

```text
xelatex -no-shell-escape -halt-on-error paper/exo-2027/q3-joint-draft/q3-review-main.tex
xelatex -no-shell-escape -halt-on-error paper/exo-2027/q3-joint-draft/q3-review-zh.tex
```

[`results/exo/q3/joint`](../../../results/exo/q3/joint/) 保存三组结果表、参数和实际核对记录。`audit/` 中的编译日志、原始提取脚本及独立核对脚本来自原实验工作区，路径反映当时的布局。仓库根可按模块 README 直接复算发布的数值模板。各论文图只在 `figures/q3/joint/` 保存一份。
