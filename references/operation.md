# 实跑与复验

## 运行条件

实测 Ubuntu 图形登录环境与嘉立创 EDA 专业版 4.1.105.0339a6cd。使用其自带 CLI 和可用的本机桥接。脚本调用 doctor、open、session list、invoke、session close。需 Python 3.8 或更新版本及 numpy、cv2、cairo。录制还需 Linux PTY、gi、PangoCairo、中文字体和带 libx264 的 FFmpeg。以当前目录为 Skill 根目录，输出必须指向工作区内新目录，不能写入 assets。

```bash
python3 -B -c "import cairo, numpy, cv2"
python3 -B -c "import gi, cairo; gi.require_version('PangoCairo','1.0'); from gi.repository import PangoCairo"
python3 -B -m unittest discover -s tests -v
python3 -B scripts/run.py --out runs/first
```

若 lceda-pro 不在 PATH，把环境变量 LCEDA_CLI 设为已安装可执行文件的绝对路径。脚本导入自带原理图及空板框。已有工程不作为写入目标。录制入口会在输出目录旁另建同名加 `_record` 的目录。MP4 保留原速并在结束画面停 3 秒，terminal.cast 保留带时间戳的终端输出。左栏显示包装脚本打印的命令摘要，略去真实会话号与长参数。原始脚本和求解后的配置在 data 下。操作中原生图在返回后刷新，图上方是拍摄阶段，左上方是当前命令阶段。

## 适用电路和参数

TwinQuartz 是 40.64 × 25.40 mm 的四层无源测试板。J5 和 J6 从 1 到 3 分别为 IN、对应 GND、OUT。每路晶体和 1 MΩ 示例电阻跨接输入输出，两个 18 pF 示例电容各接到本路地。两路独立，不合并回流。需要外接振荡驱动。晶体频率、负载、驱动能力、电阻是否装配、寄生参数、引线与封装尺寸都需要结合真实器件和主机核算，未做打样和起振测试。

复制 references/style.json 改设置并通过 `--profile 新文件.json` 指定。以下范围约束随附模板的走线空间，不能作为通用工艺要求。

|参数|默认值|允许范围及意义|
|---|---|---|
|style|true|true 将两侧电容信号脚与接口信号脚对齐，false 使用宽松间距。对应位号随器件移动|
|trackMil|12|10–16 整数，顶层线宽|
|edgeMil|25|20–35 整数，矩形铺铜退边|
|splitGapMil|100|80–120 整数，两路地铜之间留空|
|groups[].center|400、1200|各自允许 ±20 mil，放置前确定端口中心，随后锁定|

识别依据为 J 三针 IN、地、OUT 等距 100 mil，Y、R 分别跨接 IN 与 OUT、脚距分别为 192 和 300 mil，负载电容为 100 mil 的信号与本路地组合，信号端为 1 脚。仅在该模板这些特征能唯一分配角色。默认配置不含位号。求解后的映射写入 data/profile.json。其他拓扑先使用离线候选评估。

## 证据与失败处理

- 先看 summary.json，再看 data 下同名阶段的 JSON 和 JS。原始模板清单为 input.json，输出清单为 output.json。打开工程时保留 TwinQuartz 目录和全部子目录，选其中的 TwinQuartz.eprj3 索引。
- 实测按 16 → 4 → 0 检查飞线。预期 4 个信号网仅在顶层使用直线和 45° 线段，剩余地连接由铺铜完成。保存前后比较坐标、固定标记、引脚网络、层叠、直线、铜区层和轮廓。坐标只保留到 0.00001 mil 消除浮点尾差。
- 使用 `--challenge` 时检查 data/challenge.json。图为临时错误时刻，observed 是错误，restored 是撤回后的复验。失败保留隔离目录用于诊断，禁止把它当成成品。
- 制造复核用 `python3 -B scripts/coppercheck.py runs/first/Gerber.zip --board runs/first/data/recheck.json --out check.json`。退出码 0 表示通过，1 表示连通异常，2 表示格式或证据不足。以 1000 和 2000 dpi 两次栅格化，核 22 个镀通孔与 6 网连通分组，并检查两路地在每层各自连通。只支持本例用到的四层 Gerber 子集、圆孔和飞针表。栅格化有分辨率限制，不能证明最小间距、阻抗、物理绝缘、EMC 或性能。
- `--until source|prepare|place|route|pour|verify` 只做分段诊断，提前结束可能没有持久化 PCB，不能报告整体验收。路径、会话、板型、严格 ERC、DRC 或几何有冲突时先看 events.jsonl 最后一项，保留目录，修复后换新目录运行。不要清理其他会话。
