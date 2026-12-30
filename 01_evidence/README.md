# 研究一　缩小重算批次为何会改变输出

## 候选 Token 局部验证与末页复核

三域 288 条生成中，8 个首次偏离点都包含冷参考候选，但局部精确排序全部支持热路径。直接改写使偏离从 8 增到 14。末页复核避免这 6 条新增偏离，原有 8 条仍未恢复。相对普通热复用，各模型耗时增加 1.23% 至 29.31%，峰值显存持平。

同题复测 213 批，旧报警中误报占 124/144（86.11%），局部检查为 123/143（86.01%）。离线再用 1/32 半径筛选可降至 109/129（84.50%），该工作点尚无独立保证。直接改写在 7B 历史题上将偏离从 12 降到 8，在两个小模型上均恶化。当前保留为实验选项。

[英文论文](local/article.pdf) · [中文报告](local/local_zh.pdf) · [数学证明、消融与复现](local/README.md) · [计时和失败案例](local/measurements.md) · [原始记录](https://github.com/aitachi/kv-running/tree/main/results/decision)

![各策略相对默认冷参考的偏离](local/figures/overview.svg)

![门限敏感性](local/figures/radius.svg)

## 提交前门控与独立新题复测

三模型共用 274 道独立于旧测试集的新题。822 个模型与题号组合中，普通热复用、投影补行和提交前门控分别偏离 21、23、0 条。门控共重算 144/213 批，未验证三项目标同时成立。

在独立测试之后，按历史批次重新运行 7B 的两个回归案例。使用新校准阈值，变更页池和最大上下文。题号 450 的旧补行策略在第 14 步偏离。新门控触发冷重跑，最终匹配旧冷答案。题号 937 的旧补行策略在第 6 步偏离。新门控触发冷重跑，最终匹配旧冷答案。上述两题在原普通热路径上就已正确，因此不能归因于监控器独立识别了错误投影。

[论文](online/article.pdf) · [中文报告](online/online_zh.pdf) · [上界证明与复现](online/README.md) · [明细](online/measurements.md) · [原始数据](https://github.com/aitachi/kv-running/tree/main/results/online)

![独立问题对照](online/figures/online.svg)

|模型|热偏离|补行偏离|门控偏离|重算批数|耗时变化|峰值差 MiB|
|---|---|---|---|---|---|---|
|Qwen2.5 7B|12|17|0|49/71|+117.11%|+937.25|
|Qwen2.5 0.5B|8|5|0|50/71|+102.89%|+239.45|
|SmolLM2 135M|1|1|0|45/71|+73.79%|+83.29|

默认热复用与门控均为 144 页。假定下一批与校准批可交换，漏放错误批的边际概率至多 2%，不包括回退本身的偏离风险。整段先缓冲再决定。实验保留默认配置，未在生产服务启用。离线全历程报告可用 `python tools/kv_history.py build/KV_History.html` 重建。


## 研究一更新 · 从首层输出投影到生成翻转

两例 7B 历史故障最早在首层注意力输出投影出现差异。只把这一次投影补至冷计算行数，两例都恢复了 32 步生成。扩展到三模型 384 个模型与题号组合，自适应方案将偏离从 6 次降至 4 次，修复 4 次并新增 2 次。未证明同时加速、降低显存和保证一致性。

[英文论文](operator/article.pdf) · [中文报告](operator/operator_zh.pdf) · [实验设计与证明](operator/README.md) · [数据明细](operator/measurements.md) · [离线汇报生成与复现](operator/reproduce.md)

![同一冷参考上的三模型对照](operator/figures/overview_ops.svg)

|模型|普通热偏离|自适应偏离|恢复 / 新增|耗时变化对普通热|峰值差 MiB|不变模式内部 / 相对默认冷|
|---|---|---|---|---|---|---|
|q05|3|1|2 / 0|+2.57%|+15.54|0 / 5|
|smol|1|1|0 / 0|-0.01%|+0.00|0 / 9|
|7b|2|2|2 / 2|+2.58%|+69.50|0 / 2|

每模型 128 个题号，按批配对，题库与历史实验重叠。共享 GPU 上的同步请求时间不含建表及预热。7B 两个原偏离均恢复，同时新增两个偏离。保留普通热路径默认配置。


**When a Cold Retry Changes the Answer: Batch Composition and Token Divergence in KV Cache Recovery**

[实证报告 PDF](evidence_zh.pdf) · [单批对照记录](../results/shape/) · [前期 1,200 题输出](../results/engine/) · [独立方法研究](../02_selective/README.md)

> 研究定位为系统测量与失效诊断。目标是解释可复现的故障，结论不依赖新算法获得加速。

## 摘要

在开启自动前缀缓存的推理系统中，重新发送零命中请求不一定恢复原冷输出。我们重新使用两个模型各 600 个数学问题的风险触发记录。77 个被拒绝请求来自 63 个原批次。按原始八路重算，观察到 0 个偏离。只提交拒绝行，8 个请求偏离。两轮独立调用复现相同的失败位置。固定八个位置、替换未选行、恢复打包偏移余数和增加预填充工作量均未可靠消除分歧。输出 ID 与任务代理得分也可能给出不同结论。本文给出负结果、原始 ID 和可重复运行的诊断脚本。未将关联推断为特定 GPU 内核导致的因果关系。

**Abstract.** We replayed 77 risk-triggered rows from 63 eight-request batches across two small instruction models. A cold retry of only the flagged rows disagreed with the initial cold reference on eight rows. Replaying all original rows reproduced the reference on this sample. Restoring batch width with disposable inputs or matching packed offsets modulo 128 did not suffice. The result concerns selected retries, not the unconditional failure rate of prefix caching. We release paired traces and tests for cache exposure, row identity and divergence position.

## 1　研究问题与前期证据

在 [上一轮审计](../docs/engine_study.md) 中，Qwen2.5-0.5B-Instruct 与 SmolLM2-135M-Instruct 各有 108 条校准、324 条串行留出和 600 道额外 GSM8K 数学题。八路阶段每模型 75 批。前两名分差不高于冻结阈值时停止热草稿。Qwen 的阈值为 0，Smol 为 0.0234375。新实验使用冻结的触发清单，不重新筛选失败样本。

|模型|八路普通热路径分歧 / 600|重算后分歧 / 600|修复|新增|触发行|触发批次|
|---|---:|---:|---:|---:|---:|---:|
|Qwen2.5-0.5B|10|10|3|3|29|25|
|SmolLM2-135M|0|3|0|3|48|38|

前期的 2.93～4.10 倍指**完整原批相对于缩批的重算耗时比**，不包括已完成的草稿。历史 Qwen 共 14.39 对 3.51 秒，Smol 共 10.19 对 3.47 秒。本轮重新计时，分别按本轮配对基线报告。直接拿跨轮绝对时间相减会混入时段与系统负载差异。

![三种重算输入](figures/design.svg)

## 2　配对实验

固定 RTX 3070 Laptop 8 GB、vLLM 0.30.0 V1、FP16、64 token 页、256 页、最大上下文 2048、CUDA Graph 解码、贪心生成至多 8 token。每次使用独立缓存盐，逐行确认返回的缓存命中数为 0。保持目标行完整输入，计时从准备重算输入到返回目标 ID。每个模型在同一进程内进行两轮，随机打乱来源及路径，种子 8103。前期原八路冷输出是不可变参照，绝不传入在线决策。

|路径|非目标行如何处理|检验的问题|
|---|---|---|
|full|保留全部原始输入|能否在重启后恢复原参照|
|subset|删除全部非目标行|缩批是否改变输出|
|slot|每行改为 1 个 token|只恢复批宽和位置是否足够|
|aligned|替换为 1 到 128 个 token|保留原始打包起点模 128 的余数|
|bucket|在 aligned 上以 128 为单位增加长度，达到至少 4096 或原总长|增加打包长度是否消除剩余差异|

这里的 128 和 4096 是机制探针，未声称驱动按这些值选择算法。替身行由重复的 token ID 17 构成，可能改变预填充的矩阵形状、内核选择以及提前停止后的活跃行数。恢复初始宽度不等于恢复每一步执行轨迹。

对请求 i，参考序列为 C，策略输出为 Y。将长度差异视作公共前缀后第一个偏离。一次请求重复执行多轮仍只计作一个案例。

```math
D_i(a)=\mathbf 1\{Y_i^{(a)}\ne C_i\},\qquad
R_{\mathrm{retry}}(a)=\frac{\sum_{i\in F} D_i(a)}{|F|}
```

F 为已触发重算的行。8/77 不能解释成所有冷请求的失败概率。延迟变化为总耗时之比减一。先把相同来源在各轮的时间配对，再按来源批次有放回抽样 4000 次，种子 721。区间未覆盖机器间差异与筛选不确定性。

## 3　观察结果

![重复请求对照表](figures/controls.svg)

|模型|完整原批|缩批|一词替身|偏移对齐|长度分桶|
|---|---:|---:|---:|---:|---:|
|Qwen，29 条|0|5|5|6|5|
|Smol，48 条|0|3|1|1|3|

表中为各轮分别观察到的偏离行数，两轮计数相同。以 Qwen 为例，缩批和一词替身各有 5 个偏离，但仅 2 个位置重合。只比较总体比例会漏掉新引入的错误。对照表和时延区间见[自动生成的测量附表](measurements.md)。

![分歧首次出现的位置](figures/flips.svg)

|模型|原批次 / 原行，均从零开始|首次分歧，生成位置从 1 开始|
|---|---|---|
|Qwen|6/3、17/5|第 8 步|
|Qwen|22/6、40/7、50/4|第 3 步|
|Smol|35/5、59/5、70/0|第 3 步|

全部 8 个偏离均发生在生成开始之后。只检查首词会漏掉它们。上轮八路实验中，首个数字与标准答案相同的数量在所有路径上分别为 Qwen 47/600 和 Smol 18/600。不能据此推断完整数学推理能力或语义等价。分歧也不表示原冷答案正确。

## 4　从关联走向机制

本轮能反驳“只要 KV 未命中就能恢复冷输出”和“恢复初始批宽即可恢复原输出”这两个普遍命题。无法将根因唯一归到 FlashAttention、GEMM、规约顺序或某个分块边界。不同的调度、伴随行内容和打包长度共同变化。下一步应固定输入和位置，单独改变预填充或解码形状，并在首次分歧前比对逐层激活、logits 和算子选择。

[CoRun](https://arxiv.org/abs/2608.14376) 区分预填充隔离与定形解码，提示仅恢复请求数是不完整的对照。[Vosti](https://arxiv.org/abs/2609.38981) 讨论跨执行方式逐位置 logits 的规范，比本文要求的 token 相同更强。[LLM-42](https://arxiv.org/abs/2601.17768) 以受控形状验证候选，本文没有复现其验证器。[vLLM 批次不变模式](https://docs.vllm.ai/en/stable/features/batch_invariance/) 是另一条路线，早期 108 条串行模式对照不能替代八路实测。更广的研究矩阵见[相关工作](../docs/stability_literature.md)。

## 5　复现与独立贡献

在仓库根目录执行 [复现实验说明](../REPRODUCE_SHAPE.md)。本研究以 [shape_replay.py](../examples/shape_replay.py) 为主，输入规划见 [shape_plan.py](../examples/shape_plan.py)。[原批次记录](../results/engine/) 与 [本轮对照](../results/shape/) 仅发布问题索引、输出 ID、命中、计时和显存统计。数据依照原始数据集许可单独获取。

**研究边界**　本研究的贡献是失效条件、样本级复验和负对照。[研究二](../02_selective/README.md) 使用这些触发清单作为已知压力案例，另行评估重算调度和 7B 工作负载。两稿需互引并披露数据复用。不能将同一 77 个案例作为两份独立验证，也不能将实验记录直接当成已录用论文。

## 6　独立复查与两份冷参考

![120 条复查](figures/revisit.svg)

对历史 120 条记录重新生成普通热答案和带检测草稿，两者分别与归档 ID 完全相同。固定门控仍选中 30 条，其中 28 条原本就与冷参考相同。两段检测在另一批 56 条校准题上看到两个正例，都发生在生成的后半段。它将前半段设为关闭。结果只选中九条，其中八条误报。代价是漏掉一个原本可以恢复的偏离。这里的复查先固定现象，再分析修复代价，没有把历史样本作为新的独立证据。

![双参考](figures/references.svg)

同硬件对照直接运行 [vLLM Batch Invariance](https://docs.vllm.ai/en/latest/features/batch_invariance/)，在导入引擎前启用不变模式。每个模式都有自己的冷输出和热输出。对同一热结果计算

```math
D_{\mathrm{own}}=\mathbf{1}[H_m\ne C_m],\qquad D_{\mathrm{compat}}=\mathbf{1}[H_m\ne C_0].
```

|模型|默认热对默认冷|不变热对不变冷|不变热对默认冷|
|---|---:|---:|---:|
|Qwen 7B|5|0|6|
|Qwen 0.5B|1|0|6|
|Smol 135M|1|0|5|

每行 72 个请求位置。A 组复用 32 个题号的不同上下文长度，三模型可能使用相同题目。这里的 17 次差异不能解释为 17 道题的语义错误。迁移推理实现前需要明确是否必须兼容原有回归基准。上述证据只涉及贪心 ID，不具备 [Vosti](https://arxiv.org/abs/2609.38981) 所讨论的逐位 logits 语义。

## 7　如何区分检测效果和缓存变化

![相同草稿消融](figures/ablation.svg)

单次重算能改变后续请求的缓存命中。A 组 7B 固定路径中 4096 输入有 8 行零命中，两段路径中为 0 行。同一固定草稿上离线应用两段规则，得到 6 次误报和 2 次漏检。真实执行两段策略时，分别为 3 次和 2 次。不能将两条轨迹的差值直接归因于门控本身。B 组保留了同一问题在不同长度下的多次测量，C 组另换为 72 条互异问题。完整计时、离线选择、ID 和题号见[统计表](../RISK_TABLES.md)与[复现说明](../REPRODUCE_RISK.md)。
