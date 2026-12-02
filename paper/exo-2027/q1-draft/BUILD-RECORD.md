# 第一问初稿：实际验证与编译记录

日期：2026-12-02（Asia/Shanghai）。基于origin/main的18ced458bd1692999ef14c11d45d95654db8a1ab，在独立detached worktree准备；旧工作区与未提交更改保留。当前为待用户确认的候选包，未推送。

## 计算与回归

实际命令、退出码及标准输出见results/exo/q1/EXO-Q1-003_2026-12-02/validation。全部6条命令退出0：22项既有单元测试、乙签名回调检查、15项SymPy检查、14行无设备计算、30行三状态计算及11行发表均值复算。两张数值CSV与历史版本逐字节一致；energy_model.py的SHA256为59e52147e2e9f5be15984b37f5d586fdc6763f2ed5fae4f79e4b75d04570bb4b。乙回调拒绝外推仍保留，没有续航结果。

Python3.12.14，Matplotlib3.10.8，NumPy2.5.5，SymPy1.14.0，mpmath1.3.0。随机种子不适用（确定性计算）。绘图及符号依赖锁定于code/exo/q1的requirements文件；未打包解释器、依赖、缓存或外部论文PDF。配置、源码哈希、源码快照和数值输出随实验保留。

## 编译与版面

本次实际使用latex-rescue的已审查标准库检查器，以XeLaTeX、no-shell-escape、until-stable及require-resolved参数分别编译q1-main.tex、q1-energy-zh.tex和仓库原main.tex。逐轮真实引擎命令、工作目录、退出码、源码及图片哈希在本目录validation内；检查器本身未重新分发。

XeTeX 3.141592653-2.6-0.999998（TeX Live 2026），kpathsea6.4.2；Poppler pdftoppm26.11.0。三个入口均2轮收敛，最终诊断为空；英文5页、中文6页、整体main11页。中英文共11页渲染后目视检查，公式、表格、三图与引用正常，无裁切。整体main仅用于接入编译检查，内容没有修改，其PDF不作为本次交付。

为在普通VS Code复算，附build-q1.ps1与build-zh.ps1，均定位自身目录，直接调用本机XeLaTeX两次、检查退出码，不下载安装程序，不使用PowerShell旧版本不支持的&&。本次编译由上述检查器驱动；不把脚本检查写成另一轮已执行编译。

## 记录公开处理

公开日志只替换本机任务目录前缀为<TASK_ROOT>。原始字节哈希、公开副本哈希和处理说明见实验validation/evidence-origin.json；原始本地日志保留。数值CSV、源码和图片未作文本替换。上传清单另记录所有候选文件大小和SHA256。

软件、代数及文献组均值对照均不能替代目标人体和设备验证。0.41是已确认参考；设备质量分布、20W机械输出、0.60机电效率、5W辅助电输入为构造设置。疲劳反馈、休息能耗和正式场景接入待完成，本文保持第一问初稿状态。
