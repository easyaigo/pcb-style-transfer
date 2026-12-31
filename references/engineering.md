# 把每次改板变成可查询的经验

随库的[小型数据集](../examples/engineering/measurements.json)为独立构造的教学示例。三个版本和数值均为虚构，只用于测试。真实测量留在本机。要加载自己的经验库，在脚本名后加私有 JSON 路径。

```bash
python3 -B scripts/engineering_cases.py --check
python3 -B scripts/engineering_cases.py --ref R91 --before demo1 --after demo2
python3 -B scripts/engineering_cases.py --topic 旁路 --trend missing
python3 -B scripts/engineering_cases.py --ref U90 --trend regressed --json
```

第一条验证 3 版、2 组、4 对引脚。第二条演示反馈电阻移近却引入换层。第三条保留缺测，不给铜面代算长度。第四条找出 U90 相关的局部回退。可用 `--trend conflict` 筛出方向相反的指标。

## 数据和用法

- 每版一个 id、label 和 source，可加本地文件摘要 evidence_id。每组记录主题、适用位号、工程取舍、可能风险和验证办法。每一对引脚按所有版本逐一填入。拒绝重复标识、缺少版本、物理上不合理的长度和没有原因的缺测。
- direct_mm 表示焊盘中心直距。path_mm 为最短显式平面路径估算，vias 为该路径所用的换层过孔数。ends_mil 或 ends_mm 是起点与终点的额外网格补偿，已包含在路径中。未找到路径时保留 null 和 reason，不计为零或断路。
- 比较时先看回退、缺项和冲突。晶体到负载和芯片到晶体可能共享线段，不要直接相加。串阻两侧则可按实际拓扑分别报告，返回路径单列。小于补偿量级的差异要复核网格。未作实物试验时，不从线长推断故障或量产结论。
- 使用其他项目经验时重新核对型号、引脚和地网。相同位号不意味着同一功能。不要上传用户的完整测量、坐标、工程或网表。
