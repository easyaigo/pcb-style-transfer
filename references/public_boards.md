# 让公开改版帮助下一张板

从 10 个开源项目选出 17 份不同的 KiCad 板文件。把作者的意图、可重复的板上读数、下一步和反例分成 11 组。6 组有可对照的两版，含 4 组具体修订前后和 2 组同仓库不同设计版本。多个版本不增加独立作者数。作者主导的项目也可能包含协作与自动布线，不能一概标为纯手绘。ProbeLab 是单列的未打样对照。

## 先试三个问题

Python 3.8+ 标准库。在仓库根目录运行，默认离线。

```bash
python3 -B scripts/public_boards.py 手焊
python3 -B scripts/public_boards.py USB-C
python3 -B scripts/public_boards.py 晶体
```

- 手焊查到 [Twonkie](https://github.com/dojoe/Twonkie/commit/19779a015da6d2b8ef29c63b966230e75f4c4a6e) 加长五个焊盘并调整背面邻件。下一板先确认焊接方法和工具来向。不要把焊盘长度当成烙铁净空。
- USB-C 查到 ASAC 两版同位号换用途，再看 Perdican 如何用不同位号实现类似功能。换板复核可以直接运行下方命令。
- 晶体查到 [HackroDevX 的设计日记](https://github.com/SunritHazra/HackroDevX/blob/20a3d6c411486cc234130f97e8a82fbdfee560ac/JOURNAL.md)。先确定新晶体和拓扑，保留更换原因和不适用情形。只复制终值会丢掉最有用的信息。

## 按锁定版本复现

```bash
python3 -B scripts/public_boards.py --fetch ../pcb-study
python3 -B scripts/public_boards.py --verify ../pcb-study
python3 -B scripts/public_boards.py --cc ../pcb-study/perdican.kicad_pcb
python3 -B scripts/open_layout.py ../pcb-study/probelab.kicad_pcb --pair U1.44 C9.1
```

只有显式传入 `--fetch` 才会匿名联网，按固定提交下载 PCB 数据到仓库外目录，不运行上游代码。可加关键词只下载匹配样本。已存在的文件只读，大小、SHA-256 或冻结量测不符即退出 2。全部匹配时报告 17 份。离线可按 [index.json](../examples/public_boards/index.json) 的源地址取件，文件命名为索引键加 `.kicad_pcb`。原件与上游许可留在源项目，本库仅发布出处、独立量测及归纳。许可字段记录项目声明，复用设计、封装和媒体前须逐项核实。

`--cc` 也接受自己的板。预期识别 USB-C1 的 A5 和 B5 分别经 R2 和 R1 到该座地脚网。程序查触点和已声明的电阻支路，跳过标注 DNP 的器件。输出 two_branches、shared_net、incomplete、ambiguous 或空列表。遇到控制器、不同地网或特殊脚号先回查原理图。数值保持原文，不判定角色与合规性，不凭网名证明通电。

最后一条的直距约 2.24 mm，中心线路径约 5.25 mm。[作者的表](https://github.com/enkhbold470/probelab#rp2040-decoupling-measured)采用接触位置量法，C9 记作 5.23 mm。C3 差异更大。缺少明确路径时保留 null。测量不包括铜面、弧线、孔深和整块焊盘的电气接触。

## 怎样继续收案例

优先有改版动机和父提交的工程，保留失败版。用 `--json` 看每一项。给板记录固定 commit、路径、哈希、字节数和 inspect/pairs 量测目标，用 public_boards.extract 生成 observed。核对作者说明和许可后再写入 cases，注明替代选择、何时不能用、换一块板如何验证。至少保留一个不适用的反例。在另一作者或另一拓扑复核后，才把能自动识别的条件接到检查器。不得由公开样本频次推断用户习惯。
