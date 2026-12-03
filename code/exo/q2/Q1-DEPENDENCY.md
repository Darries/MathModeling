# Q1依赖说明

2026-12-03，用户确认Q1已上传。新版Q2交付包不再重复包含`code/exo/q1/energy_model.py`，也不删除仓库中这份Q1源码。

Q2仍依赖该文件的`energy_model(person, terrain_segment, speed, device, assist, fatigue)`。当前核对仓库main与本地兼容版本的Git blob SHA均为`4410a59309d88ef24faa6e050b8ffa6af6b5e902`，MODEL_VERSION为q1-baseline-1.0.1。此SHA是文件blob，不是仓库提交号。

安装时把Q2文件放到已有MathModeling仓库的同名路径，保留Q1源码；只把Q2包解压到一个没有Q1的新目录不能独立运行，程序会明确报缺少Q1依赖。若甲之后更新签名或数学公式，应重新做接口和共用算例检查，不用旧包覆盖甲的新文件。

`code/exo/q2/q1_adapter.py`不是Q1模型副本，它负责把路线段与实际速度映射到甲的接口，必须保留。本轮未修改Q1数学模型，也未上传其副本。
