# 个人风格绘制迁移skill

把过去在接口锁位、晶振走线、独立地铜和试布返工中积累的经验，放到同一块新板上做对照。两个版本由嘉立创 EDA 专业版 CLI 实际生成。自带原理图与独立的四层板框，无需打开历史工程。

## 快速开始

按照[运行说明](references/operation.md)准备本机嘉立创 CLI、Python 和录制依赖。以下目录名均须未被使用。选用普通运行或录制入口即可。

```bash
python3 -B scripts/run.py --out runs/wide --profile references/baseline.json
python3 -B scripts/record_live.py --out runs/compact --challenge
python3 -B scripts/compare.py runs/wide runs/compact
```

若不录像，将第二条的 record_live.py 改为 run.py。常规建板可去掉 --challenge。实测两版各 10 个元件、22 个直插焊盘、6 个网络、8 块铜区，重开 ERC、DRC 和飞线均为零。仅修改电容布局及对应位号后，4 条信号线总长从 70.98 mm 变成 63.40 mm，下降 10.67%。这是本样板的一组结果。

- [Skill 入口](SKILL.md)与[偏好来源](references/preferences.md)
- [板型、配置、录制与边界](references/operation.md)
- [其他工程的离线候选评估](references/trial.md)

本板为无源晶体负载样板，须配外部驱动，器件值和孔距需按实物核定。未验证实物功能。原理图基础模板借助 [easyeda-eprj3-skill](https://github.com/easyeda/easyeda-eprj3-skill/tree/594be6ebd1febc3001fd3aa3787eba7ffbd37b47) 生成，保留[上游 MIT 声明](references/NOTICE-easyeda.txt)。可参考[公开工程格式](https://github.com/easyeda/easyeda-eprj3-format)。

#嘉立创EDA AI生态热身赛
