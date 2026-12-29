# 数值稳定性感知 KV 复用 · 相关工作与可比性

检索截至 2026-12-29。按论文集条目、出版页和预印本摘要做主题筛选，覆盖跨请求复用、数值一致性、KV 压缩和服务调度。下列 23 项为代表性文献，未做穷尽性系统综述或逐篇独立复现。检索词包括 prefix caching、logit margin、batch invariance、numerical divergence、adaptive recomputation、determinism、KV eviction、serving latency，组合检索 CCF、USENIX、PMLR、NeurIPS、ACL Anthology 和 arXiv。优先纳入直接解释分歧、改变评估口径或能提供对照的方法；排除仅同名的图像生成、跨模型训练缓存等方向。

[CCF 第七版说明](https://www.ccf.org.cn/Academic_Evaluation/By_category/2026-03-31/870181.shtml) 将正式长文与 Findings、Workshop 等分开。以下按[人工智能目录](https://www.ccf.org.cn/Academic_Evaluation/AI/)与[系统方向 OSDI 条目](https://www.ccf.org.cn/c/2017-03-15/587316.shtml)标明代表性 A 类会议。预印本依所查版本列示，不推测录用。CCF A 指会议或刊物所在目录，[JCR Q1](https://supportcenter.clarivate.com/s/article/Journal-Citation-Reports-Quartile-rankings-and-other-metrics?language=en_US) 指期刊对应年份、学科的排名分区。这里按 JCR Q1 理解“一区”，没有把它等同于中科院分区或具体稿件的等级。

## 一、已发表的 CCF A 类会议工作

| 工作与正式来源 | 解决的问题 | 对本研究的具体影响与可比边界 |
|---|---|---|
| [FlashAttention · NeurIPS 2022](https://proceedings.neurips.cc/paper_files/paper/2022/hash/67d57c32e20fd0a7a302cb81d36e40d5-Abstract-Conference.html) | 分块减少高带宽内存往返 | 区分实数等价、浮点逐位等价。记录实际 attention 后端，不把换内核等同于仅改变缓存。 |
| [KIVI · ICML 2024](https://proceedings.mlr.press/v235/liu24bz.html) | K 与 V 使用不同量化轴 | 旧 INT8 实验借鉴分轴思路；本轮锁定 FP16，隔离量化扰动。 |
| [Ada-KV · NeurIPS 2025](https://papers.neurips.cc/paper_files/paper/2025/hash/a40ff56daab9f4808b1e18350c8a11ce-Abstract-Conference.html) | 头级动态分配预算 | 提示区分字节和 token。当前是单请求整前缀上限，没有执行逐头裁剪。 |
| [RetrievalAttention · NeurIPS 2025](https://papers.neurips.cc/paper_files/paper/2025/hash/4e36d4049fb0fea195a8267c8dcd0824-Abstract-Conference.html) | 长上下文向量检索 | 稀疏召回改变可见键集；本项目保留完整因果上下文。 |
| [ProphetKV · ICML 2026](https://proceedings.mlr.press/v306/wang26y.html) | 按问题相关性重算部分 RAG token | 比较重算粒度。项目目前整条请求重算，部分重算需引擎支持。 |
| [LazyAttention · ICML 2026](https://proceedings.mlr.press/v306/xia26f.html) | 推迟位置编码以复用文档 | 本实验只允许从位置零连续命中的完整页，避免混入位置迁移。 |
| [RelayCaching · ICML 2026](https://proceedings.mlr.press/v306/geng26a.html) | 多智能体间复用已解码内容 | 下一步应比较上下游任务成功率。这里仅研究单模型和独立请求。 |
| [AdapShot · ACL 2026 主会长文](https://aclanthology.org/2026.acl-long.1990/) | 适配示例数与语义缓存 | 固定演示前缀以控制输入，避免把更换示例的收益归给复用。 |
| [ECHO · OSDI 2026](https://www.usenix.org/conference/osdi26/presentation/liu-guangda) | 原生稀疏注意力的预取与卸载 | 提示单列预热和搬运；本机没有实现其无损预取。 |
| [DirectKV · OSDI 2026](https://www.usenix.org/conference/osdi26/presentation/luo) | 高带宽 CPU–GPU 互连上的零复制 | 本机为移动版 3070，不能直接迁移 GH200 平台上的性能数值。 |
| [Strata · OSDI 2026](https://www.usenix.org/conference/osdi26/presentation/xie-zhiqiang) | 分层缓存中的碎片化、加载与调度 | 区分已驻留前缀与从零构建。用预热成本计算回本次数。 |

## 二、直接竞争方法和最新研究

| 论文 | 已有贡献 | 本项目应如何区分 |
|---|---|---|
| [PagedAttention / vLLM](https://arxiv.org/abs/2309.06180) | 块级分配和共享 | 用真实 vLLM 做实验。请求层的盐值隔离不修改引擎页池。 |
| [The Illusion of Equivalence](https://arxiv.org/abs/2604.15409) | 分析 FP16 自回归计算的数值分歧 | 区分同一请求内的解码缓存与不同请求间的复用。二者的“关闭缓存”定义不同。 |
| [VeriCache](https://arxiv.org/abs/2605.17613) | 压缩 KV 起草，完整 KV 验证 | 所有路径验证能提供更强语义。本项目只在疑似不稳定时重算，不具备无损证明。 |
| [CateKV](https://arxiv.org/abs/2608.30295) | 连续解码步骤间的注意力相关性 | 序列内部的一致性与跨运行的输出一致性必须分开。 |
| [Same Request, Different Answer](https://arxiv.org/abs/2609.04748) | 实证前缀复用与量化对可复现性的影响 | 最接近的现象研究。不能主张首次发现分歧；增加零命中分段和按请求干预。 |
| [Greedy Decoding Is Not Precision-Invariant](https://arxiv.org/abs/2609.26621) | 用前两名间隔触发选择性 FP32 输出层重算 | **最直接的算法先例**。本文受保护的对象是跨请求复用路径，执行整请求无共享重算，不主张首创间隔阈值。 |
| [Vosti](https://arxiv.org/abs/2609.38981) | 从调度、页表与内核约束逐位确定性 | 以同一后端的缓存开关作为对照；离线样本一致不构成形式化证明。 |
| [WAKMan](https://arxiv.org/abs/2610.36355) | 按工作负载管理缓存 | 分开校准问答、长演示和压力模板。本项目未实现生产级替换管理。 |
| [Fairway](https://arxiv.org/abs/2611.02082) | 负载下的前缀调度与公平性 | 单请求效果不能外推到排队与多租户。后续需要分租户 p99。 |
| [How Much Determinism Can Fine-Tuning Buy?](https://arxiv.org/abs/2611.19135) | 训练时扩大间隔，降低 batch 变化导致的翻转 | 本项目冻结权重，只用推理时观测到的分数。 |
| [Coordinated KV Cache Residency](https://arxiv.org/abs/2612.16206) | 跨实例与主机层的驻留、复制和淘汰 | 未来按真实副本数计费。当前只记录单个前缀请求的逻辑载荷。 |
| [Prefix-Cache Thrashing](https://arxiv.org/abs/2612.29390) | 会话到达与缓存抖动的稳定性 | 系统队列稳定性和 logits 的数值稳定性是两个问题，不能用前者证明后者。 |

## 三、可直接比较与不可直接比较的基线

实际运行的是默认 vLLM 冷路径、普通热路径、逐步返回 top-2 的概率探针、联合门控，以及 [vLLM 批次不变模式](https://docs.vllm.ai/en/stable/features/batch_invariance/) 的匹配冷热对照。首步与逐步阈值、不同预算是记录回放。其余论文用于选择研究问题、约束或硬件边界，没有把不同模型、卡型或任务上的论文数字并排宣称领先 SOTA。

投稿时优先补齐三个最有辨别力的对照：固定引擎内的选择性 FP32 输出头、每次验证全部草稿的强基线、在引擎中实际执行等预算随机重算（本次只给出精确的随机期望）。分布外测试必须在阈值冻结之后进行，给出失败样本和也会获益的反例。
