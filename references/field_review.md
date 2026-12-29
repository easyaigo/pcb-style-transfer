# 三轮迭代与候选板复核

以下命令均从仓库根目录运行，Python 3.8 以上，仅需标准库。按这三轮验证同一条经验怎样改变选板结果。

## 第一轮　找到相近的历史问题

[首次提交](https://github.com/easypaper-top/pcb-style-transfer/commit/47dcba02ab5444403d7fa1553d263dbb3e68efe7)记录 6 条本项目经验和 13 条外部作者复盘，归档版本通过 90 项测试。个人项目记录、作者观察与公开合成测试分开保存。运行以下命令并按[来源索引](casebook.md)核对适用条件。

```bash
python3 -B scripts/casebook.py 插拔
python3 -B scripts/casebook.py --stage 铺铜 回流
```

第一个问题要同时看插入后的外形和拆装行程。第二个问题要先确认参考地是共用还是独立。把别人的改动转成要问的问题，不能把按键位置、接线、容量与供电选择直接复制到另一块板。

## 第二轮　用反例检查判断

[第二次提交](https://github.com/easypaper-top/pcb-style-transfer/commit/68e77677177f1ea95ce118a1b302d35d81a16f15)归档版本通过 127 项测试。插头在起点和终点均无重叠，走到中间仍可能碰到支架。独立测试还发现，缺少行程不能掩盖起点已出现的冲突，CPL 错位也不能被另一项资料缺失掩盖。这些情形均有回归测试。

```bash
python3 -B scripts/check_field.py
```

预期 9/9。三类合成输入各展示一次通过、回退和待查。脚本不会创建工程。三份示例的字段见[插拔](access_review.md)、[实装](population.md)和[逐模式接线](mode_review.md)。

## 第三轮　先审板，再应用偏好

```bash
python3 -B scripts/trial.py examples/01_choice.json --release
python3 -B scripts/trial.py examples/05_assembly.json --release --require-review access --require-review population --require-review modes
python3 -B scripts/trial.py examples/05_assembly.json --no-style --release --json
```

1. 原始合成候选中，B 通过 6 项偏好，A 通过 3 项。仅比较原始字段时推荐 B。
2. [扩展输入](../examples/05_assembly.json)给出外壳支架、三份装配清单和两个供电模式。P1 的 +X 拔出路径覆盖 X = 20 至 36 mm。支架在 X = 28 至 30 mm，A 的支架底面位于 Z = 5，插头顶面位于 Z = 4，净距 1 mm。B 的支架底面降低到 Z = 3，包络有重叠，推荐 A。
3. 关闭偏好仍拦截 B。在副本中只将 B 的 BRACKET 下表面改为 5，重新开启偏好，预期重新推荐 B。将 A 的支架高度改为 null 且 B 仍冲突时，应待查，无推荐。

所有方案共用板级要求、每个候选出现过的检查项与命令行必查项的并集。若 A 提供插拔证据，B 和板级要求同时漏掉这一项，两版都要补资料。清单和供电模式一起审时，还会检查模式端点的器件是否在版图内，空贴器件参与功能接线时先核清用途。

第三轮的独立反例还包括两张表同时漏掉低压模式、同一物理脚跨模式从 NC 变成接网、把直接网名与最终供电轨混用。工况清单独立核对，以上三种情况均需补证。

### 换到自己的候选

将不随候选变化的要求放在板级 `review_plan`，各方案独立的证据放在 `candidates[].reviews`。使用下表中的键选用一项或多项。板级要求来源应为独立工单、结构图、器件手册或模式表。不能从候选自身生成一份相同的“要求”。

|键|板级要求|候选自身证据|
|---|---|---|
|access|unit、part、required_direction、travel、clearance、expected，确无邻件时另设 empty_confirmed|actual_direction、moving、obstacles|
|population|expected_refs 为完整位号清单，另给 dnp、cpl_scope|layout、bom、cpl、frame|
|modes|required_modes、pins、expected|observed|

- 一次比较对应一份装配版本、一个受检运动件和一份逐模式接线表。多种插头、实装版本或运动顺序分别检查。布局坐标和包络使用同一板级参照，包络尺寸无法从器件中心推断。
- 默认兼容不带这两栏的旧文件。只要任一候选附带证据，就要有相应要求。已知某项必审时，在命令上独立指定 `--require-review`，可以重复，防止整项数据一起漏掉。若不知道本项目要求哪些项，先确认范围，不能用旧样例代表已复核。
- 关注 JSON 里的 `reviews`、`blocked`、`missing` 和 `case_ids`。候选不得自行覆盖行程、空贴或电源要求。明确冲突优先于待查，无冲突但证据不全也不参与排名。
- 默认试布的退出 0 只表示计算完成。加 `--release` 后退出 0、1、2 分别表示有可推荐项、全部回退、待查或输入错误。推荐仅覆盖提供的摘要，不等于批准加工。还要核对真实 EDA 和制造文件、工厂贴装预览及样机。

### 按提交复测

使用 `git log --oneline -3` 找到这三次提交。要重跑其中一轮，在新建的空目录中解压 `git archive 提交号` 的输出，再执行该轮命令及 `python3 -B -m unittest discover -s tests -q`。独立历史版本的示例应配合当时的脚本运行。

第三轮回归另对三个检查项在板级要求、A 证据、B 证据中的全部 512 种缺项组合进行验证。每种分别开启和关闭偏好，共验证 1024 种情况。验收时在命令上独立要求三项都查。只有 A 的证据和板级要求完整时才推荐 A，B 不能靠缺资料绕过支架冲突。
