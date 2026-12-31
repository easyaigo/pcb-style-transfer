# 把工程师的判断留给下一块板

先说一个具体取舍。比如一段路短了，另一段反而变长。让设计者说明第一步看什么，哪种情况会换做法。记录本人确认的原话。没说原因就留空，不替作者编故事。先试一个能复算的例子。

## 1　从变化提出问题

```bash
mkdir -p ../pcb-notes/drafts ../pcb-notes/active
python3 -B scripts/decision_notes.py draft --scope feedback \
  --history examples/engineering/measurements.json --before demo1 --after demo2 \
  --pin U90.4 --context "分压两臂一长一短" --out ../pcb-notes/drafts/fb.json
```

公开版使用合成数据，预期一段从 4 到 3 mm、另一段从 6 到 8 mm。生成的草稿不会触发任何审板建议。真实数据可直接传入 [collect_experience.py](engineering.md) 的输出和对应版本编号。若有同组另两端的读数，也会打印。小于端点补偿量的差异先复测，缺测不当作零。

没有历史文件也可用 `draft --scope crystal --context "对照晶体负载支路" --out ../pcb-notes/drafts/clock.json`。当事人只需口述。由助手取已有证据，提出一个会改变下次检查顺序的问题。

## 2　确认适用条件与例外

以下为教学示例，等本人明确表态后才使用 confirm。没有回复就留在草稿。条件、本人判断、理由、适用边界分别保存。若理由没说，省略 --why。工具的测量限制由助手注明，不归为本人观点。

```bash
python3 -B scripts/decision_notes.py confirm ../pcb-notes/drafts/clock.json \
  --when "已确认同网的晶体负载三端" --decision "先复核参考面与过孔，再看长度" \
  --exception "串联器件需要分网重查" --return-first --out ../pcb-notes/active/clock.json
python3 -B scripts/decision_notes.py show --folder ../pcb-notes/active
```

只有明确认可这种检查顺序才传 --return-first。晶体以外的 feedback（反馈）、vcap（内核稳压电容）、switch（开关节点）、esd（接口保护）、floating（浮地）支持在已有对应卡片上附加提醒，不会自动改变布局或增加硬性约束。未知器件和没有对应卡片的主题不自动应用。若要修改，在新草稿记录新选择，选用独立的生效目录，保留原记录备查。同一目录同主题有两份确认记录会拒绝猜测。

## 3　换一张板，看检查是否真的改变

```bash
python3 -B scripts/oscillator_review.py ../pcb-study/hackro.kicad_pcb --decisions ../pcb-notes/active
PCB_DECISIONS=../pcb-notes/active python3 -B scripts/inspect_board.py --source 我的板.eprj2 --out ../新的检查目录
```

第一条使用[公开板缓存](public_boards.md)。启用示例后应在换层支路增加“先查邻近回流通道”，在缺测时标出缺口，输出侧串阻阻止跨网套用。对照 fc-b.kicad_pcb，同样的三端在显式路径上没有使用过孔，不应提示出现换层。两者均要另查参考铜。

第二条要求嘉立创 CLI。只在副本上提取。检查结果保留原有 DRC、ERC 和机械复核，个人记录不能消除它们。环境变量指定的本机目录优先，其次为本机安装版独有的 local/decisions。文件是纯文本数据，不能作为命令执行。不要把个人记录、板文件和带个人判断的报告放进公开仓库。
