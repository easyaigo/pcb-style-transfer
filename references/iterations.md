# 画板复查与复现实例

命令从 Skill 根目录运行。演示里的错误均在测试数据中构造。退出非零时请先读原因，再决定是否继续。

## 01 写板前拦截拼错和重复的个人参数

先核对线宽、退边、分隔和接口位置。第一条通过，第二条将 trackMil 误写为 trackMli，退出 2。两条命令均不创建工程。预检不判断电气性能。

```bash
python3 -B scripts/run.py --check-profile --profile references/custom.json
python3 -B scripts/run.py --check-profile --profile examples/profile_typo.json
```

## 02 按器件角色逐脚核对布局、锁位和地网

对输入、输出和回流逐脚核对，使用导入时识别的角色，不依赖固定的电容位号。首条应通过 22 个焊盘，第二条在内存里把 C81.2 接到 GND_B，应报告目标 GND_A 并退出 1。

```bash
python3 -B scripts/pin_audit.py examples/captured/compact
python3 -B scripts/pin_audit.py examples/captured/compact --demo-swap
```

## 03 沿顶层走线核实四个焊盘是否真正连通

检查水平、垂直和 45° 线段的端点和交点，拦截漏接、悬空、重复线段、异网相交与孤段。原始快照每网 4 个焊盘，删去输入端一段后退出 1。此层仅检查中心线，不能替代原生 DRC 或制造铜图检查。

```bash
python3 -B scripts/trace_audit.py examples/captured/compact/recheck.json
python3 -B scripts/trace_audit.py examples/captured/compact/recheck.json --demo-break
```

## 04 分层测量两路地铜间隔和地脚边界余量

按四个铜层量取分隔和地脚中心到同网矩形边界的最小距离。原始快照四层都是 100 mil 分隔。第二条在内存中将 15 层间隔改成零，保持八区总数不变，应退出 1。这里的距离不含焊盘半径，未重算覆铜实际形状。

```bash
python3 -B scripts/zone_review.py examples/captured/compact
python3 -B scripts/zone_review.py examples/captured/compact --demo-touch
```

## 05 只接受指定错接的零间距报错并核对恢复状态

测试模式下，保存前确认顶层输入线与首个接口地脚发生零间距报错。只接受对应焊盘和孔，另一个错误不能冒充成功。先复核真实撤回证据，再在内存把目标改为另一路，第二条应退出 1。

```bash
python3 -B scripts/fault_review.py examples/captured/compact
python3 -B scripts/fault_review.py examples/captured/compact --demo-wrong-net
```

## 06 让负载电容向晶体靠近 40 mil 并实测复查

仅在个人布局用 loadYMil 设置负载电容的 Y 坐标，模板试验范围 320 至 380 mil，默认 340。本次用 380 mil。在嘉立创专业版上打开新的测试工程并录制，错接撤回后重开，ERC、DRC、飞线均为零。两次快照的信号线均为 63.40088 mm，四个电容到晶体的实际走线各由 4.99508 缩至 3.97908 mm，直线距离另列。第一条离线复算，后两条基于已启动的 CLI 和新目录复跑。

```bash
python3 -B scripts/load_compare.py
python3 -B scripts/record_live.py --out runs/near --profile references/near.json --challenge
python3 -B scripts/load_compare.py examples/captured/compact runs/near/data
```

## 07 按新增过孔、绕行和最差支路差选择栅极方案

依次指定允许新增的全板过孔数量、NTDC 绕行上限和最坏支路长度差，后两者单位为 mm。下面只是示例预算，第一组得到分叉候选，第二组因预算降到一个过孔且首绘差值也超限而待查。省略任一上限也会待查。候选判断写在输出里，命令成功只表示计算完成。

```bash
python3 -B scripts/gate_review.py --vias 2 --detour 1.2 --spread 0.2
python3 -B scripts/gate_review.py --vias 1 --detour 1.2 --spread 0.2
```

## 08 逐路检查六组供电与浮地并拦截跨网铜桥

合成样例每个 B12 有 5 脚、每个 BGND 有 8 脚，各自只有一个连通组。首条检查 12 网，第二条在内存加入两个地网的互相接触，应退出 1。缺项退出 2。实际摘要若含 GND，再用 --common-pins 指定从独立网表查到的脚数。此命令不直接解析 Gerber。

```bash
python3 -B scripts/domain_review.py examples/domains/six.json
python3 -B scripts/domain_review.py examples/domains/six.json --demo-bridge
```

## 09 区分试布推荐与零飞线交付复核

合成的试布方案让飞线从 64 降至 56，可继续布线。换成交付复核时，保存前和重开后都要清零。第二条应回退并退出 1，缺少必要证据退出 2。关闭个人偏好也不会取消零飞线要求。

```bash
python3 -B scripts/trial.py examples/04_partial.json
python3 -B scripts/trial.py examples/04_partial.json --release
```

## 10 生成可追溯的本地审板报告并拒绝矛盾证据

第一条只读随库快照，输出含 9 份证据的报告。第二条需先完成第六轮实跑，另核对制造文件和原先的保存摘要，共 12 份输入。遇到导入失败、叠层不符、把布尔值当计数、DRC 原始数值与文字矛盾或同名报告时停止。再次运行请用新的输出名。

```bash
python3 -B scripts/board_report.py --snapshot examples/captured/near --out runs/snapshot.html
python3 -B scripts/board_report.py --run runs/near --out runs/verified.html
```
