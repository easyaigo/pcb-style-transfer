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

## 换板复核晶体负载

在上面取回的文件上试一遍。也可直接换成本机嘉立创副本复查的 board.json，已确认布线网格时才加 `--grid-4mil`。

```bash
python3 -B scripts/oscillator_review.py ../pcb-study/hackro.kicad_pcb
python3 -B scripts/oscillator_review.py 旧版/board.json --after 新版/board.json --json
```

第一条只在输入侧找到同网三端。U1.20 → Y1.3 经两个过孔，U1.20 → C15.2 不经孔，Y1.3 → C15.2 经两个孔。几个路径可能共用一段铜或同一过孔。输出侧有串联电阻，工具会明确跳过。另一张 ProbeLab 虽能算出信号路径，地脚一侧缺少完整显式连接，仍待核对。

自动识别范围为 [RP2040](https://datasheets.raspberrypi.com/rp2040/rp2040-datasheet.pdf#page=590) 的 KiCad QFN、[STM32F407ZGT6TR](https://www.st.com/resource/en/datasheet/stm32f407zg.pdf) 的已知嘉立创料号。要求振荡脚、单个 X/Y 晶体脚和单个 C 电容脚同网，负载电容另一脚有与 MCU 一致的可识别地网。需要再核实实际装配和器件类型，型号未知、外部时钟或多负载不自动迁移。

同层接地线量到唯一最近的同网贯通孔，要求孔心落在显式线端。缺线、同距、铜面直连或没有过孔都可能无法测量。该距离不等于电流路径。查阅[原厂晶体设计说明](https://www.st.com/resource/en/application_note/an2867-oscillator-design-guide-for-stm8afals-stm32-mcus-and-mpus-stmicroelectronics.pdf)，对照实物叠层、制造输出和起振测试。比较要求同器件、同网、同层序。KiCad 仅按可见走线层构图，不能替代完整叠层复核。输出 winner 始终为空。

## 怎样继续收案例

优先有改版动机和父提交的工程，保留失败版。用 `--json` 看每一项。给板记录固定 commit、路径、哈希、字节数和 inspect/pairs 量测目标，用 public_boards.extract 生成 observed。核对作者说明和许可后再写入 cases，注明替代选择、何时不能用、换一块板如何验证。至少保留一个不适用的反例。在另一作者或另一拓扑复核后，才把能自动识别的条件接到检查器。不得由公开样本频次推断用户习惯。
