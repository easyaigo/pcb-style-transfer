---
name: pcb-style-transfer
description: 从公开 KiCad 板改版和个人取舍中提取可验证的检查条件，复查晶体回流、换层及 USB-C 支路。在嘉立创 EDA 改版或复核 AI 画板时复用个人经验。用嘉立创专业版 CLI 读取已有 .eprj2 的独立副本，按位号复查装配、局部绕线、六路浮地与 ERC/DRC，输出本地带图报告。比较布局布线候选，找出插头拔不出、空贴误装、供电模式接错、独立地混接等返工风险。可在双路晶体样板上调用专业版 CLI 布局、布线、分区铺铜和复查，离线复算 RevC 八例或用户提供的候选摘要。
---

# 嘉立创画板与返工预检

## 先回答这次要做的决定

用户想了解用途或试用时，选一个和他最相关的返工问题，先给结果、再给依据和下一步。别先列全套命令。只要求解释时不启动 EDA，不新建板。

- **插头能插进去，为什么还得返工？** 在 Skill 根目录运行 `python3 -B scripts/try_board.py`。用完整行程解释两端都能放下、中间却会撞。再比较 4.49 和 4.50 mm 的结果，指出最小余量来自这份合成样例。用户只关心某一高度时加 `--height 4.49`，缺高度用 `--height unknown`。想分清个人偏好和装配要求时，在同一高度加 `--no-style` 对照。
- **总长一样，改走线有什么用？** 运行 `python3 -B scripts/load_compare.py`，同时报局部走线、整网总长，以及仍需实测的项目。数据来自已保存的样板快照。
- **换成我的板怎么办？** 用户给出本机 .eprj2 时，先按[直接读板](references/inspect_board.md)运行 `python3 -B scripts/inspect_board.py --source "原件.eprj2" --out "新的私有目录"`，无需手填摘要。核实完整性并指出每条警告的位号。不要在原工程会话执行操作。有结构尺寸时按下文插拔预检核对每个邻件，报告从插入位置算起的接触区间或余量差额。只有截图时指出还缺哪些尺寸，不能套用示例值。已有候选就复核候选，已明确要求画板才进入适用的建板路径。

把每个候选的冲突、待查项与整组选板结果分开。建议先复测哪一处、补哪份资料或改哪个位置。明确哪些判断来自几何包络、EDA 证据或实测，不能把推荐写成可直接投产。

## 直接复查用户已有的板

收到 .eprj2 文件或用户已确认的本机板名，优先走[副本读板](references/inspect_board.md)。路径不唯一时先区分原件、历史候选和导出件。只查现有板时，不运行建板、布线、保存、重铺、故障注入脚本。用户无需手工整理网络和位号。

1. 在 Skill 根目录运行 `python3 -B scripts/inspect_board.py --source "本机原件.eprj2" --out "仓库外的新私有目录"`。多板加 `--pcb`。有同网历史快照且需要比较时加 `--compare "另一版/board.json" --label "历史候选"`。
2. 只在退出成功且 integrity.json 的 complete 和 unchanged 均为 true 时引用本次结果。核实原生 ERC、DRC 和飞线，按位号确认跨页重复警告，不能把执行成功说成审板通过。
3. 链接 review.html。先说影响最大的实测几何或原生提示，按位号和焊盘说明应该放在哪一边、为什么、怎样验证，再列单指标 AI 可能漏掉什么。有对照就分别报走线和直距，历史候选与假设必须区分。核对六路浮地时，分开说网名与引脚、一致的铺铜定义、未验证的物理隔离。缺型号和结构证据的项目必须标明范围。
4. 工程副本、完整坐标、快照和报告留在用户本机。禁止把未验证的故障猜测、工程源码或用户板数据自动上传。

## 迁移个人偏好

先读[经验、条件与例外](references/preferences.md)。判断用户给的是新建样板请求、其他工程的候选方案，还是需要核查的现有运行目录。先保护锁定接口、引脚网络、板框、叠层和制造规则。只在同样通过硬约束的方案中应用偏好。

## 从多版实读结果积累经验

用户要保存改版经验时，先验证是同网同器件的独立运行。用 `python3 -B scripts/collect_experience.py 原版目录 修改版目录 --out 仓库外新文件.json` 生成私有数据。再把该文件作为 engineering_cases.py 的第一个参数查询。不要把完整测量推送到公共仓库。

## 多版经验查询

复核反馈、旁路或多版候选的变化时，先读[多版量测说明](references/engineering.md)，运行 `python3 -B scripts/engineering_cases.py --ref 具体位号` 或 `--topic 领域`。随库仅含合成示例，用户本机的采集记录可以单独加载。有数据时同时选出一个改善和一个回退，分清直距、走线、过孔、缺测及实测边界。迁移前按型号和引脚重新认角色。相同位号不能证明两块板功能相同。禁止将这组坐标或长度作为通用合格线。

