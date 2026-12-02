# 本次校选论文入口

日期：2026-12-01。状态：论文骨架，不是成稿，不含实验结果。

打开 main.tex；章节分别在 sections。已有文件未覆盖。当前结构为摘要、目录、题目与范围、假设符号、四问、验证与局限、结论、参考文献、AI 使用说明。

## 编译

依赖：MiKTeX/XeLaTeX、Times New Roman、Arial，以及源码列出的常见宏包。在本目录 PowerShell 运行 `./build.ps1`，PDF 位于 build/main.pdf。脚本关闭 shell escape 和自动安装；缺宏包时先检查并单独处理。无外部引用，当前不运行 BibTeX；加入已核实文献后再接入 bibliography 和相应构建步骤。

## 规则优先级

1. 本次题面：英文；含摘要、正文、参考文献的报告不超过 25 页；末尾标题为 AI Tool Usage Statement，该节不计入 25 页。
2. 团队已上传规范：优先清晰可读；正文 Times New Roman 12 pt、摘要标题 Arial 15 pt；本框架选择 A4、2.54 cm 页边距。这些是团队排版选择，题面未明确要求。
3. 校选未提供专用模板、队号格式、匿名要求、文件命名和大小限制。当前使用中性页眉和空作者元数据，不把 COMAP Summary Sheet、控制号和上传规则冒充校选要求。

来源：用户提供的 27美赛校选题目.pdf 第 1--3 页；远程仓库提交 7660e425633f28847b4a79dcd279484cc8cd0079 的 latex-fmt 和 mcm-submission-check。检查日期 2026-12-01。

## 如何改

四问已分别拆为 sections/q1-energy.tex、q2-dynamics.tex、q3-risk.tex、q4-decision.tex；02-models.tex 仅为引入入口。先在 T01 中确认模型，然后填充方法；实验可复现后填结果；摘要最后写。pending 段落是明确的待办提示，交稿前必须全部解决，不能仅隐藏。

任何报告附录都放在 main.tex 的 report:end 标记之前。AI 说明独立起页，页码连续；从 aux 中的 report:end 与 ai:start 核对报告页数和 AI 起始页。每次编译后还要查看实际 PDF，不能只检查文件存在。

本框架已按团队授权共享；后续不自动提交或上传。不要把本地构建输出和真实比赛资料未经确认推送。
