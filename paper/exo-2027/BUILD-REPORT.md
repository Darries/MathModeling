# LaTeX 框架实际验证记录

日期：2026-12-01；对象：paper/exo-2027/main.tex。此为排版与构建检查，不是科学模型测试。

## 实际过程

1. 初次构建失败：缺少 geometry.sty。
2. 补充 geometry、booktabs、fancyhdr 和 hyperref 所需缺失依赖；安装使用本机 MiKTeX 包管理器，没有运行外部 Skill 脚本。fontspec、amsmath、amsfonts、graphics、hyperref 等原先已存在。
3. 构建暴露符号表 center 环境未闭合，已修复本轮新文件。
4. 最终 build.ps1 完整执行三遍 XeLaTeX，命令退出码 0。使用 -disable-installer、-no-shell-escape、-interaction=nonstopmode、-halt-on-error、-file-line-error。

## 验证结果

- 最终 PDF：build/main.pdf，共 6 页，95,297 字节。
- report:end 在第 5 页；ai:start 在第 6 页。计入题面上限的报告部分为 5 页，AI 说明 1 页。
- 最终 main.log 未出现 LaTeX Warning、Overfull/Underfull box、undefined reference 或 Missing character 诊断。
- MiKTeX 仍提示尚未检查软件更新；没有为此执行全量更新，最终构建退出码为 0。
- 已提取全部 6 页文本，并用 pypdfium2 渲染后逐页查看。标题、目录、符号表、章节、页眉页码及 AI 说明可读，无发现截断、重叠或表格溢出。
- PDF 元数据未写入作者姓名；当前没有学校或队员署名。这不是最终全文匿名认证。
- main.aux、main.log 和 build-console.txt 保留在 build 目录，记录最终页码和编译输出。

## 限制

本文件只证明当前空内容框架可构建。正式正文、引用、图表、全文页数和提交规则必须在填充后重新检查。references.bib 当前为空，没有执行 BibTeX，也不宣称验证了文献引用流程。没有运行任何建模实验或科学测试。

校选专用模板、控制号/匿名/文件名等未在题面给出，仍待团队核对。页数结构符合已读题面的要求，不意味着这份含待办提示的骨架可以交稿。
