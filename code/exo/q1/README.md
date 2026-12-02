# 第一问初稿：稳态人体代谢能耗

本模块交付无设备、穿戴零助力、匹配正功主动助力三种状态。计算入口energy_model.py，基线q1-baseline-1.0.1、穿戴q1-wearing-1.0。公式来源见SOURCES.md；当前三状态构造配置为wearing-cases.json。台阶仅保留插值范围内的有效输出，坡道外推继续标记。

```python
from energy_model import energy_model
p = energy_model(
    person={"body_mass_kg": 65, "carried_load_kg": 2},
    terrain_segment={"kind": "ramp", "slope_deg": 5, "terrain_factor": 1},
    speed={"value_m_s": 1, "convention": "path"},
    device={"mode": "none"}, assist={"mechanical_W": 0},
    fatigue={"feedback": "none", "state": 0})
```

返回P_met_W（人体总功率）、P_assist_W（全设备平均正机械输出）、P_electric_W（电池端输入）、domain_status、source_ids、reasons和model_version，功率均为W。in_domain表示所读单组输入比较匹配；extrapolation为超该比较条件；assumption_based为已确认的迁移简化；unsupported时P_met_W=None。调用方先处理状态和None再数值运算。

穿戴device.mode为unpowered或active；显式提供body_mass_kg、battery_mass_kg、mass_distribution_kg（waist/thigh/shank/foot，双侧合计）、power_state。分布总和必须等于本体加电池。power_state=on时auxiliary_W必填；active另需electromechanical_efficiency和assist.mapping_efficiency。assist.mechanical_W是平均正机械输出。缺项报错，无静默补值。

零助力仍计入设备及电池质量；通电时消耗auxiliary_W。显式关机电功率0但人体携带成本保留。主动P_electric=mechanical_W/驱动链效率+auxiliary_W。人体映射与机电效率分开。已确认无额外摩擦、无净机械耗散、助力相位匹配；不扩展到失配或负功回收。

## 复算

核心计算与22项既有测试仅依赖Python标准库。绘图和符号核验分别按requirements-plot.txt、requirements-symbolic.txt配置；本次实际Python3.12.14、Matplotlib3.10.8、NumPy2.5.5、SymPy1.14.0、mpmath1.3.0。依赖不随源码上传。

在仓库根运行，结果目录使用全新名称：

```text
python -B -m unittest discover -s code/exo/q1 -p test_*model.py -v
python -B code/exo/q1/check_q2_interface.py
python -B code/exo/q1/verify_symbolic.py --output results/exo/q1/新的目录/symbolic.json
python -B code/exo/q1/run_baseline.py --output results/exo/q1/新的无设备目录
python -B code/exo/q1/run_wearing.py --config code/exo/q1/wearing-cases.json --output results/exo/q1/新的三状态目录
python -B code/exo/q1/compare_published_means.py --output results/exo/q1/新的文献对照目录
```

旧14行基线CSV仅作为既有测试的回归基准，位于results/exo/q1/EXO-Q1-001_2026-12-02/revision-03/baseline.csv。本次新运行EXO-Q1-003_2026-12-02复现该表及原30行三状态表，数据逐字节一致；新增的是符号核验、外部均值复算和更明确的I/E/A图表标记。

I=来源输入比较匹配，E=外推，A=迁移假设；它们都不等于目标个体已经验证。阈值图按离散场景画点，不连线暗示场景间插值；柱图零基线、两类人员共用纵轴。不增加无依据的误差条。

程序仅写新建输出目录及临时Matplotlib缓存，读取配置与本模块源码，run_baseline/check_q2_interface另读取乙已有simulator.py；只读子进程为git rev-parse HEAD。没有网络或自动安装行为。SymPy表达式由程序直接构造，不解析外部表达式字符串。

## 论文及交接

英文正文统一在paper/exo-2027/sections/q1-energy.tex，配图在figures/q1；中英文独立编译入口、预览与操作说明见paper/exo-2027/q1-draft/README.md。提交备注拟为“第一问初稿”。

当前为无疲劳反馈稳态基础。F可显式传入但不修正能耗，feedback非none拒绝；零速度/休息人体映射、休息电耗、目标设备标定未完成。乙的正式接口仍需字段映射、台阶适配和域接纳政策；现有回调检查是数值相同及拒绝外推检查，没有正式续航结果。第三问关节峰值独立建模，不从本模块平均功率直接推出。

本次不改乙的协议、q2程序、其他章节或共享main.tex。AI使用和命令记录见AI-USE.md及新实验目录。
