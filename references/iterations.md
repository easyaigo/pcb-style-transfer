# 画板复查与复现实例

命令从 Skill 根目录运行。演示里的错误均在测试数据中构造。退出非零时请先读原因，再决定是否继续。

## 01 写板前拦截拼错和重复的个人参数

先核对线宽、退边、分隔和接口位置。第一条通过，第二条将 trackMil 误写为 trackMli，退出 2。两条命令均不创建工程。预检不判断电气性能。

```bash
python3 -B scripts/run.py --check-profile --profile references/custom.json
python3 -B scripts/run.py --check-profile --profile examples/profile_typo.json
```
