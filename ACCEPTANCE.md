# 目标验收表

项目为“个人风格绘制迁移skill”，AI Agent 赛道。按布局、布线、铺铜、复查四项目标验收。下表仅覆盖随附 TwinQuartz 工程，数字检查与台架测试分开记录。复现环境和命令见 [中文 README](README.md)。

|目标|通过条件|记录结果|核查入口|
|---|---|---|---|
|01　布局|按网络和孔距识别角色，J5、J6 固定，保存重开后位置和引脚不变|通过。10 件、22 个焊盘、6 个网。电容信号脚按接口对齐|[角色](examples/captured/compact/profile.json) · [布局](examples/captured/compact/place.json)|
|02　局部布线|只用顶层直线与 45° 线段接 4 个信号网，0 过孔，飞线 16 → 4|通过。宽松版 36 段、70.97602 mm，个人版 28 段、63.40088 mm。同一原理图和板框，改变电容布局|[宽松版走线](examples/captured/wide/route.json) · [个人版走线](examples/captured/compact/route.json)|
|03　分区铺铜|GND_A、GND_B 在 1、15、16、2 层各成一区。重建 8 区后飞线清零|通过。8 区重铺，4 → 0。变参数版采用 30 mil 退边、110 mil 分区间距|[重铺结果](examples/captured/compact/pour.json) · [变参数轮廓](examples/captured/custom/recheck.json)|
|04　保存与复查|四层与网表保持，原生 ERC、DRC、飞线均零，重开几何一致。四层铜图、钻孔和飞针数据未发现混网|通过。重开 0 / 0 / 0，22 个镀通孔、6 网通过导出文件检查|[保存](examples/captured/compact/verify.json) · [重开](examples/captured/compact/recheck.json) · [导出数据复核代码](scripts/coppercheck.py)|
|附加　故障恢复|错误被原生 DRC 捕获，删除临时线后重铺，恢复到试验前状态|通过。错线产生 1 组错误，清除后 0 组。只适用于本次测试线|[故障与恢复](examples/captured/compact/challenge.json) · [代码](scripts/challenge.js)|

## 增补验收 · 直接读本机工程

按[直接读板说明](references/inspect_board.md)操作。本机 RevC 交付版独立副本验证结果如下，私有工程不随库分发。换一块板时按板自身数据核对。

|检查|复核结果和边界|
|---|---|
|原件保护|仅读取副本会话。原件 SHA-256、字节数、修改时间不变，结束时单独关闭本次会话|
|自动采集|读到 4 页、191 个器件、618 个引脚、1543 段铜线、134 个过孔、10 个铺铜定义。原生 DRC 和飞线均为 0，ERC 有 1 条去重后的警告|
|工程复核|识别到安装孔与模块投影重叠的待核项。六路各两条栅极支路能分段量出。未实物装配，未做隔离耐压测试|
|复现|无 EDA 可运行 `python3 -B -m unittest discover -s tests -q`。覆盖错误会话、重复 ERC、封装方向、跨层走线、跨域源极与报告转义等合成场景|

## 另验 RevC 八例的离线复算

使用[局部测量摘要](examples/review/measurements.json)，从仓库根目录运行 `python3 -B scripts/review_cases.py --json`。预期 `cases` 长度为 8，`bench_verified` 为 `false`。详见[数据来源和逐例口径](references/review_cases.md)。本命令只检查复算逻辑，不会重绘 RevC、向工程注入故障或开展台架试验。

|核查对象|随库数据的预期结果|
|---|---|
|双栅极、接口保护|六路最大支路长度差约 2.74 → 0.17 mm。最近保护脚由 U9.3 变为 U9.4|
|输入滤波、降压反馈|标称容量 0.3 → 14.4 µF，有效值留空。上臂变长、下臂变短|
|晶体负载、主控稳压|晶体网过孔清零，负载支路变长。两条 VCAP 路径均缩短|
|独立浮地、安装孔|参考文件两路摘要未见异常，铜桥副本混网拦截。孔边与丝印包围盒的名义间隔由负转正|

## 评审复现清单

1. 运行 `python3 -B scripts/check_examples.py`。预期 3/3，依次检查偏好开关、硬冲突回退、缺少重开记录待查。数据为合成候选。
2. 运行 `python3 -B scripts/replay.py --json`。复算三组 2026 年 12 月 27 日留存的 CAD 快照。只验证记录，未连接编辑器。
3. 复算上表八例，再运行 `python3 -B -m unittest discover -s tests -v`。预期全部自动化测试通过，其中 8 项对应 RevC 案例。
4. 按 [安装与运行步骤](README.md) 运行 CLI。每次创建新的独立副本。在 `data/challenge.json` 查 observed、removed、stable、restored，保存前测试错误必须已经撤销。再用 `scripts/validation.py` 对新输出复核，查看 `verified_gerber` 和 `probes`。
5. 对照 [演示章节](docs/VIDEO.md)。样板需要外部驱动。电容负载匹配、实际起振、生产和跨模型兼容性均未作为已通过项目。

[各次复跑的摘要和环境](docs/run-results.json)只保留与验收相关的数值，铜图验证须以新导出的文件重跑。工具使用两种栅格精度，不证明加工间距、绝缘等级或电磁兼容性。

## 十轮改进复核

见[分项复现命令](references/iterations.md)和[每轮实测与 Git 记录](https://easyaigo.github.io/pcb-style-transfer/rounds/)。负向示例的预期行为是拦截。

- 输入和布局。重复键、参数拼写错误、错接和焊盘错位都要被拒绝。
- 布线和铜区。断段、悬空、中心线跨网相交、两侧地铜相触均应被拒绝。几何检查不能代替原生 DRC 和制造文件复核。
- 异常恢复。只有预定线与接口地脚的顶层零间距被检出且恢复记录一致时才通过。布尔值不得替代计数或层号。
- 新板试验。12 月 29 日 380 mil 电容布局的四个电容到晶体支路各 3.97908 mm，四网共 63.40088 mm。22 个通孔、6 网、8 区，重开 ERC、DRC、飞线均为 0。起振与实物尚未验证。
- 人工取舍。栅极分支比较需要明确预算，混网与缺少独立浮地证据须分开报告。中间试布不能当作零飞线交付。
- 报告。离线模式仅复算阶段证据，完整模式另核对制造文件。缺失必要输入或已有同名报告时退出非零。

## 三轮案例复核

[复现与证据范围](references/field_review.md)

|验收项|操作与预期|
|---|---|
|来源可分辨|运行 `python3 -B scripts/casebook.py --source 公开` 得 13 条带作者原文的记录，改为个人得 6 条|
|冲突、缺失和通过能区分|运行 `python3 -B scripts/check_field.py` 得 9/9，示例不改写文件|
|全局要求优先于偏好|运行 `python3 -B scripts/trial.py examples/05_assembly.json --release` 推荐 A，B 因拔出包络与支架重叠被拦截。关闭偏好也不能绕过|
|整项资料丢失|对旧的 01_choice.json 增加 `--release --require-review access`，应待查并退出 2|
