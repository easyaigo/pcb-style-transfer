# AI 选了 B，为什么我改选 A？

#嘉立创EDA AI生态热身赛

**[播放完整参赛视频与简介](https://easypaper-top.github.io/pcb-style-transfer/film/)** · [直接播放 MP4](https://easypaper-top.github.io/pcb-style-transfer/film/demo.mp4) · [中文字幕](https://easypaper-top.github.io/pcb-style-transfer/film/demo.srt) · [旁白全文](https://easypaper-top.github.io/pcb-style-transfer/film/transcript.txt)

个人风格绘制迁移skill  ·  AI Agent 赛道  ·  07:42  ·  1080p  ·  中文合成旁白与中文字幕

我把两套布局交给自己的画板助手。B 少打两个过孔，负载电容也摆得近。按我的六条偏好打分，它拿了满分。可是把插头往外拔，走到一半就碰上了支架。

这次对照用同一个 Skill 复跑两份合成输入。保留原来的几何数据与个人偏好，再加入插拔行程、装配清单和分模式接线三项复核，推荐就从 B 变成了 A。只把 B 的支架底面从 3 mm 抬到 5 mm，程序又选回 B。

## 拔到一半，为什么会卡住？

在[选板实验](https://easypaper-top.github.io/pcb-style-transfer/film/#decision)里切到原始输入，再加入三项必查。沿 X 轴拖动插头，试试起点、中途和终点。P1 高度范围为 1 至 4 mm，沿 X 轴从 20–24 mm 平移至 32–36 mm。支架占据 28–30 mm，恰好落在中途。B 的支架下沿在 3 mm 时，两个包络在高度上重叠 1 mm。升到 5 mm 后，净距为 1 mm。

|输入条件|A 的判断|B 的判断|结果|
|---|---|---|---|
|[原始字段](../examples/01_choice.json)|可选|可选|B|
|[补齐资料并指定三项必查](../examples/05_assembly.json)|可选|插拔干涉|A|
|只把 B 的支架下沿抬到 5 mm|可选|可选|B|
|只删掉 B 的支架高度|可选|待查|A|
|只删掉 A 的支架高度，B 仍干涉|待查|回退|无推荐，退出码 2|

网页展示脚本预先计算的结果，滑动只改变观察位置。查看[五次运行命令、差异和输出](https://easypaper-top.github.io/pcb-style-transfer/film/choice.json)。前两份输入除新增的板级要求和各方案的复核记录外完全相同。五次均开启个人偏好，未比较不同模型的能力。

## 三轮案例协作

我从自己的 RevB、RevC 和样板记录中整理出 6 条经验，另收录 13 条有作者原文的公开复盘。三轮协作把这些材料分成可检索的案例、能复跑的检查和选板前必须核对的资料。案例能提醒我们问什么，是否适用要看这块板的实际条件。

- [第一轮 47dcba0](https://github.com/easypaper-top/pcb-style-transfer/commit/47dcba02ab5444403d7fa1553d263dbb3e68efe7)　[检索 19 条经验](https://easypaper-top.github.io/pcb-style-transfer/film/cases.html)，区分本人记录与外部复盘。视频中使用的公开作者记录见 [Josef Adamčík](https://josef-adamcik.cz/electronics/squid-badge-my-first-pcb-design.html) · [Stargirl (Thea) Flowers](https://blog.thea.codes/genesynth-part-4-cleaning-up-the-noise-in-synth-audio-amplifier/) · [Edward Viaene](https://hackaday.io/project/205812-benchpod/log/250643-benchpod-rev-3-and-more-boards)。完整[作者与来源](../references/casebook.md)。
- [第二轮 68e7767](https://github.com/easypaper-top/pcb-style-transfer/commit/68e77677177f1ea95ce118a1b302d35d81a16f15)　插拔行程、装配清单和分模式接线各给出通过、回退、待查三种例子。
- [第三轮 1558b0e](https://github.com/easypaper-top/pcb-style-transfer/commit/1558b0e0155fa78aafa33a1a1225e0e67de54d55)　[先核对必查项，再按偏好推荐](../references/field_review.md)。3 种检查 × 3 处资料共有 9 个可缺位置，512 种缺项组合分别开关偏好，合计 1,024 种情况，由 148 项单元测试中的一项覆盖。

## 先试一次移位

在[互动走线图](https://easypaper-top.github.io/pcb-style-transfer/film/#compare)切换 340 和 380 mil。图按 A 通道的实际坐标横向绘制，原工程的 Y 轴指向画面右侧。比较四个网的显式线段，包含 45° 折线，未计算回流或器件内部路径。

|每网的组成，单位 mm|个人布局|第六轮|变化|
|---|---:|---:|---:|
|接口至电容|4.572|5.588|+1.016|
|电容至晶体|4.99508|3.97908|−1.016|
|晶体至偏置电阻|6.28314|6.28314|0|
|每网合计|15.85022|15.85022|0|
|四网合计|63.40088|63.40088|0|

早期宽松版与个人版的四网总长相差 10.67%。本片第六轮的 20.34% 只指负载支路，两个数字的基准和范围不同。核对[原布局](../examples/captured/compact/recheck.json)、[靠近版](../examples/captured/near/recheck.json)和[实跑审板报告](https://easypaper-top.github.io/pcb-style-transfer/film/report.html)。

## 按问题回放

|起点|内容|
|---|---|
|[00:00 播放](https://easypaper-top.github.io/pcb-style-transfer/film/#t=0.0)|AI 选了 B，为什么我改选 A？|
|[00:13 播放](https://easypaper-top.github.io/pcb-style-transfer/film/#t=13.5)|插头拔到一半，支架挡住了它|
|[00:19 播放](https://easypaper-top.github.io/pcb-style-transfer/film/#t=19.333)|同一对候选，推荐从 B 变成 A|
|[00:25 播放](https://easypaper-top.github.io/pcb-style-transfer/film/#t=25.417)|只改一个尺寸，B 又能入选|
|[00:32 播放](https://easypaper-top.github.io/pcb-style-transfer/film/#t=32.0)|蜂群第一轮 · 从个人记录找相似返工|
|[00:53 播放](https://easypaper-top.github.io/pcb-style-transfer/film/#t=53.083)|从插拔行程到实际走线|
|[00:59 播放](https://easypaper-top.github.io/pcb-style-transfer/film/#t=59.667)|案例 05 · 晶体旁的那段线|
|[01:15 播放](https://easypaper-top.github.io/pcb-style-transfer/film/#t=75.167)|把返工经验写成规则|
|[01:26 播放](https://easypaper-top.github.io/pcb-style-transfer/film/#t=86.583)|第六轮 · 两版布线图对齐|
|[01:38 播放](https://easypaper-top.github.io/pcb-style-transfer/film/#t=98.333)|这 1.016 毫米去了哪里？|
|[01:56 播放](https://easypaper-top.github.io/pcb-style-transfer/film/#t=116.667)|第六轮 · 新建工程与原理图|
|[02:12 播放](https://easypaper-top.github.io/pcb-style-transfer/film/#t=132.333)|布局、布线与分区铺铜|
|[02:27 播放](https://easypaper-top.github.io/pcb-style-transfer/film/#t=147.333)|故意错接，验证能否恢复|
|[02:43 播放](https://easypaper-top.github.io/pcb-style-transfer/film/#t=163.0)|重开工程，核对制造文件|
|[03:03 播放](https://easypaper-top.github.io/pcb-style-transfer/film/#t=183.167)|第 05 轮 · 报错也要验明正身|
|[03:14 播放](https://easypaper-top.github.io/pcb-style-transfer/film/#t=194.083)|第 01–04 轮 · 让错误提前暴露|
|[03:38 播放](https://easypaper-top.github.io/pcb-style-transfer/film/#t=218.417)|RevC · 八个判断从哪里来|
|[03:45 播放](https://easypaper-top.github.io/pcb-style-transfer/film/#t=225.0)|案例 01 · 两只管子的驱动路径|
|[04:04 播放](https://easypaper-top.github.io/pcb-style-transfer/film/#t=244.25)|第 07 轮 · 过孔预算会改变结论|
|[04:15 播放](https://easypaper-top.github.io/pcb-style-transfer/film/#t=255.917)|案例 02 · 接口保护要量到哪一脚|
|[04:32 播放](https://easypaper-top.github.io/pcb-style-transfer/film/#t=272.0)|案例 03 · 输入电容与纹波|
|[04:50 播放](https://easypaper-top.github.io/pcb-style-transfer/film/#t=290.167)|案例 04 · 总长掩盖了反馈上臂|
|[05:03 播放](https://easypaper-top.github.io/pcb-style-transfer/film/#t=303.833)|案例 06 · 主控稳压脚的专用电容|
|[05:20 播放](https://easypaper-top.github.io/pcb-style-transfer/film/#t=320.333)|案例 07 · 六路浮地，网内通还不够|
|[05:37 播放](https://easypaper-top.github.io/pcb-style-transfer/film/#t=337.333)|第 08 轮 · 让混接的两边同时报警|
|[05:43 播放](https://easypaper-top.github.io/pcb-style-transfer/film/#t=343.833)|同样谈回流，为什么有的板要共地？|
|[05:51 播放](https://easypaper-top.github.io/pcb-style-transfer/film/#t=351.583)|案例 08 · 安装孔旁留了多少空间|
|[06:05 播放](https://easypaper-top.github.io/pcb-style-transfer/film/#t=365.667)|蜂群第二轮 · 从返工记录写出检查|
|[06:26 播放](https://easypaper-top.github.io/pcb-style-transfer/film/#t=386.917)|第 09 轮 · 能继续布，能不能交付？|
|[06:39 播放](https://easypaper-top.github.io/pcb-style-transfer/film/#t=399.5)|撤回以后，为什么还要核对几何？|
|[06:46 播放](https://easypaper-top.github.io/pcb-style-transfer/film/#t=406.583)|第 10 轮 · 从结论追回原始证据|
|[06:58 播放](https://easypaper-top.github.io/pcb-style-transfer/film/#t=418.25)|蜂群第三轮 · 删掉不利资料会怎样？|
|[07:11 播放](https://easypaper-top.github.io/pcb-style-transfer/film/#t=431.083)|在自己电脑上重放选板过程|
|[07:17 播放](https://easypaper-top.github.io/pcb-style-transfer/film/#t=437.667)|复算八例与第六轮，重跑新板|
|[07:30 播放](https://easypaper-top.github.io/pcb-style-transfer/film/#t=450.25)|完成范围与实测边界|
|[07:37 播放](https://easypaper-top.github.io/pcb-style-transfer/film/#t=457.333)|留给下一块板的问题|

第六轮用嘉立创 EDA 专业版 CLI 在新工程中实跑 TwinQuartz。四颗电容各挪动 40 mil，每条电容至晶体的支路缩短 1.016 mm，接口一侧正好多走了同样的长度。四网总长没有变。片中保留 66.5 秒原速操作，记录布局、布线、铺铜、故意错接、撤回和重开复查。

编码器模拟器 RevC 八例来自既有记录，历史版已有 AI 辅助，公开内容限于局部测量、示意图和命令节选。可自动写板的范围是 TwinQuartz。插拔动画与装配反例采用合成数据。实物试装、起振与波形仍需单独验证。

TwinQuartz 连续保留 798 帧原速操作，左侧为实时采集的终端输出，右侧为 EDA 返回的阶段图。RevC 保留三段终端裁切和局部复核图。选板画面按程序结果重新绘制，机械示意与实机画板分开标注。查看[十轮视频与 Git 提交](https://easypaper-top.github.io/pcb-style-transfer/rounds/)、[四项目标](../ACCEPTANCE.md)、[逐轮复现](../references/iterations.md)与[八例测量依据](../references/review_cases.md)。

## 复现

下载并解压仓库，用 Python 3.8 或更新版本在仓库根目录运行。

```bash
python3 -B scripts/trial.py examples/01_choice.json --release
python3 -B scripts/trial.py examples/05_assembly.json --release --require-review access --require-review modes --require-review population
python3 -B scripts/casebook.py 插拔
python3 -B scripts/check_field.py
python3 -B scripts/load_compare.py
python3 -B scripts/review_cases.py
python3 -B -m unittest discover -s tests -q
```

预期依次推荐 B、推荐 A、命中 3 条插拔记录、9/9 个判断符合预期、每条负载支路缩短 1.016 mm、八条审板结果和 148 项测试通过。实际写板和录屏需先按 [README](../README.md) 安装依赖，启动专业版并检查连接，再按[第六轮命令](../references/iterations.md)在全新目录运行。

中文旁白使用 [MeloTTS 中文模型](https://huggingface.co/myshell-ai/MeloTTS-Chinese) 在本机合成。