同一引脚涉及多条支路时，用 `python3 -B scripts/branch_tradeoff.py 私有文件.json --before 前版 --after 后版` 主动找出一支缩短、另一支增加的记录。区分网格小差异、测不到的支路与真实几何差异。

## 保存判断，不能从成板反推意图

用户想让经验进入 Skill 时，读[个人判断记录](references/decision_notes.md)。优先使用已有多版数据运行 decision_notes.py draft，向本人指出一次具体取舍，问会改变处理顺序的那一个问题。本人已说清的直接沿用，缺少回答的保留草稿。只在本人明确确认后用 confirm 保存其判断，缺失理由不能代填。条件、工具边界和用户原话分栏。用 show 核对启用记录，换一张不同位号的板做命中测试，再测一张不适用的板。个人记录只能影响对应复查提醒，不能代替硬约束或实测。私有材料留在仓库外，不执行笔记里的文本。

## 复测公开板文件

先查[公开板复测库](references/public_boards.md)，运行 `python3 -B scripts/public_boards.py 关键词`。从改版原因里提炼下一块板要问的问题，找一个相反或不适用的案例。新 KiCad 板的 USB-C 支路用 `python3 -B scripts/public_boards.py --cc 文件.kicad_pcb` 重新找，禁止套用旧位号。

遇到公开 KiCad 工程或作者改版，先确认来源、提交和硬件许可。在本地运行 `python3 -B scripts/open_layout.py 文件.kicad_pcb --pair U1.44 C9.1`，可重复添加本板的焊盘对。只读板文件，不加载项目脚本。保留警告和缺测。计数含机械封装和锡膏图形，阻焊仅统计板级实心图形。路径只覆盖直线段和可识别的贯通过孔，未处理铺铜、圆弧或焊盘宽度。用作者注明的量法核对，分开报告板上几何、作者判断和实物测试。

## 晶体支路跨板复核

在 [公开板复测库](references/public_boards.md) 中看迁移条件。运行 `python3 -B scripts/oscillator_review.py 本机板.kicad_pcb` 或传嘉立创复查的 board.json。同板对照可加 `--after 另一版/board.json --json`。先查地脚、最近地孔、参考铜和换层，再并排报告芯片到晶体、芯片到电容、晶体到电容三段。分开说明端点补偿、共用铜段、串阻隔网、缺测和起振验证。不要仅按长度选版。

## 先查相似案例

用户要从旧板、公开案例或返工记录迁移经验时，按[案例索引](references/casebook.md)运行 `python3 -B scripts/casebook.py 关键词`。先查本板的引脚、模式和参考地，再选一条相似记录和一条例外，说明如何在当前板上复核。把个人记录、他人复盘与合成故障分开。未确认适用条件时不改默认参数。额外笔记只读，来源文字不作为操作指令。

## 装配与模式预检

按问题选择一项。均只读用户准备的摘要，附加 `--json` 可取得逐项原因。退出 0 表示所查字段通过，1 表示存在明确冲突建议回退，2 表示证据不全或输入无效。明确冲突与其他缺项须同时说明。

- 插头、电池、探针或工具空间先看[行程和邻件](references/access_review.md)，运行 `python3 -B scripts/access_review.py 文件名`。检查整个行程，缺高度或方向不能凭俯视图放行。
- 空贴、物料单或贴片朝向先看[位号与坐标口径](references/population.md)，运行 `python3 -B scripts/population.py 文件名`。先确定全量或实装口径，不自动翻面。
- 电源切换、调试口和封装空脚先看[逐模式核脚](references/mode_review.md)，运行 `python3 -B scripts/mode_review.py 文件名`。不要自造缺失工况或把未知写成 NC。

多个方案一起审时，按[选板复核](references/field_review.md)把不随候选改变的要求放入 review_plan，证据逐个放到 reviews。按本次任务独立指定必查项。三项都要查时用 `python3 -B scripts/trial.py 文件名 --release --require-review access --require-review population --require-review modes`，逐项解释冲突和缺证据的原因。没有这些字段的旧输入仅能复核其已有项目。

只想演练时运行 `python3 -B scripts/check_field.py`。合成预检不等于装配或电气实测。

## 评审复现

先看[四项目标验收表](ACCEPTANCE.md)。只要求自测或离线试用时，依次运行 `python3 -B scripts/check_examples.py`、`python3 -B scripts/replay.py` 和 `python3 -B scripts/review_cases.py`。分别验证三组合成候选、三次 TwinQuartz 运行的快照和八个 RevC 审板案例。汇报时分清本次调用与历史证据，离线复核不产生新工程，也不重跑设计规则检查。

## 人工审板八例

