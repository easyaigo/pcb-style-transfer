# 从自己的嘉立创工程开始

给助手本机已保存的单文件 `.eprj2` 和新的私有输出目录即可。不用整理位号、网络或坐标。在线工程、未保存的窗口、拆分式工程不在这个入口的支持范围内。

1. 安装 Python 3.8+ 和带 CLI 的嘉立创 EDA 专业版，启动客户端。实测 Linux 4.1.105。先运行 `lceda-pro doctor` 确认桥接正常。程序不在 PATH 时，下面命令加 `--cli "/实际路径/lceda-pro"`。
2. 在本仓库根目录运行。默认仅在工程有唯一 PCB 时自动选择。多板时加 `--pcb "板名或 UUID"`，原理图检查覆盖工程所有页。

```bash
python3 -B scripts/inspect_board.py --source "/项目/控制器.eprj2" --out "$HOME/pcb-private/review-01"
```

3. 仅使用新目录内的独立副本。程序核对原件 SHA-256、字节数、修改时间，拒绝覆盖、带数据库旁文件的工程和已存在的会话。关闭前再次核实会话编号、路径、无界面标志与 CLI 来源。路径无法核实时拒绝操作，可用 `lceda-pro session list` 核实。失败后另选新目录重试。
4. 先看 `integrity.json` 的 complete 和 unchanged，再看 `summary.json` 的器件、飞线、DRC 和 ERC。退出 0 表示采集完成，**不代表审板通过**。ERC 未检查为 null。同一条跨页返回的原理图提示仅在图页、图元身份齐全且内容一致时合并。保留 `board.json` 的逐页原始回执。警告与错误必须分开看。
5. `review.eprj2`、`board.json`、报告都属于私有设计数据，勿提交到代码仓库。不会自动修改、重铺铜、保存原工程或推广为量产验收。

离线自测用 `python3 -B -m unittest discover -s tests -p 'test_inspect_board.py'`，预期全部通过。用模拟会话覆盖拒绝重复 ID、拒绝原件路径、异常关闭、原件锁定、重复 ERC 等边界。
