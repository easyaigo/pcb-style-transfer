# 个人风格绘制迁移skill

#嘉立创EDA AI生态热身赛

AI Agent 赛道 · 嘉立创 EDA 专业版 CLI · TwinQuartz 四层双路无源晶体负载板

换一块板，位号变了，接口仍要固定，晶体负载电容还要看实际引脚，两个地也得分开。这个 Skill 把这些习惯写成可以检查的规则。Agent 读取角色和偏好，脚本调用嘉立创 CLI，在独立副本里布局、局部布线、铺铜、保存并重开复查。

**[目标验收表](ACCEPTANCE.md)** · [Skill 入口](SKILL.md) · [实跑与参数](references/operation.md) · [习惯的来源与例外](references/preferences.md) · [演示章节与说明](docs/VIDEO.md)

![同一原理图与板框的两次布局实测](docs/comparison.png)

## 先在本地跑一遍

下载并解压仓库源码，或克隆本仓库。在包含 `SKILL.md` 的根目录打开终端。**离线测试只需 Python 3.8 或更新版本**，无需账号、额外 Python 包、模型密钥或 EDA 客户端。以下命令用 Linux 的 `python3`，Windows 可用 `py -3`。

```bash
python3 -B scripts/check_examples.py
python3 -B scripts/replay.py
python3 -B -m unittest discover -s tests -v
```

第一条应输出 `3/3 offline examples passed`。第二条复算三组真实的嘉立创历史快照，输出三行 PASS。第三条执行 22 项测试。非零退出码表示检查未完成或结果不符。

### 三个可单独运行的决策案例

三份输入均是合成数据，便于观察助手何时推荐、何时叫停。运行命令后核对最后一行，使用 `--json` 可查看结构化依据。

|案例|命令|预期结果|
|---|---|---|
|1　同一组候选，改变偏好|`python3 -B scripts/trial.py examples/01_choice.json`|推荐 B，命中 6/6。追加 `--no-style` 推荐 A，A 总长更短|
|2　即使偏好全中也要回退|`python3 -B scripts/trial.py examples/02_reject.json`|C 回退。J5 移位、飞线增加、两地混接|
|3　不能把缺数据填成零|`python3 -B scripts/trial.py examples/03_review.json`|D 待查。缺失重开后的 DRC 记录|

这些命令不会修改 PCB。回退是评估建议。真实写板时如何撤销错误见下方故障试验。[候选数据格式与位号迁移](references/trial.md)

### 三组真实工程数据也能离线复核

[随库快照](examples/captured)取自 2026 年 12 月 27 日三次独立操作，保留坐标、线路、铺铜、原生检查结果和故障现场数据。验证器会从线段重算长度，核对层、锁位、铜区以及重开前后的一致性。此步骤不调用编辑器，不重新执行原生 ERC、DRC 或 Gerber 检查。

|样板|命令|预期结果|
|---|---|---|
|宽松布局|`python3 -B scripts/replay.py wide`|36 段，70.97602 mm，重开后 ERC、DRC、飞线为 0|
|个人偏好与故障恢复|`python3 -B scripts/replay.py compact`|28 段，63.40088 mm，`detected_and_removed`|
|调整参数|`python3 -B scripts/replay.py custom`|14 mil 线宽，110 mil 分区间隔，28 段，63.40088 mm|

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
