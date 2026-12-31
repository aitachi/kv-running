# 逐批早停、误差界和分量恢复的复核方法

## 数据划分

从仓库根目录执行。沿用 [前轮语料构建](../../01_evidence/kernel/README.md) 的模型目录、GSM8K 的 build/train.jsonl、build/stability/squad.json 和已封存的前轮输入。执行以下命令生成新输入。脚本使用本地 tokenizer，不执行语料代码。

```bash
python examples/guard_inputs.py "$ROOT"
python examples/guard_inputs.py "$ROOT" blind
python examples/guard_qa.py "$ROOT"
```

wide 与 small 共享同一套 368 个目标题号，fresh-wide 与 fresh-small 共享另一套 368 题。两套目标不重叠。仅保证所核对的目标题号互斥，不能排除背景文本、语义或预训练重叠。上下文由同语料的其他题串接，不代表自然长文。28 组各四批，同一行首批建缓存，接三次不同后缀。每套 92 条首请求、276 条复用。长度 512 / 2048 / 4096 / 8192，批量 4 / 4 / 2 / 1，后缀 256 / 320 / 256 / 256。SmolLM2 最长改为 8128，避免超出其 8192 窗口。old 仅为历史复测。问答用 40 篇独立编号的 SQuAD 文段，每段 4 问，分别左填充至 256 和 64，固定批宽 4。题号排除先前候选验证与状态实验。评估贪心词元 ID 序列，不给答案质量打分。

## 执行

每次使用新进程。默认单 GPU、无其他推理流、禁用多进程引擎与异步调度。只在隔离测试环境使用这些临时挂钩。为避免覆盖已封存数据，请在副本里运行。MODEL 是本地权重目录，输入在 build 下。示例函数的参数是任务、输入文件名、结果名、引擎模式。BI 用 bi，其余默认 0，32B 使用 2 GiB CPU 卸载。每个命令重新启动引擎，模式切换可能改变冷参考。

```bash
export OMP_NUM_THREADS=2
r=results/guard
run() {
  KV_ROWS="guard$1" python examples/lt_awq.py "$MODEL" "build/$2.gz" "$r/$3.json" "${4:-0}"
}

# SmolLM2-135M-Instruct 使用 x=small，Qwen2.5-0.5B-Instruct 使用 x=wide
run "" guard-$x engine-$x
run "" guard-$x bi-$x bi
run diag guard-$x diag-$x
export GUARD_CAL="$r/diag-$x.json"
run bound guard-$x bound-$x
run fresh guard-fresh-$x test-$x
# 仅 0.5B 运行以下问答
run qa guard-qa qa05
run fit guard-qa fit
run full guard-qa full

# Qwen2.5-14B-Instruct-AWQ
run "" probe-input old
run "" guard-wide new
run diag guard-wide diag
export GUARD_CAL="$r/diag.json"
run bound guard-wide bound14
run fresh guard-fresh-wide hold14
run http probe-input http
run qa guard-qa qa14
run fit guard-qa fit14
run full guard-qa full14
export GUARD_BASE="$r/old.json"
run layer probe-input layer
export GUARD_BASE="$r/new.json"
run layer guard-wide layer2
run miss guard-wide miss
run bi guard-wide bi14 bi

# Qwen2.5-32B-Instruct-AWQ
run big guard-wide big 2
python -m examples.guard_audit
python -m unittest discover -s tests -p test_guard.py
```

## 判读约束

- 每次生成记录逐行真实命中、峰值分配和 ID。停止哨兵为模型词表末 ID，原型中必须检查碰撞，检测后丢弃，不返回客户端。运行仅针对已核验的输入，生产引擎应使用独立的终止通道。早停会丢弃当前批全部草稿。只要保留的词元序列与普通草稿不一致，审计会失败。
- 每组随机策略顺序，同步调用毫秒数包含首请求、门控及重试。排除候选搜索、初始化和调用之间的 Python 时间。重试的缓存命中上限限制在原前缀边界。按组配对有放回重抽样 4000 次给出描述性区间，不能表示多日重复运行的方差。不同设备、版本、模型的绝对耗时不直接排名。
- 诊断先收集整组冷参考，再建前缀，避免冷调用逐出热前缀。初次 SmolLM2 诊断交错插入冷对照，命中断言在批 5 失败，未计入结果。校准数据不计时。联合界和决策阈值只读取前 14 组校准，后 14 组重新在线执行。位置规则由核心组观察后提出，在 fresh 目标验证，14B 只使用 fresh 的前 14 组。位置掩码要求完全相同的形状序列、模型、后端和缓存约定。
- 层干预只在后缀预填充使用额外的压缩 QKV 投影。按每个位置、每层的最大绝对差选择 K 或 V，其他投影沿普通路径传播。layer 和 layer2 按并列报警选择。miss 用冷参考事后挑选漏检，仅作机制对照。它们不提供实时可用的冷标签。
- HTTP 使用本机线程和固定批次，按公开 Azure 轨迹首 80 个到达间隔缩短十倍，非线上生产请求。两块各 80 人，四策略随机后逆序重复。轮内 P95 为第 76 个排序延迟，跨四轮取均值。fit 同时缩小缓存页数和最大上下文，不能将所有变化仅归于页数。全系统峰值、动态扩容、多租户连续批处理均未测。
- environment.json 保存原始文件哈希，重新测量的时间戳、分配与耗时会不同。哈希校验只用于封存件，重跑后请单独比对 ID 与汇总结果。
