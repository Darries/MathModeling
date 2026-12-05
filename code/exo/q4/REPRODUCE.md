# Q4 复现指南

从仓库根目录运行。使用 Python 3.13、Git 和完整 Git 历史。请使用普通克隆；已使用浅克隆时先补齐历史。依赖版本见 requirements-q4.txt。浮点与求解计时可能随平台变化。

```powershell
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r code/exo/q4/requirements-q4.txt
```

## 输入及版本

| 输入 | 版本或用途 |
|---|---|
| Q1/Q2 仿真与构造路线 | Git 提交 b0b1aac57f219523f1cf5497f8ac868fae7cf90d |
| Q3 关节模块 | Git 提交 72852cae922ea465feee82ab006f471c46a8ebad |
| Q3 断电续行 | 以 cb9bf6634b5a47b7a18d3f2f89ff2928c784b5ee 为上游的 depletion_upstream 固定副本 |
| Q3 步态碰撞 | code/exo/q3/gait 下的构造碰撞计算及独立测试 |
| 经济、投放与运维情景 | economics.yaml、deployment.json、operations.json |

两份冻结输入随本审阅分支提供，位于 results/exo/q4/EXO-Q4-001_2026-12-04。运行前可核对下表哈希。

| 文件 | 用途 | SHA-256 |
|---|---|---|
| common-path-benefit-10pct.csv | 同任务路线检查点，读取 case_id、common_prefix_fraction 和 distance_m（m） | a238ebf1119f1da30207ff7d7c9ed0277ad6efd292757aa24e3988b3113abee3 |
| candidate-depletion-model-replay.json | M0 固定任务回归对照 | 4479d879f453e2abba0675e4bf4e681dc81454f9e4daca61fb98026a65cf670c |

Windows 可用 Get-FileHash 核对输入。此处只读取冻结输入。使用其他检查点时可指定 --baseline；M0 的历史回归仍从上述固定路径读取对照。

## 运行

```powershell
$python = '.venv/Scripts/python.exe'
& $python -B code/exo/q4/run_all.py --module m0 --output results/exo/q4/repro-m0
& $python -B code/exo/q4/run_all.py --module all --seeds 11,29,47 --output results/exo/q4/repro-all
& $python -B code/exo/q4/run_all.py --module joint_gate --upstream results/exo/q4/repro-all --output results/exo/q4/repro-joint-gate
& $python -B code/exo/q4/audit_sensitivity.py results/exo/q4/repro-all results/exo/q4/repro-audit
```

每个 --output 必须是新目录。单独运行下游阶段时，用 --upstream 指定已有完整运行目录。all 输出 M0 与 Q4.2–Q4.6 的表格和图、validation.json 及 run_manifest.json；后者记录随机种子、输入哈希、运行命令、耗时及状态。joint_gate 单独输出文献压力标记与证据状态。绘图脚本和数据对应关系见论文 Q4_FIGURE_INDEX.md。

代谢能量主要使用 J、用电使用 Wh、时间步使用 s。经济与客流参数属于情景假设。最优值限于所测试的网格或资源配置；关节文献压力标记不能作为正式准入或事故概率。

## 协作记录

本次提交整理既有 Q4 计算、绘图、配置和复现说明，并在独立工作副本进行核查。Codex 参与整理范围、核对依赖和哈希、运行验证与撰写说明。人工主责为 Q4 负责组，另一名审阅人由团队指定。人工审阅结果以 PR 记录为准。

提交前在独立副本执行了 M0（7 项验收、146 项共享回归及基准输出），并用冻结集成输出分别复跑 Q4.3、Q4.5、跨模块验证和 joint_gate。以上均通过。本次未从空目录复跑完整 Q4.2–Q4.6 流程。

## 冻结证据与长轨迹

- results/exo/q4/EXO-Q4-integrated-2026-12-05 提供 M0–Q4.6 的冻结结果表、阶段配置、运行清单、验证和实验报告。
- EXO-Q4-joint-evidence-corrected-2026-12-05 提供 56 个候选的关节证据审查；EXO-Q4-review-sensitivity-2026-12-06 提供访问顺序与派发排序复算。
- results/exo/q4/REPRODUCTION-SHA256.csv 记录源与发布文件的哈希。五个 JSON 的本机路径改为仓库相对路径。六份 trace-*.csv 以 gzip 保存，解压后与冻结 CSV 同字节。冻结运行的图件随本包提供，正文定稿图件由论文主线维护。
- 需要重绘代表方案轨迹时，将冻结目录复制到新的本地目录，再在副本内解压这六份文件：对每一份 trace-*.csv.gz 删除最终 .gz 后缀，保留 trace-*.csv 文件名。图形脚本读取解压后的 CSV。完整流程的输出始终写入另一新目录。
- 集成结果和源哈希记录的是原冻结运行。当前代码的审查修订有独立版本记录，因此这些哈希用于追溯历史运行。

## 新增的车队边界与论文绘图

冻结集成运行是 2026-12-05 的历史证据。2026-12-06 边界运行提供 44 条路线仿真、42 条配置结果及输入哈希。7+1 是条件试点配置，关节放行仍待现场证据。现行接口要求正式同步证据带匹配的轨迹与配置指纹，详见 README。所有派发、价格及低能量密度均为构造情景。

以下命令从仓库根目录运行，输出使用新的目录或文件名。

```powershell
$run = 'results/exo/q4/EXO-Q4-integrated-2026-12-05'
$review = 'results/exo/q4/EXO-Q4-review-sensitivity-2026-12-06'
python -B code/exo/q4/fleet_boundary_cases.py $run results/exo/q4/repro-fleet-boundaries
python -B code/exo/q4/plot_grid_search_paths.py "$run/q43" q4-search-paths.pdf
python -B code/exo/q4/plot_dispatch_comparison.py "$review/dispatch_sensitivity.csv" q4-dispatch-comparison.pdf
```

本次上传以当前主分支为基线，保留团队已合并的论文源文件。仓库另行评审后可在论文中引用上述新数据和生成图表。不会随代码上传本机路径或未经核验的现场数据。
