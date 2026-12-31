# 嘉立创画板 Skill · 复用旧板经验，提前发现返工风险

**给经常改版、又要复查 AI 布局布线的人。** 上一版挪过的接口、调过的晶体电容、必须分开的地，换张原理图还得重新交代。这个 Skill 把这些经验写成可检查的规则，帮你判断**哪一版值得留下、哪里必须改、还缺什么资料**。

**自己的板子不用填表。** 给一份本机 `.eprj2`，嘉立创 CLI 自动在独立副本上检查。打开本地报告，按位号看局部走线图、可能后果和建议改法。比如，反馈电阻离芯片脚不到 3 mm，实际走线却绕了 10 mm 以上。工程师会先查分压中点走向，再决定是否移动电阻。

**[拖动插头试一试](https://easyaigo.github.io/pcb-style-transfer/film/#decision)** · [看实际画板](https://easyaigo.github.io/pcb-style-transfer/film/#t=116.667) · [完整视频](https://easyaigo.github.io/pcb-style-transfer/film/) · [验收表](ACCEPTANCE.md)

**[怎样让它学会我的判断](references/decision_notes.md)**　发现两条支路一长一短，工具先问你按什么顺序检查。确认后，下一块板遇到相同电路就会提示先查哪一处。只保存草稿时不会改变建议。

**[从 17 份公开 PCB 学改版](references/public_boards.md)**　为什么两版 R5、R6 同名却不能照搬？先用 `python3 -B scripts/public_boards.py USB-C` 看作者改了什么，再在另一块板用触点找出两条支路。

|你现在遇到什么问题|给它什么|它会交给你什么|
|---|---|---|
|我自己的板子能直接查吗|本机已保存的 .eprj2 和嘉立创专业版 CLI|[复制并读取原板](references/inspect_board.md)，自动取器件、引脚、走线、过孔、铺铜与 ERC/DRC/飞线，无需手填表格|
|换了位号，还想沿用自己的布局和走线习惯|随附 TwinQuartz 模板、个人偏好、嘉立创 EDA 专业版 CLI|单独生成样板，锁定接口、布线、分地铺铜，保存重开后给出走线对比和检查记录|
|两版检查都过了，装起来是否还有问题|[候选摘要](references/field_review.md)、结构尺寸、实装清单或供电模式|按提供的条件逐版列出冲突、缺项和推荐理由。缺关键尺寸会要求补测|
|总线长没变，晶体附近的线到底有没有变短|随附两版 CAD 快照，或自己的[同格式快照](references/iterations.md)|分别量局部支路和总长，指出改善发生在哪里、代价转移到了哪里|

**使用范围**　公开版能直接写板的是随附的双路晶体样板。其他本地 .eprj2 可直接读副本。比较多版装配条件仍需结构信息。RevC 提供八个局部案例供复算。模拟选板、CAD 检查和实物试装是三种不同的证据。

#嘉立创EDA AI生态热身赛

**EasyAI** · AI Agent 赛道 · 参赛项目「个人风格绘制迁移skill」

## 直接复查自己的 PCB

准备好已保存的单文件工程，启动嘉立创 EDA 专业版，在仓库根目录运行。Python 3.8+ 即可，不需要额外 Python 包。找不到程序时加 `--cli "/实际路径/lceda-pro"`。

```bash
python3 -B scripts/inspect_board.py --source "/项目/我的板.eprj2" --out "$HOME/pcb-private/review-01"
```

在新目录打开 **review.html**。报告包含原生检查、非金属化圆孔、可识别的两端网络和针对特定器件的工程建议。原件只做复制和指纹校验。多 PCB、对照另一版、适用料号、失败处理见[使用说明](references/inspect_board.md)。

|看到的现象|AI 如果只看一个指标|工程师会先查什么|
|---|---|---|
|板上 DRC 没报错，外壳却可能挡孔|只检查铜到孔边的距离|按实际料号把针排和壳体投影到孔位，再查螺钉与工具空间|
|晶体就在 MCU 边上|用两个器件中心的距离判断|从每个振荡脚分别追到晶体和负载电容，检查换层与回流|
|六路驱动排得一样整齐|看六个地名或整网总长度|逐路追到模块、驱动和 MOS 源极，分开量两条栅极支路|

这些是复查策略。是否能装、能否稳定起振和实物隔离效果需要进一步验证。随库不含个人原板和完整审板报告。

## 每次改完，经验怎么留下来？

把两次或更多次直接复查的结果目录交给 [collect_experience.py](scripts/collect_experience.py)，可自动提取能匹配的同一对引脚，保存本地多版经验库。不用手填位号表。下次按位号回看哪些线变短、哪里多了过孔、哪些结果缺少证据。

```bash
python3 -B scripts/engineering_cases.py --ref R91 --before demo1 --after demo2
```

这里用独立构造的教学例子演示“摆得更近，反而绕得更远”。自己的实板数据保留在本机。[从两次复查开始积累](references/engineering.md)

## 试一次，插头能拔出来吗？

下载仓库后，在包含 `SKILL.md` 的目录运行下面一行。只用 Python 3.8+，无需 EDA 或模型密钥，不写入 PCB。

```bash
python3 -B scripts/try_board.py
```

同一份[合成装配数据](examples/05_assembly.json)，前四行只改 B 方案的支架底面高度，A 的底面固定在 5 mm。最后模拟两版都只有俯视图。P1 插头顶面在 4 mm，本例要求净距至少 0.50 mm。

|支架底面|如果只看有没有碰到|复查后怎么选|
|---|---|---|
|3.00 mm|起点和终点都放得下|拔出 4 至 10 mm 之间会接触或重叠，选 A|
|4.49 mm|已经有缝|还差 0.01 mm，选 A|
|4.50 mm|已有 0.50 mm 净距|两版均可选，按个人偏好选 B|
|仅 B 未知|没法判断 B|B 待查，资料完整的 A 仍可选|
|两版都未知|没有侧视尺寸|都待查，不推荐任何一版。用 `--both-unknown` 单独复现|

加 `--height 4.50 --no-style` 可看到关闭偏好后改选总线更短的 A。加 `--height unknown` 可单独试缺资料。这个数值只适用于本例，未计装配公差。

**用自己的尺寸**　复制 [插拔样例](examples/field/access.json)（默认底面 5 mm，预期通过），按[填表说明](references/access_review.md)录入插头、邻件、方向、行程和余量。运行 `python3 -B scripts/access_review.py 我的插头.json`，结果会指出具体邻件和干涉区段。缺高度请填 `null`。

## AI 选了 B，为什么我改选 A？

**[▶ 完整参赛视频与简介](https://easyaigo.github.io/pcb-style-transfer/film/)**　07:42 · 1080p · 中文合成旁白与字幕 · 36 个章节

B 命中全部 6 条画板偏好，A 只命中 3 条。插头在起点和终点都放得下，拔到一半却会撞上 B 的支架。给同一组模拟候选补上装配与接线资料，助手就从 B 改选 A。**把 B 的支架抬高 2 mm，推荐又变了。**

[拖动插头，亲手改一次选板结果](https://easyaigo.github.io/pcb-style-transfer/film/#decision) · [搜索 19 条画板经验](https://easyaigo.github.io/pcb-style-transfer/film/cases.html) · [五次复跑原始输出](https://easyaigo.github.io/pcb-style-transfer/film/choice.json)

[00:19 B 改选 A](https://easyaigo.github.io/pcb-style-transfer/film/#t=19.333) · [00:32 我的插座与作者的徽章](https://easyaigo.github.io/pcb-style-transfer/film/#t=32.0) · [01:26 第六轮走线对照](https://easyaigo.github.io/pcb-style-transfer/film/#t=86.583) · [01:56 原速画板](https://easyaigo.github.io/pcb-style-transfer/film/#t=116.667) · [03:38 RevC 八例](https://easyaigo.github.io/pcb-style-transfer/film/#t=218.417) · [06:05 空贴与误装](https://easyaigo.github.io/pcb-style-transfer/film/#t=365.667) · [06:58 缺资料会怎样](https://easyaigo.github.io/pcb-style-transfer/film/#t=418.25)

第六轮用嘉立创 EDA 专业版 CLI 实际绘制 TwinQuartz。四颗电容各移近晶体 40 mil，电容至晶体的走线由 4.99508 缩到 3.97908 mm，每条缩短 **20.34%**。接口一侧多走同样的长度，四网合计仍是 63.40088 mm。起振表现还需实测。

[切换两版走线](https://easyaigo.github.io/pcb-style-transfer/film/#compare) · [审板报告](https://easyaigo.github.io/pcb-style-transfer/film/report.html) · [十轮视频与对应 Git 提交](https://easyaigo.github.io/pcb-style-transfer/rounds/) · [第六轮独立原速录像](https://easyaigo.github.io/pcb-style-transfer/rounds/#live) · [十项复现命令](references/iterations.md)

[直接播放 MP4](https://easyaigo.github.io/pcb-style-transfer/film/demo.mp4) · [下载字幕](https://easyaigo.github.io/pcb-style-transfer/film/demo.srt) · [旁白全文](https://easyaigo.github.io/pcb-style-transfer/film/transcript.txt)

让 AI 只按驱动网的走线总长选方案，它可能会淘汰多走了 0.10 mm 的分叉版。把串联电阻两侧的线段相加，分别量到两只管子的栅极，却发现两条路径都缩短了，长度差也从 2.62 mm 降到 0.17 mm。为此全板多用了两个过孔。工程师还得看回流、绕行和实测波形，才能决定是否采用这版。

**[目标验收表](ACCEPTANCE.md)** · [演示章节与说明](docs/VIDEO.md) · [八例数据与审板依据](references/review_cases.md) · [Skill 入口](SKILL.md) · [实跑与参数](references/operation.md) · [习惯的来源与例外](references/preferences.md)

![同一原理图与板框的两次布局实测](docs/comparison.png)

## 用一个现象查以前的返工

[画板案例索引](references/casebook.md)收录 6 条本项目经验和 13 条有原文的公开复盘。按问题查证据，带自己的历史笔记也能离线使用。比如搜索“回流”，既能看到六路浮地混接的故障试验，也能看到一块音频板保留共地的取舍。

```bash
python3 -B scripts/casebook.py 插拔
python3 -B scripts/casebook.py --stage 铺铜 回流
```

## 偏好全中，为什么仍要换一个方案？

[三轮迭代与复核方法](references/field_review.md)给同一组候选加入插头行程、实装清单和供电模式。以下命令可在仓库根目录用 Python 3.8+ 直接复现。

```bash
python3 -B scripts/trial.py examples/01_choice.json --release
python3 -B scripts/trial.py examples/05_assembly.json --release --require-review access --require-review population --require-review modes
```

第一次推荐 B。第二次 B 仍命中 6/6，拔出途中却与支架的包络重叠，改荐 A。把副本中 B 的支架下表面从 3 mm 提到 5 mm，个人偏好才重新影响选择。输入为合成数据，程序不修改 PCB，不代表已验证实物。

## 九个装配与接线反例

运行 `python3 -B scripts/check_field.py`，预期 9/9 个判定符合预期。程序在内存里改变一项条件，展示同一个场景如何分成通过、回退和待查。均为合成数据，不操作编辑器。

|复核入口|可单独运行的命令|预期观察|
|---|---|---|
|[插头行程](references/access_review.md)|`python3 -B scripts/access_review.py examples/field/access.json`|支架在上方，通过。降低支架后拔出途中包络重叠|
|[物料与坐标](references/population.md)|`python3 -B scripts/population.py examples/field/population.json`|全量四位、实装三位，通过。把实装位换成预留位会回退|
|[供电模式与 NC](references/mode_review.md)|`python3 -B scripts/mode_review.py examples/field/modes.json`|LOW 仍使用高档电源，预期回退并退出 1|

## 先在本地跑一遍

需要检查个人参数、复查走线或排查具体报错时，见[逐项复现命令和预期结果](references/iterations.md)。

下载并解压仓库源码，在包含 `SKILL.md` 的根目录打开终端。也可用下面的 Git 命令获取源码。**离线测试只需 Python 3.8 或更新版本**，无需账号、额外 Python 包、模型密钥或 EDA 客户端。以下命令用 Linux 的 `python3`，Windows 可用 `py -3`。

```bash
git clone https://github.com/easyaigo/pcb-style-transfer.git
cd pcb-style-transfer
```

```bash
python3 -B scripts/check_examples.py
python3 -B scripts/replay.py
python3 -B scripts/review_cases.py
python3 -B -m unittest discover -s tests -v
```

预期依次看到 `3/3 offline examples passed`、三组嘉立创快照各一行 PASS、八条审板结果及复核建议、全部自动化测试通过。非零退出码表示检查未完成或结果不符。

### 八个案例里，哪些数字容易误导决策？

运行 `python3 -B scripts/review_cases.py --json` 可查看分支明细和差值。下表摘自[编码器模拟器 RevC 测量摘要](examples/review/measurements.json)，各例比较的版本和计算口径见[案例详解](references/review_cases.md)。

|案例|单看一个数字容易漏掉什么|工程师再查什么|
|---|---|---|
|01 双栅极|第 2 路驱动网稍长，但改为分叉后六路中最大的两支长度差从 2.74 降至 0.17 mm|逐支量到栅极，检查源极回流和开关波形|
|02 接口保护|只量到 U9.3 多了 1.22 mm，计入同网 U9.4 后最近保护脚从 15.60 缩至 12.83 mm|同时检查两个焊盘及静电泄放回路|
|03 输入滤波|历史修正把标称容量从 0.3 加到 14.4 µF，工作偏压下的有效值仍未知|核对器件曲线和输入纹波|
|04 降压反馈|全网缩短约 4.67 mm，上臂反而增长约 0.59 mm|分开量两臂，复核开关节点与取样回路|
|05 晶体负载|过孔从 2 减到 0，晶体到电容却从 2.44 增至 4.01 mm|连同主控一起核对三端、负载和起振|
|06 主控稳压|电容靠近芯片仍可能离目标脚很远，VCAP2 路径从 14.48 缩至 2.90 mm|按稳压脚找对应电容，复核回流和启动|
|07 独立浮地|人为加铜桥后，两路各自内部仍连通，跨网检查才发现混接|逐路检查独立参考和公共回线，拦截故障副本|
|08 安装孔|孔边到丝印包围盒从 −1.60 变为 2.84 mm，仍无法确认能拧紧螺钉|核对器件本体、垫片和工具空间|

历史版已有 AI 辅助。八例用于复算工程测量摘要和说明人工审板判断，未做人与模型的对照试验。第 7 例只对制造文件的测试副本注入故障，输出“混网拦截”符合预期。仓库不含 RevC 原工程，命令不会改板或调用编辑器。`bench_verified` 为 `false`，表示尚无实物测试结论。可实际写板并从头复跑的是下文的 TwinQuartz。

### 三个可单独运行的决策案例

三份输入均是合成数据，便于观察助手何时推荐、何时叫停。运行命令后核对最后一行，使用 `--json` 可查看结构化依据。

|案例|命令|预期结果|
|---|---|---|
|1　同一组候选，改变偏好|`python3 -B scripts/trial.py examples/01_choice.json`|推荐 B，命中 6/6。追加 `--no-style` 推荐 A，A 总长更短|
|2　即使偏好全中也要回退|`python3 -B scripts/trial.py examples/02_reject.json`|C 回退。J5 移位、飞线增加、两地混接|
|3　不能把缺数据填成零|`python3 -B scripts/trial.py examples/03_review.json`|D 待查。缺失重开后的 DRC 记录|

这些命令不会修改 PCB。回退是评估建议。真实写板时如何撤销错误见下方故障试验。[候选数据格式与位号迁移](references/trial.md)

### 四组真实工程数据都能离线复核

[随库快照](examples/captured)取自 2026 年 12 月 27 日三次独立操作和 12 月 29 日的电容位置试验，保留坐标、线路、铺铜、原生检查结果和故障现场数据。验证器会从线段重算长度，核对层、锁位、铜区以及重开前后的一致性。此步骤不调用编辑器，不重新执行原生 ERC、DRC 或 Gerber 检查。

|样板|命令|预期结果|
|---|---|---|
|宽松布局|`python3 -B scripts/replay.py wide`|36 段，70.97602 mm，重开后 ERC、DRC、飞线为 0|
|个人偏好与故障恢复|`python3 -B scripts/replay.py compact`|28 段，63.40088 mm，`detected_and_removed`|
|调整参数|`python3 -B scripts/replay.py custom`|14 mil 线宽，110 mil 分区间隔，28 段，63.40088 mm|
|电容靠近晶体| `python3 -B scripts/load_compare.py` |四条电容支路各缩短 1.016 mm，四网总长不变|

### 从工程快照生成审板报告

```bash
python3 -B scripts/board_report.py --snapshot examples/captured/near --out runs/near-snapshot.html
```

报告包括按焊盘重绘的顶层走线、四个网的长度、每层两区间隔、撤回检查和输入文件指纹。输出使用新文件名，原有报告不会覆盖。若要核对制造文件，请在配置好下文的专业版和 Python 环境后运行两条命令。

```bash
python3 -B scripts/record_live.py --out runs/near --profile references/near.json --challenge
python3 -B scripts/board_report.py --run runs/near --out runs/near-checked.html
```

`--run` 会读取本次保存证据，重算 Gerber、钻孔及飞针数据。两种方式都只验证数字文件，不表示起振或量产性能已经过实测。

## 安装 Skill 与真实写板

使用支持 SKILL.md 的 Agent 时，把仓库根目录作为名为 `pcb-style-transfer` 的 Skill 安装到该客户端的技能目录。若同名 Skill 已存在，请把本版留在独立工作区，避免覆盖。直接运行脚本无需安装 Agent。

可以向 Agent 发送下面的任务。

> 用 pcb-style-transfer 在新目录生成 TwinQuartz 的宽松版和个人版，保留原始模板。个人版录制一次临时错接及恢复。列出飞线变化、锁位、四层铜区、重开 ERC 和 DRC，再比较四条信号网长度。如果证据不足就停止并说明原因。

### 1. 准备环境

实测为 Ubuntu 图形登录环境、Python 3.8、嘉立创 EDA 专业版 4.1.105.0339a6cd。安装并启动带 CLI 的专业版桌面客户端，确认本机桥接可用。Ubuntu 可使用下列系统包。若已安装相应依赖，可跳过安装命令。使用系统 Python 读取这些包。

```bash
sudo apt-get install python3-numpy python3-opencv python3-cairo python3-gi python3-gi-cairo gir1.2-pango-1.0 ffmpeg fonts-noto-cjk
python3 -B -c "import cairo, cv2, numpy, gi; gi.require_version('PangoCairo','1.0'); from gi.repository import PangoCairo"
export LCEDA_CLI="$(command -v lceda-pro)"
"$LCEDA_CLI" doctor
```

若命令不在 PATH，请把 LCEDA_CLI 设置为本机专业版可执行文件的绝对路径。确认 doctor 返回的 `connected` 和 `versionMatch` 均为 true。遇到 `Bridge not ready` 时先启动客户端、核对 CLI 和客户端版本，换一个新的输出目录重试。录制还需要 Linux PTY、PangoCairo 和支持 libx264 的 FFmpeg。

### 2. 在嘉立创中复跑

每条命令的输出目录都应尚不存在。三种配置使用同一个 [TwinQuartz 模板](assets)，不会接管用户已有编辑会话。录制时还会新建 `runs/compact_record`。

```bash
python3 -B scripts/run.py --out runs/wide --profile references/baseline.json
python3 -B scripts/record_live.py --out runs/compact --challenge
python3 -B scripts/compare.py runs/wide runs/compact
python3 -B scripts/run.py --out runs/custom --profile references/custom.json
python3 -B scripts/validation.py runs/custom
```

不录制时可将第 2 条换成 `python3 -B scripts/run.py --out runs/compact --challenge`。只需正常建板时去掉 `--challenge`。三次写板预期分别对应上表，比较命令应输出 `saved_mm=7.57514`、`saved_percent=10.67`。变参数组用于检查参数生效，不参与这次对照。

### 3. 查看结果和异常处理

每次实跑读 `summary.json`，检查 `verified_gerber`、`unchanged_on_reopen` 与 `fault_test`。完整工程保留 TwinQuartz 子目录，打开其中的 `TwinQuartz.eprj3`。录制文件位于 `runs/compact_record/live.mp4`。失败先看对应运行的 `events.jsonl`，未完成验证的目录不可当成成品。

![仅在独立测试副本中加入错线，再撤销复验](docs/recovery.png)

故障测试会临时把 IN_A 接到 J5.2 的 GND_A。原生 DRC 报间距为 0 mil，要求至少 6 mil。脚本只删除本轮创建的测试线，重铺并比较恢复后的对象。错误未检出或几何未恢复则中止，正常使用无需开启这个选项。

## 已完成的范围

- 10 个元件、22 个焊盘、6 网。J5 和 J6 锁位，顶层完成四个信号网。两组地在四个铜层上分别铺铜，共 8 块。飞线从 16 降至 4，再到 0，重开仍为 0。
- 10.67% 是这一个模板的四根信号走线中心线总长变化。未测起振、抗干扰或量产性能。无源板需外接驱动，器件与负载参数需另行核算。
- 真实写入限定于随附模板。其他电路可按字段说明提供候选做离线评估。没有宣称任意板型自动布线或多模型兼容认证。
- 复现不需要个人历史工程。原理图基础模板借助 [easyeda-eprj3-skill](https://github.com/easyeda/easyeda-eprj3-skill/tree/594be6ebd1febc3001fd3aa3787eba7ffbd37b47) 生成，保留[上游 MIT 声明](references/NOTICE-easyeda.txt)。可参考[公开工程格式](https://github.com/easyeda/easyeda-eprj3-format)。
