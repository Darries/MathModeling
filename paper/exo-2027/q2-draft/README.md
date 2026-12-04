# Q2论文整合（2026-12-04）

主入口../main.tex；独立预览../q2-preview.tex；正文../sections/q2-dynamics.tex。图片../figures/q2，包含周期地形、爬升与停止、状态轨迹、体能敏感性四张PDF。

当前保留原平台休息策略：触发0.8、600秒休息、恢复半时1200秒、2kg/360Wh。途中休息对照不进入主结果、不提交程序试验改动。34组为构造预测而非人体实验。

main.tex使用首行缩进2em（含标题后首段），段间距0；新增q2figure环境让结果图靠近分析。其他成员的正文未修改。AI使用记录追加本次工作。

休息公式对应程序，不是新增策略。现实依据、未获支持的3分钟说法和来源边界见REST-POLICY-SOURCES.md。体能系数已有局部敏感性测试，不宣称恢复参数已完成稳健性验证。

本地完整结果在provenance.json记录的目录；源码基准和图文哈希也在其中。论文仍待团队核验引用、参数依据及统一格式。不上传题目PDF或原始轨迹。

新增fatigue-feedback机制图；运行q2-draft/draw_feedback.py（需要matplotlib），输出到figures/q2。图内a=0.008/(60C)，恢复仅在休息模式生效。

总摘要已按参考论文的总体导语、For Problem 1–4、Finally、Keywords安排。仅Problem 2写入已完成摘要，其余明确留占位；不虚构其他问题结论。关键词为当前暂定项。

Q2现已扩展至90组，正文综合热力图替代原30组柱图与局部体能图；旧图文件和34组历史记录保留。最新热力图为figures/q2/factorial90-ascent.pdf，数值来源见provenance.json；完整复核与策略反常点见EXPERIMENT-90-2026-12-04.md。

停止原因现用星号（电空）/三角形（疲劳），新增三维对照，q2-3d-preview.tex及preview/q2-3d-review.pdf包含3个初始疲劳切片。正文放F0=.2切片，不对地形类别作连续曲面拟合。
