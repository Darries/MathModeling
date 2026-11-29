# LaTeX 论文工作流

五个技能均来自 [Calix-L/awesome-latex-skills 1.25.0](https://github.com/Calix-L/awesome-latex-skills/tree/7c29d3cd47d58aee62a271625eb7a79940030732)，各目录附 MIT 许可证。下表记录 Codex 对上游合成样例的试用范围。

| 技能 | 输入与用途 | 本次检查结果 |
| --- | --- | --- |
| [latex-rescue](../../.agents/skills/latex-rescue/SKILL.md) | 根据 TeX 源码和日志定位错误 | 在 rescue 样例中定位到未定义命令、表格列数不符和缺失引用。编译脚本的命令行入口可用，修复后的文稿仍需用项目指定引擎编译验证。 |
| [latex-polish](../../.agents/skills/latex-polish/SKILL.md) | 在保留数值和断言强度的前提下润色论文 | 在 polish 样例中可将 “can improves” 改为 “can improve”，保留 80.0%、84.0% 和适用条件。 |
| [latex-fmt](../../.agents/skills/latex-fmt/SKILL.md) | 核对目标模板与局部版式 | 双栏 fmt 样例中的面板使用整页宽度，应按所在栏宽设定，内部线条应按面板宽度设定。检查覆盖源代码，未验收排版后的页面。 |
| [paper-read](../../.agents/skills/paper-read/SKILL.md) | 将论文论断对应到方法和结果位置 | read 样例摘要声称 92.3% mAP，结果表报告 45.8，二者冲突。速度比较还缺计时协议。 |
| [pdf2tex](../../.agents/skills/pdf2tex/SKILL.md) | 提取 PDF 页面证据以辅助重建 LaTeX | 用 extract_pdf.py 和 PyMuPDF 1.28.2 提取示例第一页，得到文本、布局 JSON 和离线报告，核对表格值 78.20、0.40。验证范围为文本提取。 |

文字阅读和润色可直接提供原文。复现编译时需配置项目指定的 TeX 引擎和参考文献后端。PDF 提取脚本依赖同目录 requirements.txt 所列的 PyMuPDF。编译脚本调用本地工具，提取脚本读取指定 PDF，结果写入新目录。
