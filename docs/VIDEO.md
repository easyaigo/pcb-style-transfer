# 总线长没变，为什么还要改板？

#嘉立创EDA AI生态热身赛

**[打开参赛视频与简介](https://easypaper-top.github.io/pcb-style-transfer/film/)** · [直接播放 MP4](https://easypaper-top.github.io/pcb-style-transfer/film/demo.mp4) · [中文字幕](https://easypaper-top.github.io/pcb-style-transfer/film/demo.srt) · [旁白全文](https://easypaper-top.github.io/pcb-style-transfer/film/transcript.txt)

个人风格绘制迁移skill  ·  AI Agent 赛道  ·  05:57  ·  1080p  ·  中文合成旁白与中文字幕

画编码器模拟器 RevC 时，我发现晶体网少了两个过孔，晶体到负载电容的线却从 2.44 mm 增到 4.01 mm。下一次让 AI 画板，我希望它记得先量这段线。

我把布局、布线、铺铜和复查习惯写成了“个人风格绘制迁移skill”。第六轮用嘉立创 EDA 专业版 CLI 重画 TwinQuartz，保持接口和晶体原位，只把四颗电容移近 40 mil。每条负载支路短了 1.016 mm，接口一侧恰好长了 1.016 mm。只看总长，两次都是 63.40088 mm。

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
|[00:00 播放](https://easypaper-top.github.io/pcb-style-transfer/film/#t=0.0)|总线长没变，为什么还要改板？|
|[00:09 播放](https://easypaper-top.github.io/pcb-style-transfer/film/#t=9.167)|案例 05 · 晶体旁的那段线|
|[00:25 播放](https://easypaper-top.github.io/pcb-style-transfer/film/#t=25.583)|把返工经验写成规则|
|[00:37 播放](https://easypaper-top.github.io/pcb-style-transfer/film/#t=37.0)|第六轮 · 两版布线图对齐|
|[00:48 播放](https://easypaper-top.github.io/pcb-style-transfer/film/#t=48.75)|这 1.016 毫米去了哪里？|
|[01:07 播放](https://easypaper-top.github.io/pcb-style-transfer/film/#t=67.083)|第六轮 · 新建工程与原理图|
|[01:22 播放](https://easypaper-top.github.io/pcb-style-transfer/film/#t=82.75)|布局、布线与分区铺铜|
|[01:37 播放](https://easypaper-top.github.io/pcb-style-transfer/film/#t=97.75)|故意错接，验证能否恢复|
|[01:53 播放](https://easypaper-top.github.io/pcb-style-transfer/film/#t=113.417)|重开工程，核对制造文件|
|[02:13 播放](https://easypaper-top.github.io/pcb-style-transfer/film/#t=133.583)|第 05 轮 · 报错也要验明正身|
|[02:24 播放](https://easypaper-top.github.io/pcb-style-transfer/film/#t=144.5)|第 01–04 轮 · 让错误提前暴露|
|[02:49 播放](https://easypaper-top.github.io/pcb-style-transfer/film/#t=169.167)|RevC · 八个判断从哪里来|
|[02:55 播放](https://easypaper-top.github.io/pcb-style-transfer/film/#t=175.75)|案例 01 · 两只管子的驱动路径|
|[03:15 播放](https://easypaper-top.github.io/pcb-style-transfer/film/#t=195.0)|第 07 轮 · 过孔预算会改变结论|
|[03:26 播放](https://easypaper-top.github.io/pcb-style-transfer/film/#t=206.667)|案例 02 · 接口保护要量到哪一脚|
|[03:42 播放](https://easypaper-top.github.io/pcb-style-transfer/film/#t=222.75)|案例 03 · 输入电容与纹波|
|[04:00 播放](https://easypaper-top.github.io/pcb-style-transfer/film/#t=240.917)|案例 04 · 总长掩盖了反馈上臂|
|[04:14 播放](https://easypaper-top.github.io/pcb-style-transfer/film/#t=254.583)|案例 06 · 主控稳压脚的专用电容|
|[04:31 播放](https://easypaper-top.github.io/pcb-style-transfer/film/#t=271.083)|案例 07 · 六路浮地，网内通还不够|
|[04:48 播放](https://easypaper-top.github.io/pcb-style-transfer/film/#t=288.083)|第 08 轮 · 让混接的两边同时报警|
|[04:54 播放](https://easypaper-top.github.io/pcb-style-transfer/film/#t=294.583)|案例 08 · 安装孔旁留了多少空间|
|[05:08 播放](https://easypaper-top.github.io/pcb-style-transfer/film/#t=308.667)|第 09 轮 · 能继续布，能不能交付？|
|[05:21 播放](https://easypaper-top.github.io/pcb-style-transfer/film/#t=321.25)|第 10 轮 · 从结论追回原始证据|
|[05:32 播放](https://easypaper-top.github.io/pcb-style-transfer/film/#t=332.417)|复算八例与第六轮，重跑新板|
|[05:45 播放](https://easypaper-top.github.io/pcb-style-transfer/film/#t=345.0)|完成范围与实测边界|
|[05:52 播放](https://easypaper-top.github.io/pcb-style-transfer/film/#t=352.083)|把这一次的教训留给下一块板|

片中保留 66.5 秒原速操作，包含错接、撤回、重开及制造文件复核。八个 RevC 案例讲解双栅极、调试接口、输入滤波、降压反馈、晶体、主控稳压、六路浮地和安装孔。十轮提交把这些经验中能计算的部分变成参数检查、异常拦截和审板报告。

TwinQuartz 连续保留 798 帧原速记录。左侧是实时采集的终端输出，右侧是 EDA 返回的阶段图。RevC 使用三段原速终端裁切，配局部复核图。其余命令按讲解节奏节选。查看[十轮视频与 Git 提交](https://easypaper-top.github.io/pcb-style-transfer/rounds/)、[四项目标](../ACCEPTANCE.md)、[逐轮复现](../references/iterations.md)与[八例测量依据](../references/review_cases.md)。

能从头自动写板的是 TwinQuartz。其余九轮主要是工具改进和离线验证。RevC 的历史版已有 AI 辅助，公开内容限于局部测量、图示和操作节选。铜桥故障只加在测试副本，六路十二网演示另用合成数据。几何检查无法证明起振、波形或装配性能。

## 复现

下载并解压仓库，用 Python 3.8 或更新版本在仓库根目录运行。

```bash
python3 -B scripts/check_examples.py
python3 -B scripts/replay.py
python3 -B scripts/load_compare.py
python3 -B scripts/review_cases.py
python3 -B -m unittest discover -s tests -q
```

依次应见三例通过、三组基础快照 PASS、四条支路各缩短 1.016 mm、八条审板结果和全部测试通过（录制时为 83 项）。实际写板和录屏需先按 [README](../README.md) 安装依赖，启动专业版并检查桥接，再按[第六轮命令](../references/iterations.md)在全新目录运行。

中文旁白使用 [MeloTTS 中文模型](https://huggingface.co/myshell-ai/MeloTTS-Chinese) 在本机合成，未使用背景音乐。
