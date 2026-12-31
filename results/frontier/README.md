# 分差碰撞和重试代价

14B 首套 84 个复用批次中，若只看全批 32 步最小分差，任何确定性规则要覆盖 7 个偏离批次，就至少误报 55 个正常批次。加入长度后下界为 22。次套 42 批中，全局阈值与分长度阈值均检出 3 批，分别误报 24、20 批。按长度精确匹配历史正例分差只误报 11 批，却漏掉 1 批。下界仅针对已记录样本与指定特征，无法认证未来输出。

在相同 160 道 SQuAD 题上新增 1,280 次本机 HTTP 请求。普通复用、仅监测、完整草稿门控、历史标签过滤的客户端 P95 均值分别为 1.143、1.202、3.971、1.850 秒，偏离题数分别为 7、7、0、0。过滤掉 20 批误报后仍需重算 6 批，P95 比普通复用高 61.87%。过滤依赖事先知道冷路径结果，仅用于诊断。

## 复现

在仓库根目录运行 `python -m examples.guard_frontier` 重建 [汇总](summary.json)，再运行 `python -m unittest discover -s tests`。输入见 [历史校准和测试集](../guard/)、[原始回放](oracle.json)、[运行环境与 SHA256](environment.json)。曲线每行为阈值、误报批数、漏检批数，−1 表示永不触发。small、wide、new 分别为 SmolLM2、Qwen 0.5B 和 14B 的 A 组。拟合使用全 A 组，B 组只作回顾性迁移，不能视作预注册检验。一个批次含多行，特征可能包含首次分歧后的信息。

在独立副本中用归档里的 build/guard-qa.gz 重跑 GPU 对照，以下命令会覆盖原始回放，路径指向同名模型目录。

```sh
OMP_NUM_THREADS=2 KV_ROWS=guardoracle python examples/lt_awq.py /models/Qwen2.5-0.5B-Instruct build/guard-qa.gz results/frontier/oracle.json 0
python -m examples.guard_frontier
```

每块 80 人，四人一批，320 输入、256 共享、32 输出。每四批首批冷启动。到达时间采用 [到达轨迹](../kernel/arrivals.json) 前 80 项除以 10。两块各随机排序后反序，按轮取第 76 个有序客户端延迟再平均。逐轮毫秒见 http.arms.*.runs。重试使用独立缓存命名空间，阈值 1/64。误报以历史默认冷输出为参照，核验草稿和重试的全部 token。过滤组比完整门控降低 53.42%，四轮均慢于全部普通复用轮次。未测生产连续批处理、长期稳定性和独立内存效应。

后续与 [vLLM 批次不变性](https://docs.vllm.ai/en/stable/features/batch_invariance/) 比较时应同时记录该模式自己的冷输出和默认冷输出，避免混合参考路径。本轮没有重跑该模式。
