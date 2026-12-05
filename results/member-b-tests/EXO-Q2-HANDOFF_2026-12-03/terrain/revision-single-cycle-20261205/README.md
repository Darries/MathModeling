# 单周期地形图修订 · 2026-12-05

已获用户确认采用二维图：左列单个配置周期（6个重复组合），右列首个组合放大。五种地形各列使用共同坐标尺度；台阶段为平均剖面，空心圆为指定休息节点，并非实际休息事件。

本次仅改变展示，不修改factorial90.json、路线参数、Q1/Q2动态模型或实验数值。原双周期图保留；论文改用paper/exo-2027/figures/q2/terrain-single-cycle-2d.pdf。三维试稿未纳入本次上传。

源程序：code/exo/q2/preview_single_cycle.py；它可同时生成二维和三维试稿，本目录只共享选定二维结果。输入校验值、几何数据和实际运行环境见geometry-verification.json。无随机过程。

运行：python code/exo/q2/preview_single_cycle.py --output <不存在的新目录>，需Matplotlib。论文main.tex、q2-preview.tex使用XeLaTeX各两遍编译通过；main.pdf为24页，Q2预览7页。已实际查看Q2预览第2页，无新增Q2溢出或未定义引用提示。原有其他章节轻微Overfull提示未更改。
