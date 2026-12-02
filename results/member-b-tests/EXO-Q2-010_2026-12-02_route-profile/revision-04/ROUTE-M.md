# 周期性理想上山路线 M：当前共享说明

2026-12-02更新。当前仅采用周期上山解释；旧非周期图文已移出当前仓库文件树。团队构造的无限上山地形，不对应特定真实景区，不是实测人体能力。

![Periodic route profile](route-profile.png)

## 周期剖面

基本模块为“9度坡道800m → 台阶1000级 → 水平步道200m”，台阶高0.15m、踏面0.30m、路径按斜向连接计算。三模块作为一个图示周期：路径L=4006.2305898749055m、爬升ΔH=825.442716096554m。三模块同构，因此一模块也可作为最小重复单元；三模块编号仅为继承原路线图。

令s=kL+ξ，0≤ξ<L，H(s)=kΔH+h(ξ)。周期重复的是地形类型和局部坡度，不是将高度回到0；时间、距离、高程、疲劳和电量跨周期都连续。图展示两周期及延伸箭头，箭头不是地理方位或路线终点。

每周期R1/R2/R3均为平台末端休息节点。原有限路线End在此成为R3普通节点；后续周期同样允许休息。节点标记表示可以休息，不表示每次必须休息。台阶在图中采用平均连线，能耗仍使用台阶模型；纵横显示比例不同。

## 已确认主策略

- 疲劳指数达到0.65后请求休息，在下一允许平台坐休，恢复至0.40再出发。0.65/0.40为构造控制阈值，不是人体实测常数。
- 如果到平台前已疲劳达到1，立即终止；休息过程中电空也立即终止。不用未来恢复绕过题目停止条件。
- 原休息半恢复时间15min；因此实际休息时长按到站疲劳计算，而非固定120s。负重受支撑，机械助力0、待机电耗5W。
- 基准电池1kg、180Wh/kg、满电180Wh；设备本体4.5kg，腰部总分布3kg、大腿2.5kg。
- 地形平均机械助力：平台5W、坡道20W、台阶23W；机电效率0.60，行走辅助5W。档位构造并经用户确认，不称真实硬件额定能力。
- 基础坡道/平台速度1m/s、台阶60级/min；疲劳乘速度比例max(0.85,1−0.15F)。同一实际速度/步频用于甲能耗与几何推进。
- 人体其他累积、反馈和恢复参数沿用既有批准配置。9度/平台能耗的探索外推保留原标签，未将其改成已验证。

## 输出与边界

主要输出首次电量耗尽或疲劳触限时的累计爬升高程，同时输出路径里程、时间、原因、休息时间和另一状态余量。“最大”限定于给定人员、剖面和控制策略，不是全局最优或人体固有极限。

48h只作数值保护；先到保护上限须标为未观察到首限，不能称最大高程。无限重复不代表现实景区有无限爬升，也不自动代表绝对海拔持续升高后的缺氧模型。

## 图与复现

[PNG](route-profile.png) · [SVG](route-profile.svg) · [PDF](route-profile.pdf) · [展示分段CSV](segments.csv) · [周期几何JSON](geometry.json)

复现脚本：code/exo/q2/draw_periodic_route.py，Python标准库、无随机；默认输出存在时拒绝覆盖。SVG为矢量原稿，Edge无头导出PNG/PDF，PNG已实际查看。图形断言核对周期长度与高差。所有图内标注使用英文和数字，详细假设置于本说明/论文图注。

英文图注建议：Periodic idealized ascent profile. Each illustrated cycle adds 4.006 km of path length and 825.443 m of elevation. R1–R3 are available rest sites repeated in subsequent cycles. Height and physiological states remain continuous across cycles. Only two cycles are shown; ascent continues until battery depletion or the fatigue limit. Stair sections use equivalent diagonal paths. Geometry is constructed, not surveyed; horizontal and vertical display scales differ.

AI使用：Agent整理构造剖面及用户确认策略、生成图形并检查几何和标注。未取得实地测绘或人体试验数据。本次共享仅更新路线图与说明，不表示其他本地模型代码或实验结果已上传。
