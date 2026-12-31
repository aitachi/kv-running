# 检测与恢复分开评价

[历史总账](../../RESEARCH_LEDGER.md) · [逐提交索引](history.json) · [核验汇总](summary.json) · [输入和环境指纹](environment.json)

## 历史核查

基线 0cc970f。按 Git 对象读取 23 个提交的结果、流程脚本、测试和稿件版本，解析 JSON 的键和列表长度。220 个当前结果 JSON 对应 218 份不同内容。slots/weights.json 和 turns/weights09.json 相同，vllm_service_results.json 和 vllm_service_results_run1.json 相同。另有 probes/environment.json 的旧版本，合计 219 个历史结果对象。内容不同也可能共享样本。历史结论依照总账中的标识、协议和参考路径归并。未重新执行所有旧模型或逐项人工复核论文的全部引文。

## 第一篇

[Du 等](https://arxiv.org/abs/2609.26621) 研究精度变化与方向误差。我们固定同一精度，使用历史 diag-small、diag-wide、diag 的全词表统计，比较首次分歧和其他组同模型、同长度、同热分差的尚未分歧步骤。比较隐藏状态二范数、最大绝对误差以及 logits 最大绝对误差。分歧后数据全部截断。并列得半分，每个有对照案例等权。主分析共有 32/35 例可匹配。加入解码步后只剩 10 例。0.5B 的排序得分并不稳定。这项分析不能验证在线分流，也没有复现该论文的 FP32 头部干预。[Vosti](https://arxiv.org/abs/2609.38981) 的逐位目标强于此处的 token 相等。

## 第二篇

[CacheBlend](https://arxiv.org/abs/2405.16444) 的选择单位是跨文本块的部分词元。这里选择整行请求，目标是兼容指定批宽的冷输出。两者没有直接跑分比较。SQuAD 1.1 在相同种子打乱后取第 41 至 80 篇合格段落，题号与前 160 题不重合。两块各 80 人，每人输入 320、输出 32，四人一批，每组首批冷算再三批共享 256 词元。每块沿用 Azure 偏移前 80 项除以十。五种策略随机排列后反序回放。首轮保留。取每轮客户端耗时第 76 位，再平均四轮。固定分组、回环 HTTP、非生产连续批处理。重试和错误按唯一请求计数。峰值取每轮各次引擎调用 peak 的最大值再平均，单位 MiB。原始顶层 visit.peak 是最后一次重置后的字节计数，不能用作全轮峰值。

- [客户端和逐行分差](http.json) 对应 1600 次请求。阈值固定为 1/64。整批和缩批均读回完整分差轨迹。仅早停在引擎内首次满足条件时中止。缩批 37 行中 32 行无须修复，检测覆盖原 5 条偏离，恢复后仍有 3 条并新增 5 条。
- [答案得分](quality.json) 依次记录去除特殊符号后首个非空行、完整输出与人工答案之间的最大标准化词重叠 F1。低分受填充和解码模板限制，不能推断语义等价。
- [宽度控制](width.json) 另启进程，26 批各比较原批、缩批、循环移位和以首轮同伴替换未选行。选中行的偏离为 0、8、0、0。主张仅限测试配置。
- [拼批](packed.json) 第三个进程重放 37 行，每轮十次调用，补三行。原序、逆序和两次打乱都与原参考一致，未计等候时间。不同进程之间不报告加速比。

## 复核与复现

从仓库根目录运行。历史索引需要含基线提交的完整 Git 历史。CPU 汇总使用归档记录。GPU 复测在独立副本执行，需 [前轮输入准备](../guard/README.md)、本地 Qwen2.5-0.5B-Instruct 和相同环境，重跑会覆盖该副本中的记录。

```sh
python -m examples.guard_history
python -m examples.guard_rowaudit
python -m unittest discover -s tests

export OMP_NUM_THREADS=2
M="$ROOT/Qwen2.5-0.5B-Instruct"
python examples/guard_qa.py "$ROOT" fresh
KV_ROWS=guardrows python examples/lt_awq.py "$M" build/guard-rowqa.gz results/rowtest/http.json 0
KV_ROWS=guardwidth python examples/lt_awq.py "$M" build/guard-rowqa.gz results/rowtest/width.json 0
KV_ROWS=guardpackrows python examples/lt_awq.py "$M" build/guard-rowqa.gz results/rowtest/packed.json 0
python -m examples.guard_quality "$M/tokenizer.json"
python -m examples.guard_rowaudit
```

## 稿件判断与下一阶段

|研究|当前投稿竞争力估计|最优先的可证伪问题|
|---|---|---|
|数值机制|接近二区，一区证据不足|在未见架构和长文上，方向代理能否以低于全量重算的代价减少正分差漏检，同时不新增偏离？|
|选择性调度|当前更接近三区，可冲击二区|按 0、5、20、50 毫秒截止时间拼批，计入等待与补行，是否仍优于全冷及普通热复用？|

以上为稿件判断。实际分区由目标期刊、年份和学科决定。两篇各自的前瞻实验已写入论文，尚未完成。