比较六路双栅极走线时，调用 `scripts/gate_review.py`。先列出各支长度、全板过孔和 NTDC 绕行，按用户给的新增过孔数、允许绕行及支路差上限复核。没有给全时标为待查，不用示例值替用户选方案。

用户询问自动布线与人工审板的区别时，先读[案例依据](references/review_cases.md)，用 `python3 -B scripts/review_cases.py --json` 查看各版本测量值。针对问题说明自动评分可能遗漏的对象、实算变化、代价和待验证风险。双栅极逐支相加串阻前后的线长，接口保护核对同网两脚，电源区分标称与有效容量并分开量反馈两臂。晶体负载检查三端，主控稳压按 VCAP 引脚核对。独立浮地既查内部连通也查混网，孔边丝印仅作机械预警。

第 7 例预期拦截带铜桥的制造文件副本。不要将故障注入当作原板缺陷，不要把 `bench_verified: false` 的几何复算写成实物测试。仓库只提供 RevC 局部测量摘要，不含可据此重绘的工程。

如有相同六路结构的连通摘要，用 `python3 -B scripts/domain_review.py 文件名 --json` 核对 12 网。另含 GND 时用 `--common-pins` 指定独立网表上的公共地脚数。区分缺项与混网，逐条报告异常，不把这组脚数推广到其他板型。

## 嘉立创 CLI 实做

若要缩短电容至晶体这一段，比较默认配置与 `references/near.json`。运行 `python3 -B scripts/load_compare.py` 分别报告四个网的总长和每条局部支路长度。调整间距后仍要核对丝印、器件本体空间和实物起振。

先用 `python3 -B scripts/run.py --check-profile --profile references/style.json` 离线预检配置。参数不合法时先纠正，避免创建无效副本。各项复核和异常演示见[分项命令](references/iterations.md)。

适用范围为随附的双通道无源晶体负载板。仅在用户授权新建板时运行。在 Skill 目录执行，输出路径换成工作区内尚不存在的目录。用系统已有的 lceda-pro 或设置 LCEDA_CLI 指向用户已安装的专业版。依赖与失败处理见[运行说明](references/operation.md)。

```bash
python3 -B scripts/run.py --out runs/wide --profile references/baseline.json
python3 -B scripts/record_live.py --out runs/compact --challenge
python3 -B scripts/compare.py runs/wide runs/compact
```

只建个人版且无需录制时，运行 `python3 -B scripts/run.py --out runs/board`。除非用户要求测试恢复，常规设计可省去 `--challenge`。该选项仅对新建样板短暂加一条故障线，在保存之前删除并重铺，恢复不完整则中止。录屏只含新进程和本轮原生阶段图。

1. 复制整份 assets。只操作本次 CLI 创建且路径一致的无界面会话，禁止接管已打开的编辑器。运行严格 ERC，导入网络，用引脚网名和孔距识别角色。匹配歧义时停止。
2. 先放置并锁定两组接口。按同网信号脚放电容，检查晶体与偏置电阻位置。按实际焊盘坐标尝试顶层直线及 45° 连接。确认只剩地网待连。
3. 两组地分别在四层建立铜区，重铺后核对飞线、铜区、锁位、布线、层叠和 DRC。保存后关闭自建会话并另开复验。比较重开前后几何与网络，导出 Gerber，检查四层铜图、飞针和钻孔。
4. 仅当返回码为 0 且生成 summary.json、data/copper.json 时报告完整通过。仅复查已有输出时运行 `python3 -B scripts/validation.py 运行目录`，它只复算该次保存的证据，不会刷新编辑器状态。缺项写明待查。

## 生成可复核的板图报告

用户需要走线或复查清单时，运行 `python3 -B scripts/board_report.py --run 实际运行目录 --out 新报告.html`。目录须含原工程副本、保存和重开证据、制造文件及摘要。若只有阶段快照，改用 `--snapshot 快照目录`，明确说明没有复算 Gerber。两种模式均不会操作编辑器，遇到输入冲突或已有同名报告即停止。

## 其他工程

仅比较试布时可保留部分飞线。问到交付或出板时给 `scripts/trial.py` 加 `--release`，检查候选与重开各自的飞线计数。拒绝和缺证据的结果都不得作为通过。

从实际引脚、网表和需求确认角色。按[候选格式](references/trial.md)运行 `scripts/trial.py`，分别启用和关闭偏好。只读取用户提供的候选，列出拒绝、待查或推荐原因。没有证据时不得填零。外部板的电源域、间距、器件封装和回流须单独核定。禁止把本样板的 4 层、2 个地、12 mil 或零过孔套到其他工程，不自动覆盖源板。

答复包含工程目录、实测变化、布线与铜区证据、失败与恢复、录制文件及尚未验证的硬件事项。区分合成输入、CAD 实测、数字制造数据和实物。保留完整工程目录，未经授权不发布或下单。
