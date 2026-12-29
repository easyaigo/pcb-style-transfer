# AI 画完板之后，工程师还要看什么？

#嘉立创EDA AI生态热身赛

[观看完整参赛视频与简介](https://easypaper-top.github.io/pcb-style-transfer/) · [直接播放 MP4](https://easypaper-top.github.io/pcb-style-transfer/demo.mp4) · [中文字幕](https://easypaper-top.github.io/pcb-style-transfer/demo.srt)

个人风格绘制迁移skill  ·  嘉立创 EDA 专业版 CLI  ·  05:17  ·  1080p  ·  中文合成旁白与中文字幕

两版 DRC 都是零，为什么还要改线？我把以前返工时最容易漏看的地方写成 Skill，让嘉立创 EDA 专业版 CLI 在新副本里完成布局、局部布线、分区铺铜和重开复查。

前半段保留 TwinQuartz 的连续原速操作。固定接口，只改变电容布局，四条信号线总长从 70.98 mm 降到 63.40 mm。临时把输入接到地脚，观察 DRC 报错，再撤回测试线、重铺和复验。

后半段是编码器模拟器 RevC 的命令行录像节选与八个案例。如果 AI 只按全网总长打分，可能淘汰多走了 0.10 mm 的分叉版。把两只管子的栅极路径分别算完，长度差却从 2.62 降到 0.17 mm。还有一个故障测试，两路浮地各自连通，却被一条铜桥接在了一起。程序能拦住它吗？

## 章节与证据

|起点|演示内容|
|---|---|
|00:00|两版都过了 DRC|
|00:09|把返工经验写成规则|
|00:20|TwinQuartz 全程原速实录|
|00:56|主动错接与恢复|
|01:05|保存后重新打开|
|01:23|布局改变了多少线长|
|01:31|定位间距错误|
|01:38|从样板转到编码器模拟器|
|01:51|RevC 命令行实录节选|
|02:07|01  双栅极的两条路径|
|02:28|02  调试接口的保护脚|
|02:45|03  输入电容的有效容量|
|03:04|04  降压电源的反馈分支|
|03:21|05  晶体与负载电容|
|03:40|06  主控稳压器的专用电容|
|03:59|07  六路浮地的混网拦截|
|04:18|08  安装孔与工具空间|
|04:37|离线复算八例|
|04:44|已完成与待验证|
|04:57|安装与复现|
|05:10|作品与源码|

TwinQuartz 段保留全部 758 帧。左侧是运行期间采集的终端输出，右侧是 EDA 返回的阶段图。RevC 段选用原速终端片段，右侧配局部走线或连通性示意图。浮地故障只加在制造文件的测试副本。历史交付版已有 AI 辅助，这些例子用于说明工程取舍，未进行人与模型的盲测。

- [两版布线截图](comparison.png) · [错误与恢复](recovery.png) · [三次实跑结果](run-results.json)
- [四项验收与异常处理](../ACCEPTANCE.md) · [八例测量方法和器件资料](../references/review_cases.md)
- [中文安装步骤与运行命令](../README.md) · [Skill 使用说明](../SKILL.md)

## 复现

在仓库根目录使用 Python 3.8 或更新版本运行下面的命令。

```bash
python3 -B scripts/check_examples.py
python3 -B scripts/replay.py
python3 -B scripts/review_cases.py
python3 -B -m unittest discover -s tests -q
```

预期得到 3/3、三组快照 PASS、八条审板结果、57 项测试通过。实际写板需启动专业版并按 README 配置本机 CLI 桥接。公开版自动写板限于 TwinQuartz，RevC 只提供局部测量摘要供离线复算。样板需要外接驱动，实物装配、起振、波形与量产性能有待验证。

中文旁白使用 [MeloTTS 中文模型](https://huggingface.co/myshell-ai/MeloTTS-Chinese) 在本机生成，未使用背景音乐。
