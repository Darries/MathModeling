# T0–T4模拟地形路线说明（2026-12-03）

构造的周期上升路线，非实测景区。图只表示几何和允许休息位置，不包含人体模拟结果。

|编号|与基准的区别|
|---|---|
|T0|9°坡道800m→1000级台阶（高.15m、踏面.30m）→水平平台200m|
|T1|仅坡道改6°|
|T2|台阶→坡道→平台，长度/级数不变|
|T3|仅台阶高度改.18m|
|T4|仅台阶高度改.20m|

每个模块末端允许休息。配置周期由6个重复模块组成（18段），仿真无限重复直到首限，状态不清零。图展示两个完整配置周期，末端箭头表示继续重复；虚线不是停止线。旧单路线图曾用3模块为展示块，不表示地形参数变化。T3/T4较高台阶使每周期爬升与路径长度同时增加，不能解释为更轻松。

![周期地形对比](figures/terrain-route-comparison.png)

深蓝坡道、橙色台阶、浅蓝平台、空心圆为允许休息点，非实际休息事件。台阶用整段等效剖面，未逐级画踏面。横轴为沿路距离，台阶用N hypot(h,d)，不是水平投影；纵轴为相对高程。所有面板共享尺度，屏幕显示的斜线角度不能直接当真实坡角；完整图示不表示使用者可以走完全图。

输入为公开的`code/exo/q2/configs/reference34.json`，不依赖本地实验报告。绘图脚本`code/exo/q2/draw_terrain_profiles.py`，无随机过程；绘图需要matplotlib，仿真本身只用标准库。输出PNG 300dpi、PDF/SVG矢量、几何JSON与周期几何CSV；几何文件没有人体输出。文件哈希、Python/matplotlib版本在geometry.json内。

运行`python code/exo/q2/draw_terrain_profiles.py`；目标目录存在时停止，防止覆盖已发布图。需要重新生成时在脚本副本中指定新的OUT目录。检查每组几何与公开配置一致、18段/6个休息点，并实际查看PNG检查标签、坐标和裁切。

[论文用PDF](figures/terrain-route-comparison.pdf) · [可编辑SVG](figures/terrain-route-comparison.svg)

英文图注：Constructed periodic terrain profiles on common axes. Colors identify ramp, stair and level segments; open circles indicate eligible rest sites. Dashed lines separate configured cycles and arrows indicate continued repetition. Each cycle contains six repeated modules; two cycles are displayed. Distance follows the modeled path; stair flights are represented by their aggregate profiles. The displayed route is not an observed terrain survey or a prediction of user completion.
