# kv-running

## 跨模型迁移与成果总审查

[审查 PDF](RESEARCH_REVIEW.pdf) · [实验清单](EXPERIMENTS.csv) · [论文等级及证据边界](RESEARCH_REVIEW.md) · [原始结果](results/dispatch/transfer22.json)

**第一篇**　7B AWQ 上的 96 条复用请求，O+D 保留原有 2 条偏离，新增 2 条，后缀耗时增加 46.50%。只补 64 行仍偏离 3 条。全投影偏离为零，慢 138.19%。小模型结论不能直接迁移。

![7B 迁移](01_evidence/kernel/figures/od22.svg)

**第二篇**　新增 160 道问答，5120 次有效 HTTP 请求。O+D 在 Qwen 0.5B 上恢复全部 8 条，在 SmolLM2 上从 9 条增至 11 条。全投影两组均无偏离，P95 相对普通复用分别变化 +20.86% 和 −4.34%，模型内分配峰值均未下降。

![服务迁移](02_selective/figures/serve22.svg)

## 投影组合与缓存池保护

[复现与反例](results/dispatch/) · [增量汇总](results/dispatch/ablation21.json)

**研究一**　Qwen2.5-0.5B 的 C 组枚举 QKV、注意力输出 O、前馈上投影 U 和下投影 D 的全部 16 个子集。只换 K、V、KV 或按层、按位置替换，均保留 9 条偏离。只换 D 修复 8 条，却新增 math-6865。仅同时包含 O 和 D 的四个组合在 C 组全部一致。B 组只换 D 也能恢复全部，说明 C 组观察不能直接推广。

| 历史组 | 普通复用秒 | O+D 秒 | 全投影秒 | O+D 比全投影节约 | O+D 比普通复用增加 | 偏离数（普通 → O+D） |
|---|---:|---:|---:|---:|---:|---:|
| C | 9.707 | 12.149 | 16.002 | 24.08% | 25.16% | 9 → 0 |
| B | 10.227 | 12.206 | 16.705 | 26.93% | 19.35% | 4 → 0 |

各组 42 次后缀调用，不包含建缓存或排队。峰值分配分别为普通 1128.85、O+D 1219.10、全投影 1358.11 MiB。相对全投影减少 10.24%，相对普通增加 7.99%。同一题不重复计数。

![投影组合](01_evidence/kernel/figures/pairs21.svg)

[逐算子对照](01_evidence/kernel/figures/op21.svg) · [K/V 消融](01_evidence/kernel/figures/kv21.svg)

**研究二**　复用上轮 160 道问答，新增 9600 次有效回环 HTTP 调用。1/64 已检出 Qwen 0.5B 的 7 条和 SmolLM2 的 5 条偏离。提高到 1/32 只增加 15 和 22 条冗余报警。Smol 的 78 页无保护运行两次中断。限制相邻复用草稿之间最多插入一次重算后，78 页通过全部命中检查，原位重算偏离为零。相比同样保护的 134 页，峰值从 492.56 降至 413.81 MiB。78 页原位 P95 1.729 秒，高于普通复用 0.481 秒。两次失败不计入时延。

![跨模型阈值](02_selective/figures/cross21.svg)

![小池保护](02_selective/figures/protect21.svg)

## 首警停止与固定阈值迁移

[复现步骤](results/dispatch/) · [增量汇总](results/dispatch/frontier20.json)

**研究一**　复测原 7B B 组 42 个复用批次，输入 512 至 8192 词元。固定 1/64，首次报警即停止，将同步草稿步数从 1344 降至 989。完整生成再检测用时 129.535 秒，首警停止 123.215 秒，节省 4.88%（14 组配对重采样的 95% 区间为 3.08% 至 6.67%）。两者均修复两条非零间隔偏离，仍有 16/18 批重算冗余。普通复用 79.860 秒，首警停止仍慢 54.29%。三组分配峰值均为 6487.03 MiB。

采用分差、方向归一化分差与第三名间隔构造逐步单调报警区域。要求在每个首次偏离点报警时，这些点向下延伸的区域并集给出最小可行区域。使用测试标签，7B 至少触发 5 批，0.5B C 组至少 33 批。仅用校准集构建三维规则，分别报警 9 和 30 批，均漏掉 1 批。该下限仅适用于上述规则，不能当作实测加速。

![首警停止](01_evidence/kernel/figures/stop20.svg)

![单调报警](01_evidence/kernel/figures/mono20.svg)

**研究二**　冻结上轮事后调整的 1/32 阈值。再取 40 个文段、160 个不同题号，执行 800 次回环 HTTP。普通复用与全冷已经一致，原位调度选中 21/120 条可复用请求，全部冗余。全冷、普通复用、整批早停、紧凑、原位的客户端 P95 分别为 20.648、13.323、19.580、17.407、19.990 秒。原位相对普通复用慢 50.05%，各策略峰值分配均为 5936.39 MiB。两块 P95 取平均，不能推断生产尾延迟。新题没有正例，无法检验召回率。

![独立新题的误报成本](02_selective/figures/audit20.svg)

## 7B AWQ 单侧误差界与原位调度

[原始数据与复现](results/dispatch/) · [逐组汇总](results/dispatch/scale.json) · [研究一论文](01_evidence/kernel/article.pdf) · [研究二论文](02_selective/article.pdf)

### 研究一 · 真实方向信息与在线估计的差距

Qwen2.5-7B-Instruct-AWQ 在同一张 RTX 3070 Laptop 上执行。校准与测试各 128 题，含 32 条建缓存请求，均为已有数学题的子集。输入 512、2048、4096、8192 词元，批宽依次为 4、2、1、1。全宽运行因显存紧张停滞，保留不完整记录，未计入结果。

| 方法 | 重算批 / 42 | 冗余批 | 最终偏离 / 96 | 生成秒 | 对普通复用 |
|---|---:|---:|---:|---:|---:|
| 普通复用 | 0 | 0 | 2 | 79.912 | 基准 |
| 原始分差 | 18 | 16 | 0 | 129.224 | +61.71% |
| 经验方向 | 11 | 10 | 1 | 110.079 | +37.75% |
| 范数条件界 | 42 | 40 | 0 | 200.610 | +151.04% |
| 单侧投影条件界 | 39 | 37 | 0 | 189.464 | +137.09% |

两条首次分歧的分差同为 1/64。经验方向漏掉 8192 词元的 math-2155。单侧界比范数界节约 5.56%，仍慢于简单分差。五组峰值分配均为 6487.03 MiB。计时包含首次建缓存、生成、检测和重试，不含离线标签。

$$
(W_b-W_a)^\top\Delta h\le dP,\qquad g>dP+E,\qquad u>L
$$

其中 $d$ 为头部两行权重距离，$P$ 为有符号投影除以距离后的上限，$E$ 为候选对的投影残差上限，$L$ 限制其余候选相对第一名的增量。共同历史每一步都满足假设和严格间隔时才可推出贪心序列一致。校准上限有 8/96 条越界，不是部署保证。

**关键消融**　94 条原本一致的请求中，逐步使用真实范数误报 67 条，仅替换为真实有符号投影降至 9 条，只替换其余候选的上限仍为 67 条。使用在线校准值又升至 72 条。真实投影需要冷路径，不能用于声称线上加速。

![7B 在线投影](01_evidence/kernel/figures/projection19.svg)

![7B 误差消融](01_evidence/kernel/figures/oracle19.svg)

### 研究二 · 同样是四行，返回哪个槽位会影响结果

在 7B AWQ 上，按原槽位分别排队，同一槽位每次最多服务一个请求。空位用独立缓存命名空间填充。若各槽位有 $m_j$ 条请求，离线至少调用 $\max_j m_j$ 次，在线还受抵达时序和等待目标约束。对 7 条报警做 35 次干预，11 号和 39 号对槽位敏感。紧凑拼批等 2500 毫秒时恰好将 39 号放到会偏离的位置。

| 策略 | 开发组 P95 秒 | 偏离 / 160 | 新题 P95 秒 | 偏离 / 160 |
|---|---:|---:|---:|---:|
| 全冷 | 20.827 | 0 | 20.751 | 0 |
| 普通复用 | 13.320 | 2 | 13.319 | 1 |
| 整批早停 | 16.730 | 0 | 未测 | — |
| 紧凑 700 ms | 17.200 | 1 | 18.392 | 2 |
| 原位 700 ms | 17.799 | 0 | 18.395 | 1 |
| 紧凑 2500 ms | 15.409 | 2 | 未测 | — |
| 原位 2500 ms | 16.876 | 0 | 16.700 | 1 |

固定阈值 1/64。开发组原位 2500 ms 比全冷快 18.97%，比普通复用慢 26.70%。在未参与设计的新题中，原位调度避免了紧凑重算新增的 74 号偏离，却漏掉分差 1/32 的 87 号。相对普通复用慢 25.39%。每组两个 80 客户端回环 HTTP 块，报告块内 P95 的均值。并发真实发生，服务端固定四行，流量来自压缩时间轨迹，不能代表生产连续批处理。

短池峰值 5936.39 MiB，较 134 页节省 196 MiB。普通复用同样受益。vLLM 批次不变模式在首块 80 题内热冷一致，两者与默认冷结果均有 5 条不同。

![原位调度](02_selective/figures/lane19.svg)

![独立新题](02_selective/figures/hold19.svg)

**事后探索**　看到第 87 号漏检后，将阈值提高到 1/32，再跑同一批新题。普通复用 P95 13.232 秒、偏离 1 条；整批早停 P95 18.814 秒、偏离 0 条；紧凑 2500 ms P95 17.398 秒、偏离 2 条；原位 2500 ms P95 18.696 秒、偏离 0 条。这组结果不能代替独立盲测。

![事后阈值](02_selective/figures/post19.svg)

## 小模型方向性误差界与在线满宽拼批

**研究一**　在同一张 RTX 3070 Laptop 上复核 Qwen2.5-0.5B 和 SmolLM2-135M，最长输入分别为 8192、8128 词元。Qwen 主测试中，方向规则修复全部 4 条偏离，42 个复用批次中重试 31 批，27 批冗余。含首次建缓存的总生成时间增加 62.45%。依赖校准上限的条件界在两个模型上均重试全部 42 批。14B 另做了输出权重行的 CPU 诊断。

新增 C 组 184 道数学题。普通复用偏离 9 条，原始分差和全局方向规则均重算 33/42 批并全部恢复。按位置设阈值仍偏离 2 条，混合阈值仍偏离 1 条，发生在 8192 词元的 math-376。

[研究一英文稿](01_evidence/kernel/article.pdf) · [中文报告](01_evidence/kernel/kernel_zh.pdf)

![研究一对照](01_evidence/kernel/figures/direction.svg)

**研究二**　新增 160 道 SQuAD 问题。将不同客户端排队中的重试拼到四行，700 毫秒目标将每轮平均重试调用从 11.5 降至 5，P95 从 3.936 降至 2.831 秒。相对同轮普通复用 1.253 秒仍慢 126.01%。默认热路径偏离 7 条，所有主拼批组偏离为零。缩池节省 42 MiB 峰值分配，未实现三项目标同时改善。

[研究二英文稿](02_selective/article.pdf) · [中文报告](02_selective/selective_zh.pdf)

![研究二对照](02_selective/figures/queue18.svg)

[运行方法与原始记录](results/dispatch/) · [完整历史总账](RESEARCH_LEDGER.md)

## 同分差对照与重算批宽干预

**研究一**　在 3 个模型的 25,821 个共同历史决策点中找到 35 次首次偏离，其中 22 次为正分差。按模型、输入长度和精确分差匹配其他前缀组后，0.5B 隐藏误差二范数的排序得分为 0.556。再匹配解码步只剩 9 例，得分 0.472。没有证据把误差幅值直接用作可靠的在线认证。

[研究一英文稿](01_evidence/kernel/article.pdf)

![研究一对照](01_evidence/kernel/figures/matched.svg)

**研究二**　新增 160 道问答、1,600 次回环 HTTP 请求。缩批选中了全部 5 个偏离，但只修复 2 个并新增 5 个。单独进程复现 8 个偏离。将选中的 37 行跨批拼成 10 次四行调用，4 种离线顺序均与原冷路径一致。未计凑批等待。整批早停 P95 为 3.047 秒，慢于全冷 1.937 秒和普通复用 1.264 秒，五组峰值分配相同。

[研究二英文稿](02_selective/article.pdf)

![研究二对照](02_selective/figures/repack.svg)

[复现步骤、历史索引和后续试验](results/rowtest/)

## 最小分差的识别能力与重算成本

**研究一**　14B 首套 84 个复用批次中，若只看全批 32 步最小分差，任何确定性规则要覆盖 7 个偏离批次，就至少误报 55 个正常批次。加入长度后下界为 22。次套 42 批中，全局阈值与分长度阈值均检出 3 批，分别误报 24、20 批。按长度精确匹配历史正例分差只误报 11 批，却漏掉 1 批。下界仅针对已记录样本与指定特征，无法认证未来输出。

[研究一论文](01_evidence/kernel/article.pdf) · [中文报告](01_evidence/kernel/kernel_zh.pdf)

![研究一对照](01_evidence/kernel/figures/gapfloor.svg)

**研究二**　在相同 160 道 SQuAD 题上新增 1,280 次本机 HTTP 请求。普通复用、仅监测、完整草稿门控、历史标签过滤的客户端 P95 均值分别为 1.143、1.202、3.971、1.850 秒，偏离题数分别为 7、7、0、0。过滤掉 20 批误报后仍需重算 6 批，P95 比普通复用高 61.87%。过滤依赖事先知道冷路径结果，仅用于诊断。

[研究二论文](02_selective/article.pdf) · [中文报告](02_selective/selective_zh.pdf)

![研究二对照](02_selective/figures/oracle.svg)

[原始数据、复现与限制](results/frontier/)

## 提前终止与隐藏状态认证 · 两项研究复核

[研究一英文稿](01_evidence/kernel/article.pdf) · [中文报告](01_evidence/kernel/kernel_zh.pdf) · [研究二英文稿](02_selective/article.pdf) · [调度报告](02_selective/selective_zh.pdf) · [复现与原始数据](results/guard/) · [历史证据总账](RESEARCH_LEDGER.md)

**第一篇**　14B AWQ 新题 368 道。位置筛选与前缀重试把额外耗时从 31.88% 降至 11.48%，仍漏 5 条非并列偏离。始终压缩零偏离，仍慢 34.85%。 两套共 736 个不同数学目标题号，模型之间共用题目。另有 184 题历史复测。第二套 14B 子集的校准重试虽恢复 3 条偏离，23 次触发却有 20 次多余，耗时高于始终压缩。隐藏状态经验界在三个模型上都触发了所有留出批次，尚无通用低成本无损保证。

![逐项消融](01_evidence/kernel/figures/stopnew.svg)

[分层干预](01_evidence/kernel/README.md) 在真实报警批次修复 2 条却新增 3 条。用冷标签找出的 5 个漏检批次里，同一方法反而修复 4 条。必须同时报告报警、漏检与新增损害。

![分层对照](01_evidence/kernel/figures/mix15.svg)

**第二篇**　[独立 SQuAD 回放](02_selective/README.md) 使用 40 篇文段、160 道题。限制最大上下文至 384 后，14B 的短请求缓存池将峰值分配从 11485.48 降至 10173.48 MiB。普通复用在此负载没有偏离。未证明长序列也能同时提速、节省显存并保持输出。

![短池对照](02_selective/figures/fitqa.svg)

下文保留各历史轮次及其当时的结论。

## 读写交互与并列重试 · 14B AWQ

[论文](01_evidence/kernel/article.pdf) · [中文报告](01_evidence/kernel/kernel_zh.pdf) · [实验设计](01_evidence/kernel/README.md) · [数据](results/probes/) · [历史总账](RESEARCH_LEDGER.md)

14B AWQ 新增 184 题，普通复用偏离 3 条，并列重试全部恢复，但 10 次触发有 7 次多余。HTTP 平均轮内 P95 为 37.91 秒，压缩排布为 35.91 秒，普通复用为 24.90 秒。峰值分配相同。 并列重试相对全冷 P95 低 26.71%，相对普通高 52.26%。160 题并发子集与 24 题长输入的策略排名不同。当前不建议默认开启整批重试。

![新题对照](01_evidence/kernel/figures/screen.svg)

math-277 的前 24 层互换能双向转移首词元，单换 K 或 V 仅能解除真实写入的并列，反向不能复现。math-3611 单换 V 或互换最后 12 层 K、V 均双向转移，单换 K 无效。用冷候选减偏离候选的分数差计算，K 与 V 的二因素交互项分别为 −0.03125 与 0。两例不足以支持固定层段恢复。

![张量替换](01_evidence/kernel/figures/swaps.svg)

下文按历史轮次保留原始结论。

## 每个前缀接四条不同后缀 · 14B AWQ

[英文论文](01_evidence/kernel/article.pdf) · [中文报告](01_evidence/kernel/kernel_zh.pdf) · [实验设计与反例](01_evidence/kernel/README.md) · [历史证据](RESEARCH_LEDGER.md)

用首条真实请求建立缓存，其余三条用压缩排布复用。在 184 个新目标中，138 条实际复用的 4,416 个位置全部匹配同批冷参考。相对全冷，累计监测耗时降低 38.92%，峰值分配相同。相对首冷后普通复用，耗时仍高 34.85%。

并发复测覆盖其中 160 题，1,920 次 HTTP 调用。平均轮内 P95 从全冷 51.59 秒降到 35.82 秒，比单独预写后压缩低 13.34%，比首冷后普通复用高 44.32%。普通复用改变写入方式后出现新偏离 math-277。该协议是固定队列回放，未证明生产服务同时加速、节省显存和无损。

![多次使用的并发结果](01_evidence/kernel/figures/clientturn.svg)

以下保留一次性请求与既往实验。

## 14B 新题验证与并发复测 · 2026 年 12 月 31 日

[英文论文](01_evidence/kernel/article.pdf) · [中文报告](01_evidence/kernel/kernel_zh.pdf) · [数据与复现](01_evidence/kernel/README.md) · [历史证据归并](RESEARCH_LEDGER.md)

第三张 RTX 3090 上，104 道新数学题的序列偏离由 5 条降至 0 条。压缩排布比完整行恢复少用 49.37% 生成时间，比普通热复用多用 68.76%。首末层四类投影逐一扫描 1 至 2048 行，512 输入、256 命中、批量 4 时，在实测响应类分配模型下即使拆成多次调用，合计也至少需要 2048 行。

**缓存只使用一次时，直接冷执行更快。** 同阶段每轮 84 次 HTTP 请求，压缩排布、按形状分流和冷执行的平均轮内 P95 分别是 65.21、58.99、46.00 秒，三者均无序列偏离。每种策略仅两轮，不推断生产服务延迟。

![新题验证](01_evidence/kernel/figures/heldout.svg)

![分流与冷执行](01_evidence/kernel/figures/bypass.svg)

## 14B 量化复用新结果 · 压缩投影矩阵的行排布

[论文](01_evidence/kernel/article.pdf) · [中文 PDF](01_evidence/kernel/kernel_zh.pdf) · [实验与复现](01_evidence/kernel/README.md) · [历史成果归并](RESEARCH_LEDGER.md)

第二张 RTX 3090 上复测同一组 96 条。按探针响应分配有效行，生成时间较完整行恢复减少 **44.86%**，峰值分配减少 **546 MiB**。3,072 个生成位置的末层隐藏向量与全词表分数均和冷参考相等。普通热仍更快、显存更低。

| 14B AWQ 方法 | 偏离 | 生成秒 | 建缓存秒 | 生成峰值 MiB |
|---|---:|---:|---:|---:|
| 普通热 | 4/96 | 26.056 | 62.883 | 11486.0 |
| 完整行恢复 | 0/96 | 78.690 | 74.927 | 12236.1 |
| 压缩排布 | 0/96 | 43.386 | 70.191 | 11690.1 |

32B 复测包含 math-4677 的单批，原位置和压缩排布均修复第 18 步偏离。仅此一批，后缀仍需完整高度。表中生成计时含张量观测，不含首次搜索和服务排队。

![按长度看行排布代价](01_evidence/kernel/figures/rowlength.svg)

以下保留 6626108 的历史结果，32B 行位置验证及改进以后续复测为准。

## 实际行数选核与矩阵行位置实验 · 2026 年 12 月 31 日

[历史成果及 SCI 评估](RESEARCH_LEDGER.md) · [校验索引](EVIDENCE_FILES.md) · [英文论文](01_evidence/kernel/article.pdf) · [中文报告](01_evidence/kernel/kernel_zh.pdf) · [复现与公式](01_evidence/kernel/README.md) · [数据](results/kernel/)

**第一篇的主要发现**是矩阵高度相同，原始行位置仍能改变复用结果。14B AWQ 共 96 条，集中补零仍有 4 条偏离，恢复请求行位置后降至 0。3,072 个位置的末层隐藏向量与全词表分数均相等，但生成耗时为普通热的 3.06 倍，峰值增加 750.09 MiB。

| 对照 | 生成序列偏离 | 速度与适用边界 |
|---|---|---|
| FP16 三模型三域复测 | 13/288 → 0/288 | 7B 选核比补行快 10.51%，比普通热慢 1.16%，分配峰值与普通热持平 |
| 三模型额外留出 | 35/720 → 0/720 | 共用 240 个题号，512 或 2048 tokens，统计校准依赖可交换性 |
| 7B 并发客户端 | 每轮 5/84 → 0/84 | 追加 12 对，P95 增加 1.93%，95% 配对区间 +1.38% 至 +2.70% |
| 32B AWQ 形状筛选 | 1/96 → 1/96 | math-4677 第 18 步偏离。使用 CPU 卸载，未测原行位置恢复 |

![实际行数的速度与偏离](01_evidence/kernel/figures/overview.svg)

![保持矩阵高度并恢复行位置](01_evidence/kernel/figures/wide.svg)

第一篇可围绕数值复现机制准备外审。第二篇还需要独立的调度与服务负载证据。尚未同时实现端到端提速、显存降低和冷输出一致，也不能据此确定期刊分区。下文按历史版本保留实验记录。

## 写入与读取的跨层恢复实验

双阶段投影形状匹配修复了旧组全部 8 条偏离。新组 288 个模型与请求组合，普通热复用偏离 13 条，恢复后 0 条。新组独立复跑的 9,216 个生成位置，末层隐藏向量和全词表分数均与默认冷参考数值相等。

|新题主实验|偏离 / 96|双阶段偏离|相对热耗时|相对冷耗时|相对热峰值 MiB|
|---|---:|---:|---:|---:|---:|
|Qwen 7B|7|0|+13.19%|-46.15%|+61.50|
|Qwen 0.5B|2|0|+7.29%|-43.19%|+35.13|
|Smol 135M|4|0|+3.09%|-32.24%|+0.00|

表中为已驻留生成调用。预写和形状探测另计。最坏情况确定性界未放行任何一步。校准半径在可交换前提下才有边际保证。共享实验和回退结果见明细。

[英文论文](01_evidence/state/article.pdf) · [中文报告](01_evidence/state/state_zh.pdf) · [机制、上界与复现](01_evidence/state/README.md) · [实验明细](01_evidence/state/measurements.md) · [原始数据](https://github.com/aitachi/kv-running/tree/main/results/state)

![跨层恢复结果](01_evidence/state/figures/overview.svg)

![写入与读取的消融](01_evidence/state/figures/ablate.svg)

## 候选 Token 局部验证与末页复核

三域 288 条生成中，8 个首次偏离点都包含冷参考候选，但局部精确排序全部支持热路径。直接改写使偏离从 8 增到 14。末页复核避免这 6 条新增偏离，原有 8 条仍未恢复。相对普通热复用，各模型耗时增加 1.23% 至 29.31%，峰值显存持平。

同题复测 213 批，旧报警中误报占 124/144（86.11%），局部检查为 123/143（86.01%）。离线再用 1/32 半径筛选可降至 109/129（84.50%），该工作点尚无独立保证。直接改写在 7B 历史题上将偏离从 12 降到 8，在两个小模型上均恶化。当前保留为实验选项。

[英文论文](01_evidence/local/article.pdf) · [中文报告](01_evidence/local/local_zh.pdf) · [数学证明、消融与复现](01_evidence/local/README.md) · [计时和失败案例](01_evidence/local/measurements.md) · [原始记录](https://github.com/aitachi/kv-running/tree/main/results/decision)

![各策略相对默认冷参考的偏离](01_evidence/local/figures/overview.svg)

![门限敏感性](01_evidence/local/figures/radius.svg)

## 提交前门控与独立新题复测

三模型共用 274 道独立于旧测试集的新题。822 个模型与题号组合中，普通热复用、投影补行和提交前门控分别偏离 21、23、0 条。门控共重算 144/213 批，未验证三项目标同时成立。

在独立测试之后，按历史批次重新运行 7B 的两个回归案例。使用新校准阈值，变更页池和最大上下文。题号 450 的旧补行策略在第 14 步偏离。新门控触发冷重跑，最终匹配旧冷答案。题号 937 的旧补行策略在第 6 步偏离。新门控触发冷重跑，最终匹配旧冷答案。上述两题在原普通热路径上就已正确，因此不能归因于监控器独立识别了错误投影。

[论文](01_evidence/online/article.pdf) · [中文报告](01_evidence/online/online_zh.pdf) · [上界证明与复现](01_evidence/online/README.md) · [明细](01_evidence/online/measurements.md) · [原始数据](https://github.com/aitachi/kv-running/tree/main/results/online)

![独立问题对照](01_evidence/online/figures/online.svg)

|模型|热偏离|补行偏离|门控偏离|重算批数|耗时变化|峰值差 MiB|
|---|---|---|---|---|---|---|
|Qwen2.5 7B|12|17|0|49/71|+117.11%|+937.25|
|Qwen2.5 0.5B|8|5|0|50/71|+102.89%|+239.45|
|SmolLM2 135M|1|1|0|45/71|+73.79%|+83.29|

默认热复用与门控均为 144 页。假定下一批与校准批可交换，漏放错误批的边际概率至多 2%，不包括回退本身的偏离风险。整段先缓冲再决定。实验保留默认配置，未在生产服务启用。离线全历程报告可用 `python tools/kv_history.py build/KV_History.html` 重建。


## 研究一更新 · 从首层输出投影到生成翻转

两例 7B 历史故障最早在首层注意力输出投影出现差异。只把这一次投影补至冷计算行数，两例都恢复了 32 步生成。扩展到三模型 384 个模型与题号组合，自适应方案将偏离从 6 次降至 4 次，修复 4 次并新增 2 次。未证明同时加速、降低显存和保证一致性。

[英文论文](01_evidence/operator/article.pdf) · [中文报告](01_evidence/operator/operator_zh.pdf) · [实验设计与证明](01_evidence/operator/README.md) · [数据明细](01_evidence/operator/measurements.md) · [离线汇报生成与复现](01_evidence/operator/reproduce.md)

![同一冷参考上的三模型对照](01_evidence/operator/figures/overview_ops.svg)

|模型|普通热偏离|自适应偏离|恢复 / 新增|耗时变化对普通热|峰值差 MiB|不变模式内部 / 相对默认冷|
|---|---|---|---|---|---|---|
|q05|3|1|2 / 0|+2.57%|+15.54|0 / 5|
|smol|1|1|0 / 0|-0.01%|+0.00|0 / 9|
|7b|2|2|2 / 2|+2.58%|+69.50|0 / 2|

每模型 128 个题号，按批配对，题库与历史实验重叠。共享 GPU 上的同步请求时间不含建表及预热。7B 两个原偏离均恢复，同时新增两个偏离。保留普通热路径默认配置。


面向大模型推理的算子、KV Cache 与端云系统优化学习项目。项目把数学公式、带注释的代码、真实开源项目源码和可复现实验放在同一套流程中，重点关注 **正确性、TTFT、TPOT、有效吞吐、显存容量、缓存命中率、尾延迟与单位 Token 成本**。

配套教材：[《大模型算子与 KV Cache 推理优化实战教材》](docs/operator_kv_cache_textbook.pdf)。实验环境以 Windows + WSL Ubuntu、NVIDIA RTX 3070 Laptop 8GB 为主要示例；CPU-only 的容量与路由示例不要求 GPU。

## 风险检测更新｜如何减少 28 次误触发

**原始 120 条复测中，误触发从 28 次降到 8 次，但两条真实偏离只拦住了一条。** 同轮热复用 41.53 秒，两段检测加重算 49.86 秒，仍多花 20.06%。固定阈值能在这一组恢复全部输出。若业务要求逐 token 兼容，当前证据不支持默认切换。

[研究一 · 失效与参考漂移 PDF](01_evidence/evidence_zh.pdf) · [研究二 · 自适应检测与重算 PDF](02_selective/selective_zh.pdf) · [各长度及消融表](RISK_TABLES.md) · [复现](REPRODUCE_RISK.md) · [原始数据](results/risk/)

![复查原来的 120 条](01_evidence/figures/revisit.svg)

| 同一轮 7B 复查 | 选中 | 误触发 | 漏检 | 总时长 | 最终偏离 |
|---|---:|---:|---:|---:|---:|
| 普通热复用 | — | — | — | 41.53 s | 2 |
| 固定 1/64 | 30 | 28 | 0 | 74.08 s | 0 |
| 仅并列时重算 | 12 | 11 | 1 | 55.21 s | 1 |
| 两段自适应 | 9 | 8 | 1 | 49.86 s | 1 |

原报告的 78.22% 是上次固定门控加合并重算相对热复用的额外耗时。复测沿用原题、原冷参考与合并恢复，带检测的草稿逐条复现。28/30 表示触发中误报占比，误报率按负例计算为 28/118。两段法的误报率为 8/118，召回率从 2/2 降到 1/2。误报减少和漏检增加必须一起看。

### 真实并发回放与同卡对照

三个模型各用 56 条独立校准记录，客户端按照 [Azure 公开轨迹](https://github.com/Azure/AzurePublicDataset/blob/master/AzureLLMInferenceDataset2023.md)的时间间隔发出本机并发 HTTP 请求。实际发送的是公开数学题，模型调用按固定批宽串行执行。首两组采集时索引在各长度重置，A、B 每组各 72 个请求位置、32 个不同题号。追加 C 组已修正索引，使用与前两组不重叠的 72 个不同题号。这是生产到达轨迹回放，未接入线上用户。

![7B HTTP 与批次不变模式](02_selective/figures/http.svg)

**C 组 7B**　同卡 261 页实测，扩充校准四段法平均 4.15 秒，固定门控 7.39 秒，普通热复用 3.09 秒。四段法误触发 1 条、漏检 0 条，最终 0/72 条偏离。相对普通热复用，平均时长增加 34.18%，峰值增加 69.2 MiB。每条路径一次轨迹，未证明跨模型普遍成立。

|C 组每模型 72 题|普通热均值|固定均值|扩充四段均值|误触发 固定→四段|最终偏离 热 / 固定 / 四段|
|---|---:|---:|---:|---:|---:|
|Qwen 7B|3.091 s|7.386 s|4.147 s|7 → 1|1 / 0 / 0|
|Qwen 0.5B|2.082 s|5.743 s|4.071 s|12 → 9|6 / 1 / 1|
|Smol 135M|0.628 s|1.530 s|0.839 s|29 → 4|0 / 0 / 0|

7B 四段法较固定门控平均响应缩短 43.85%，但 P95 仍为 12.34 秒，普通热为 6.13 秒。对同一份固定草稿离线检查，只检测并列也能得到 1 次误报、0 次漏检，四段搜索尚未证明优于这一简单规则。Smol 这组没有真实偏离，不能评估其召回率。

![新题验证](02_selective/figures/confirmation.svg)

<details>
<summary>批次不变基线、检测消融、并发时长与显存</summary>

![各自冷参考与跨模式兼容](01_evidence/figures/references.svg)
![固定草稿消融](01_evidence/figures/ablation.svg)
![四段检测](02_selective/figures/sparse.svg)
![内存与零命中](02_selective/figures/pool.svg)

</details>

[研究一](01_evidence/README.md)统计同卡 vLLM 批次不变模式相对自身和默认冷参考的区别。[研究二](02_selective/README.md)给出两段估计、四段搜索、禁用区间跳过 top-k 和校准约束的证明。两项研究共享部分记录，所有新方法保留在实验脚本中。

## 两项研究｜缩批为何失效，如何降低恢复成本

| 研究 | 问题 | 论文与数据 |
|---|---|---|
| 01　[批次变化与数值稳定性](01_evidence/README.md) | 为什么触发了重算，仍无法恢复冷路径输出？ | [PDF](01_evidence/evidence_zh.pdf) · [消融表](01_evidence/measurements.md) |
| 02　[批次形状感知的选择性重算](02_selective/README.md) | 在相同宽度下，能否让不同来源的待重算行共用一次执行？ | [PDF](02_selective/selective_zh.pdf) · [配对结果与区间](02_selective/measurements.md) |

**结论**　跨批合并能显著降低保留原批的重算成本。7B 满宽受控实验的重算加速为 **3.88×**，104 个目标均与原批参考一致。实际按分差触发时，合并比原批恢复省时 33.93%，仍比普通热复用慢 78.22%。现有数据支持有条件地降低恢复成本，尚未证明在真实服务中同时加速、降低峰值并保证输出一致。

历史的 **2.93～4.10 倍** 比较的是原批重算与每次只跑触发行的成本。直接缩批在两个小模型的 77 个指定请求中有 8 条与冷参考不同。新实验将不同来源的触发行装入同一个原宽批次，再按来源回填答案。设一组有 K 个待重算行，批宽为 B，第 j 列的需求为 nⱼ。若组内完全兼容，允许自由换列和必须保留原列时的最少调用次数分别是

```math
N_{\mathrm{pack}}=\left\lceil K/B\right\rceil,\qquad N_{\mathrm{lane}}=\max_j n_j
```

![从不同原批收集真实重算行的流程](02_selective/figures/packing.svg)

| 同一清单的重算时间 | 保留原批 | 直接缩批 | 跨批合并 | 合并相对原批 | 合并偏离 |
|---|---:|---:|---:|---:|---:|
| Qwen2.5-0.5B | 14.33 s | 3.39 s | 5.14 s | 2.79× | 三轮均 0/29 |
| SmolLM2-135M | 12.24 s | 3.91 s | 3.29 s | 3.72× | 三轮均 0/48 |
| Qwen2.5-7B | 336.43 s | 214.76 s | 86.68 s | 3.88× | 0/104 |

小模型取八批窗口、三次重复的均值。7B 使用 25 个受控窗口，预选每个原批一行，批宽 2/4/8，输入 512～8192，输出 32～256。小模型与 7B 的硬件和触发清单不同。表中耗时不含草稿和排队。Qwen 0.5B 合并仍花费缩批的 1.52 倍时间，低流量下等待也可能抵消收益。

![7B 序列长度与批次对比](02_selective/figures/scaling.svg)

**显存**　7B 已知负载按需定容为 273 页，KV 池从配置值 1064 MiB 降至实测 955.5 MiB，PyTorch 分配峰值从 18054.18 降至 17946.02 MiB（约 0.60%）。合并重算 85.90 秒，相对标准原批加速 3.92×，0/104 偏离。强制限制为 144 页后，峰值降至 16382.18 MiB，重算 112.49 秒，4/104 偏离。各页池在独立进程运行，不能把 273 页与标准合并间的微小时差归因于定容。

**实际触发**　7B 共 120 条，普通热复用 41.63 秒、2 条偏离。检测触发 30 条，其中 28 条草稿原本就与冷参考一致。计入草稿后，原批恢复 112.30 秒、单行或小批重算 83.15 秒、满宽合并 74.20 秒，分别有 0、3、0 条偏离。以上假定前缀已驻留。若计入各来源的建前缀开销，合并共 124.13 秒，高于独立冷请求的 90.26 秒。

![7B 计入检测和草稿后的结果](02_selective/figures/natural.svg)

<details>
<summary>展开查看失效分析、位置消融、排队和容量对照图</summary>

![研究一实验设计](01_evidence/figures/design.svg)
![冷参考与偏离](01_evidence/figures/flips.svg)
![重算对照](01_evidence/figures/controls.svg)
![恢复耗时](01_evidence/figures/costs.svg)
![同轮重算对照](02_selective/figures/retries.svg)
![窗口与等待](02_selective/figures/waiting.svg)
![就绪队列](02_selective/figures/online.svg)
![显存与容量](02_selective/figures/capacity.svg)

</details>

[复现与核验](REPRODUCE_SHAPE.md) · [原始 token ID 与计时](results/shape/) · [统计汇总](results/shape/summary.json) · [算法和单测](tests/test_shape.py)

两项研究共享部分请求，分别讨论失效机制和调度干预。仅用于实验，未改动默认服务路径。近期相关方法和对照边界见[研究二第六节](02_selective/README.md)。下文保留历次实验以便追溯。

<!-- BEGIN ENGINE STUDY -->
## 引擎内风险检测、提前停止与动态 KV 驻留

[双模型研究报告 PDF](docs/engine_study_zh.pdf) · [算法与证明](docs/engine_study.md) · [逐组消融及失败案例](docs/engine_results.md) · [原始记录](results/engine) · [Triton 内核](examples/engine_margin.py)

**历史开销 8.35% 是否解决？** 在 40 块池的匹配短回答中，Qwen2.5 和 SmolLM2 的联合开销点估计分别为 **6.32% 和 2.71%**。两个区间仍覆盖 8.35%。八路缩批重算代价更高，还会引入新分歧。现有结果不足以支持默认启用，也没有证明同一负载下延迟、显存、输出分歧同时下降。

每个模型使用 108 条校准、324 条串行留出和 600 条额外批处理题。共 2,064 个模型与输入组合，另有匹配子集和压力测试。vLLM 0.30.0、FP16、RTX 3070 Laptop。以下为相对**同配置普通复用**的均时变化，负值更快。分歧按完整生成 ID 与独立零命中路径比较。不同实验的时间不能直接相减。

|模型|实测路径|样本|均时变化及配对 95% 区间|分歧数，普通 → 策略|
|---|---|---:|---:|---:|
|Qwen2.5-0.5B|完整复查|324|+1.18% [−3.36%, +6.16%]|4 → 2|
|Qwen2.5-0.5B|提前停止|324|+2.23% [−3.47%, +8.11%]|4 → 2|
|Qwen2.5-0.5B|Triton 联合|108|+6.32% [−2.99%, +16.41%]|2 → 0|
|Qwen2.5-0.5B|八路缩批重算|600|+29.15% [+17.68%, +41.61%]|10 → 10|
|SmolLM2-135M|完整复查|324|+13.94% [+6.81%, +21.11%]|7 → 2|
|SmolLM2-135M|提前停止|324|+8.52% [+2.73%, +14.36%]|7 → 2|
|SmolLM2-135M|Triton 联合|108|+2.71% [−4.69%, +10.79%]|2 → 1|
|SmolLM2-135M|八路缩批重算|600|+54.14% [+38.56%, +70.79%]|0 → 3|

![双模型均时变化和置信区间](docs/engine/comparison.svg)

### 哪些开销可以消除

[串行采样器](examples/engine_live.py)在首次低间隔时终止尚未提交的草稿。Qwen 和 Smol 分别净少算 28、141 个草稿 token。[快速路径](examples/engine_residency.py)直接在 GPU 归约前两名，只对命中请求启动检查。按步阈值取校准分歧的最大最小间隔与数值尺度下限中的较大者。

```math
\gamma_t=z_{t,(1)}-z_{t,(2)},\qquad
T_t=\max\left(\tau_n,\frac{|z_{t,(1)}|+|z_{t,(2)}|}{2046}+2^{-24}\right)
```

当间隔不高于阈值时重算。理论结论分别依赖校准分数可交换、逐项扰动有界等条件。批形状改变和多层误差可能违反条件，不能据此承诺无损。

![采样器和调度流程](docs/engine/mechanism.svg)

### 为什么保留失败记录

[八路实验](examples/engine_batch.py)中，Qwen 修复 3 条输出又新增 3 条分歧。Smol 新增 3 条。[重新提交相同请求](examples/engine_retry.py)时，Qwen 与 Smol 的 77 个触发行中，缩批重算有 8 条偏离原冷答案，保留原八路为 0 条。两模型重算总耗时分别从 3.51 秒升至 14.39 秒、从 3.47 秒升至 10.19 秒。 这说明冷重算也要控制批次内容与形状。两模型八路首个数字匹配均未改善。

**实际显存**　从 64 块切换到 40 块，去重 KV 张量存储分别从 48 降至 30 MiB、90 降至 56.25 MiB。PyTorch 分配峰值分别从 1078.49 降至 1060.49 MiB、391.27 降至 357.52 MiB。池大小按进程设置，运行时动态保护近期命中的空闲页。单 token 压力测试的分歧保持为零，不能解释为分歧率下降。

<details>
<summary>展开查看阈值、批次、缓存竞争和显存对照</summary>

![逐条审计](docs/engine/audit_rows.svg)
![阈值回放](docs/engine/risk.svg)
![八路批处理](docs/engine/batch.svg)
![重算形状复验](docs/engine/retry_shape.svg)
![快速归约](docs/engine/quick.svg)
![驻留实验](docs/engine/residency.svg)
![存储与峰值](docs/engine/memory.svg)
![联合判据](docs/engine/decision.svg)

</details>

<!-- END ENGINE STUDY -->

## 面向大模型推理的数值稳定性感知 KV Cache 自适应复用机制

*Numerical Stability-Aware Adaptive KV Cache Reuse for Large Language Model Inference*

[五页研究增补 PDF](docs/stability_study_zh.pdf) · [证明、消融与复现](docs/stability_study.md) · [23 篇研究与 SOTA 对照范围](docs/stability_literature.md) · [原始记录与汇总](results/stability) · [策略代码](examples/stability_policy.py)

**直接复用最快，联合策略在本次留出集上保留了冷路径输出。** vLLM 0.30.0、Qwen2.5-0.5B-Instruct、FP16、RTX 3070 Laptop，108 条校准，324 条留出，另对其中 108 条做批次不变对照。最多输出 8 个 token，串行测完整响应，前缀已建好。重算计时包含在联合路径内。

|路径|均值 ms|P95 ms|相对零命中的均时变化与 95% 区间|序列分歧|
|---|---:|---:|---:|---:|
|零命中|252.51|444.02|基准|参照|
|直接复用|226.91|379.39|−10.14% [−13.46%, −6.49%]|2/324|
|复用并返回候选分数|251.41|503.89|−0.44% [−4.27%, +3.81%]|2/324|
|成本准入与间隔复查|245.86|480.33|−2.64% [−6.64%, +1.69%]|0/324|

**适用范围**　长前缀 GSM8K 子集的联合路径比零命中快 8.46%，全组比直接复用慢 8.35%。联合路径平均拟复用载荷从 7.60 降为 6.00 MiB，物理 KV 池固定。总体加速、显存节省和普遍一致性均未得到证明。实验入口独立，默认行为保持不变。

```math
\gamma_t=z_{t,(1)}-z_{t,(2)},\qquad g=\min_{1\leq t\leq m}\gamma_t,\qquad \mathrm{retry}\iff g\leq 1/64
```

先按类别净收益和单前缀字节预算决定是否复用。对准入请求缓冲草稿，检查每一步分差。校准中零分歧，沿用经验阈值。留出集的两例差异发生在第 3 和第 6 步，只看首步会全部漏掉。实际策略分别通过重算与绕过恢复冷答案，任务得分没有提高。

![按请求准入、检查间隔与重算](docs/stability/flow.svg)
![三类负载与合并结果的配对延迟区间](docs/stability/latency.svg)

<details>
<summary>查看分歧案例、独立实例对照与相关工作</summary>

![分歧位置与误报](docs/stability/events.svg)
![批次不变模式对照](docs/stability/controls.svg)
![论文对照与证据边界](docs/stability/related.svg)

</details>

<!-- BEGIN KV RESEARCH -->

[**下载 14 页中文汇总报告**](docs/kv_research_report_zh.pdf) · [全部矢量图和高清图](docs/figures/) · [受控实验设计](docs/cache_ablation.md) · [原始数据](results/ablation/)

![KV 缓存与推理优化实验报告](docs/figures/overview.png)

## 图解 KV 缓存的收益与风险

**保留默认请求顺序。** 在 36 块实验中，分组把命中率从 0 提高到 55.74%，平均每轮却慢了 5.32%。同一请求还在第一个输出 token 上发生分歧。应先比输出，再分别测预填充、解码和整轮等待时间。

![缓存命中率只能解释一部分结果](docs/figures/knowledge.svg)

设第 i 个请求有 n 个输入 token，其中 h 个可复用。下式分别定义按 token 加权的命中率与尚需预填充的 token 数。

```math
H=\frac{\sum_i h_i}{\sum_i n_i},\qquad U=\sum_i(n_i-h_i),\qquad 0\leq h_i\leq n_i-1
```

<details>
<summary>展开结构图、分页容量、碎片率与下级缓存收益</summary>

![先把容量、碎片和传输分开计算](docs/figures/capacity.svg)

L 为层数，H 的 KV 下标表示 KV 头数，d 为头维，s 为单元素字节，P 为页长。假设请求间不共享。示例 269 页、每页 16 个槽位，空置 58 个，碎片率为 1.35%。

```math
b=2LH_{\mathrm{KV}}d\,s,\quad C_{\mathrm{pages}}=bP\sum_i\left\lceil n_i/P\right\rceil
```

```math
\rho=1-\frac{b\sum_i n_i}{C_{\mathrm{pages}}},\qquad \Delta T=T_{\mathrm{saved}}-\left(\frac{D}{B}+\tau\right)
```

传输量 D 除以有效带宽 B，再加固定延迟 τ。传输 1 GiB、带宽 16 GB/s、固定开销 2 ms，合计 69.11 ms。若可省 120 ms，理论净省 50.89 ms。

</details>

### 对照实验如何排除混淆因素

![把缓存开关、容量和分段逐项拆开](docs/figures/workflow.svg)

将同一个请求的输出与关闭复用的基线逐位比较。D 为请求是否出现任一 ID 分歧，R 为出现分歧的请求比例。重复同一条请求不能增加独立问题的数量。

```math
D_i=\mathbf{1}\!\left[\exists\,t:\ y_{i,t}\ne y^{(0)}_{i,t}\right],\qquad R=\frac{1}{N}\sum_{i=1}^{N} D_i
```

![分组提高命中率，却延长了整轮时间](docs/figures/service.svg)

```math
\Delta_{\mathrm{mean}}=\frac{\overline{T}_B}{\overline{T}_A}-1,\qquad \frac{3571.915}{3391.335}-1\approx 5.32\%
```

<details>
<summary>展开六对 AB / BA 观测与服务端计时公式</summary>

![配对结果显示延迟波动不可忽略](docs/figures/pairs.svg)

```math
\delta_j=100\left(\frac{T_{B,j}}{T_{A,j}}-1\right),\quad \widetilde{\delta}=\mathrm{median}_{j=1}^{6}\,\delta_j
```

```math
\overline{t}_{k}=\frac{S_{k,\mathrm{end}}-S_{k,\mathrm{start}}}{N_{k,\mathrm{end}}-N_{k,\mathrm{start}}}
```

36 块时六对中有五对变慢，配对变化中位数为 +6.55%。上页的 +5.32% 是轮均耗时之比。样本仅六对，未作总体显著性或独立同分布假设。

每轮直方图计数差须为 36。分组每条预填充多 1.99 ms，解码多 2.80 ms，TTFT 多 2.09 ms。TTFT 已含预填充，不可重复相加。尚无内核级时间线。

</details>

### 什么时候值得复用已驻留的前缀？

![长前缀已驻留时，复用更有价值](docs/figures/lengths.svg)

```math
\delta^{\mathrm{warm}}_j=100\left(\frac{T_{\mathrm{warm},j}}{T_{\mathrm{cold},j}}-1\right)
```

1920-token 组冷、热中位数为 141.00 和 90.82 ms，六对均加速且输出一致。256-token 组中位变化为 −9.50%，但六对都改变输出。不能只按速度选策略。 前缀由固定输入片段重复构成，每行内仅改变是否可读到预热的页。跨行内容也随长度改变。未计入构建缓存、空闲占用和多用户竞争的机会成本。 [高清 PNG](docs/figures/lengths.png)

### 为什么同一个问题会生成不同的首词？

![分歧出现在第一个生成 token](docs/figures/margin.svg)

首个生成位置上，两个候选的对数概率差等于它们的 logit 差。下标分别为 Define 与 What 的 token ID。

```math
p_j=\frac{\exp(z_j)}{\sum_k\exp(z_k)},\qquad \Delta=\log p_{18614}-\log p_{3555}=z_{18614}-z_{3555}
```

强制每步最多 256 token，关闭跨请求复用后仍生成 Define，差值为 0.0078125。四个生成 ID 与 256 命中组相同，但完整前五概率不完全相同。

<details>
<summary>展开独立精度对照与首选 token 稳定的充分条件</summary>

![近似并列时，小误差足以改变排序](docs/figures/precision.svg)

```math
\gamma=z_{(1)}-z_{(2)},\quad \|\widehat{z}-z\|_\infty\leq\varepsilon,\quad \gamma>2\varepsilon\ \Longrightarrow\ \mathrm{argmax}\,\widehat{z}=\mathrm{argmax}\,z
```

若每个分数偏移至多 ε，原第一名最坏下降 ε，竞争者最多上升 ε。原间隔大于 2ε 才能用此界保证首选不变。条件不满足时也可能保持原排序。

相对整段，切分后最大绝对 logit 差在 FP32 下约为 0.00002623，在 FP16 下为 0.046875。FP16 偏移方向与 vLLM 不完全相同，仍不能指认某个算子出错。

</details>

### 工程优化分别解决什么问题？

![压缩页直接参与注意力计算](docs/figures/kernel.svg)

把每页的最大值、指数和、加权向量归约到共同尺度。下式中 P 为页内位置集合，o 为单次注意力输出。

```math
s_i=q^\top k_i/\sqrt{d},\quad m_j=\max_{i\in P_j}s_i,\quad m=\max_j m_j
```

```math
\ell_j=\sum_{i\in P_j}e^{s_i-m_j},\quad u_j=\sum_{i\in P_j}e^{s_i-m_j}v_i,\quad o=\frac{\sum_j e^{m_j-m}u_j}{\sum_j e^{m_j-m}\ell_j}
```

FP16 SDPA 为 89.09 微秒，压缩页直读为 46.08 微秒，速度比约 1.93。合成张量取三个种子的中位数。没有把该内核接入 vLLM，本页不能解释服务分歧。 [高清 PNG](docs/figures/kernel.png)

<details>
<summary>展开 INT8 量化公式、误差与显存口径</summary>

![量化轴决定异常值影响哪些元素](docs/figures/quant.svg)

```math
s_g=\frac{\max(\max_{i\in g}|x_i|,10^{-8})}{127},\quad \hat{x}_i=s_g\,\mathrm{clip}\!\left(\mathrm{round}(x_i/s_g),-127,127\right)
```

```math
E=\frac{\|\hat{o}-o_{\mathrm{FP16}}\|_2}{\|o_{\mathrm{FP16}}\|_2},\quad 1-\frac{1+4/64}{2}=46.875\%
```

单层 8192 token 的 K 和 V 载荷从 16 降为 8.5 MiB，计入缩放因子，另有 264 KiB 合并工作区。参考张量同时驻留，未证明进程峰值显存下降同样比例。

对量化后独立还原的 FP32 SDPA 校验计算，再对原始 FP16 输出计算相对 L2。24 组覆盖两种长度、两种缩放、两种压力和三枚种子，未测真实语料困惑度。

</details>

<details>
<summary>展开 LRU、保护与老化策略的命中率热图</summary>

![保护旧热点也可能拖慢新热点进入](docs/figures/policy.svg)

```math
K_{\mathrm{protected}}\leq\left\lfloor0.75K\right\rfloor,\qquad \Delta_{\mathrm{pp}}=100(H_{\mathrm{policy}}-H_{\mathrm{LRU}})
```

仅复用连续完整页，至少留一枚 token 计算 logits。只淘汰当前请求没有锁定的叶子。保护版提升重复命中的块，老化版在连续八次其他访问未复用后撤销保护。

40 块切换热点时，从保护版 72.76% 回升至老化版 83.74%，仍低于 LRU 的 85.54%。扫描型流量可先做离线试验，未知流量优先保留 LRU 作为基线。

</details>

### 研究价值与期刊投稿判断

**现有成果适合继续发展为系统实证研究，尚不足以主张原创算法或普适性能优势。** SCI / SCIE 收录的是期刊。稿件需要按目标刊物单独审查研究问题、原创性、技术严谨性与外部有效性。

![研究贡献与期刊投稿边界](docs/figures/methods.svg)

- **已有方法**　[KIVI](https://arxiv.org/abs/2402.02750) 已研究 K/V 分轴量化，[Flash-Decoding](https://crfm.stanford.edu/2023/10/12/flashdecoding.html) 已采用分块与跨块归约。仓库独立实现了 INT8 两阶段内核，没有复现整篇论文或证明优于先进部署方案。
- **相近实证**　[Same Request, Different Answer](https://arxiv.org/abs/2609.04748) 已研究缓存诱发的分歧。这里值得跟进的是零命中强制分段、同模式开关复用和独立精度对照的组合。尚无证据证明该设计首创。
- **待验证假设**　以冷路径前两名的 logit 间隔分层，在独立文档上测首词翻转率。下式只在分母非零时计算，尚未验证阈值可用于预测。

```math
R_{\mathrm{flip}}(\gamma\leq t)=\frac{\sum_i\mathbf{1}[\gamma_i\leq t]\,\mathbf{1}[y_{i,1}\ne y^{(0)}_{i,1}]}{\sum_i\mathbf{1}[\gamma_i\leq t]}
```

用独立语料、多个模型家族、硬件和引擎复测；加入真实任务得分与并发延迟。按文档或会话聚类估计置信区间，保留未见测试集。用算子追踪隔离分段、精度和后端。

<details>
<summary>展开算子复核、来源与图表构建说明</summary>

![复现入口与参考文献](docs/figures/audit.svg)

[KIVI · K 与 V 的量化轴](https://arxiv.org/abs/2402.02750) · [Flash-Decoding · 拆分与归约](https://crfm.stanford.edu/2023/10/12/flashdecoding.html) · [Same Request, Different Answer · 缓存分歧](https://arxiv.org/abs/2609.04748) · [vLLM · Batch Invariance](https://docs.vllm.ai/en/stable/features/batch_invariance/) · [PrefixShield · 一次性流量与租户](https://arxiv.org/abs/2608.01657) · [Feather · 批量与前缀同质性](https://arxiv.org/abs/2605.06046) · [Clarivate · 期刊遴选与索引](https://clarivate.com/academia-government/scientific-and-academic-research/research-discovery-and-referencing/web-of-science/web-of-science-core-collection/editorial-selection-process/journal-evaluation-process-selection-criteria/) · [IEEE Computer Society · 评审指南](https://www.computer.org/publications/reviewer-resources)

详见 [图表构建与版本说明](docs/figures/README.md)。

</details>

<!-- END KV RESEARCH -->

## 2026-12-29 · 为什么缓存命中后，回答变了、耗时也变长了？

[完整实验与逐组对比](docs/cache_ablation.md) · [原始请求记录](results/ablation/) · [统计结果](results/ablation/summary.json) · [复现脚本](examples/cache_server.py)

**建议保留默认顺序。** 对 12 份文档的测试，最早分歧出现在请求 `[6,2]` 的第一个生成 token。整段预填充时，服务返回的 `What` 和 `Define` 对数概率并列，贪心选择 `What`。复用 256 个 token 后，`Define` 领先 0.0078125。关闭跨请求复用、只把每步预算限制为 256，零命中也能复现这次切换。证据支持预填充分段引发的数值敏感性，尚未锁定到单个算子。

六组 vLLM 0.30.0 服务配置，共 2592 个计时请求。A 交错，B 同文档分组，各六轮。每轮 36 条、每条输出 4 token。差异按生成 ID 与默认关闭前缀缓存时的同一条请求比较。

| 设置 | A / B 命中率 | A / B 轮均耗时 | A / B 输出差异数（各 216 条） |
|---|---:|---:|---:|
| 关闭复用 | 0 / 0 | 3.424 / 3.417 s | 0 / 0 |
| 36 块 | 0 / 55.74% | 3.391 / 3.572 s | 0 / 6 |
| 64 块 | 55.74% / 55.74% | 3.214 / 3.321 s | 6 / 6 |
| 关闭复用，每步 256 token | 0 / 0 | 4.866 / 4.536 s | 6 / 6 |
| 36 块，批次不变模式 | 0 / 55.74% | 4.091 / 4.115 s | 6 / 6 |
| 关闭复用，批次不变模式 | 0 / 0 | 4.816 / 5.003 s | 6 / 6 |

- **速度**　36 块时分组在六对中慢了五对，整轮均值增加 5.32%。服务端平均每条预填充多 1.99 ms，解码多 2.80 ms。不同模式分开启动，绝对时间受机器负载影响。
- **正确性**　64 块时 A、B 彼此一致，但都不同于关闭缓存的基线。独立 Transformers FP32 参考在五种切分下均选 `Define`。这项检查评估数值与输出一致性，未评价语义质量。
- **可选缓解**　在批次不变模式内部比较，开启复用的 432 条与同模式关闭复用的对照全部一致，30 个概率探针也一致。但这条计算路径改变了原始冷请求的输出，实测耗时也高于普通 36 块组。未将它或重排设为默认。
- **适用范围**　另做 36 对固定尾部的冷热实验。1920-token 前缀已驻留时，六对都更快，配对耗时中位降幅 37.80%，生成 ID 均一致。256-token 组也全部更快，但六对都改变输出。单请求冷热收益不能直接外推到整轮重排。

复核归档只需运行 `python -m unittest discover -s tests -v` 与 `python examples/cache_analysis.py`。GPU 环境与重跑命令见[实验说明](docs/cache_ablation.md#复现与核查)。原始实验及其失败记录保留在下文。


## 2026-12-28 核验与新实验

[中文核验报告](docs/kv_audit_20261228.pdf) · [回归测试](tests/test_labs.py) · [GPU 原始测量](results/kv_int8.json) · [缓存回放](results/prefix_policy.json)

基线为 `44fb51f`。保留原教材、日志和历史数值。本轮修正了分页迭代器被耗尽、大整数向上取整、非法容量与带宽、异常观测被放行、Triton 错误布局和 vLLM 缺少命中断言等问题。教材共 42 页，本轮仅核查文件可读性和对应实验，未逐页审校。

### 先跑标准库测试

```bash
python -m unittest discover -s tests -v
python examples/prefix_policy_lab.py
```

Python 3.10+。CI 在 3.10 和 3.13 上检查 CPU 脚本及结果漂移。GPU、服务和源码实验需各自的兼容环境。每次复跑会更新相应的结果文件，请先保留需要对比的记录。

### KV 压缩与单步注意力

```bash
python examples/kv_int8_lab.py
```

WSL Ubuntu 22.04，RTX 3070 Laptop 8 GB，PyTorch 2.13.0+cu129，Triton 3.7.1。单请求、8 头、头维 64、一个查询，完整页长 64。对称 INT8 码加 FP32 缩放因子，V 逐 token，K 在逐 token 和页内逐通道间选择。第一阶段融合读取、反量化与页内注意力，第二阶段通过最大值和分母合并各页。用解码后的 FP32 SDPA 做独立校验，再对原始 FP16 SDPA 计算相对 L2。24 组结果均通过校验。

| 长度与输入 | K 缩放 | FP16 SDPA | 还原再 SDPA | 两阶段直读 | 直读相对 L2 |
|---|---|---:|---:|---:|---:|
| 1024 普通 | 逐通道 | 23.55 µs | 64.51 µs | 16.38 µs | 0.80% |
| 8192 普通 | 逐通道 | 89.09 µs | 414.72 µs | 46.08 µs | 0.81% |
| 8192 首通道放大 16 倍 | 逐 token | 89.09 µs | 410.62 µs | 46.08 µs | 9.00% |
| 8192 首通道放大 16 倍 | 逐通道 | 90.11 µs | 416.77 µs | 46.08 µs | 0.83% |

每个输入用 Triton do_bench 取中位数，再对种子 42、43、44 取中位数。8192 普通输入逐通道路径约为 FP16 的 **1.93 倍速度**。单层 KV 载荷从 16 降至 8.5 MiB（含缩放，减少 46.875%），另需 264 KiB 合并工作区。未计入编码和追加写入，测试同时保留参考张量，不能推算峰值显存、真实模型精度或服务吞吐。当前内核只覆盖表中形状和合成张量，尚未接入 vLLM。

### 前缀替换策略的适用边界

`PrefixCache` 以命名空间和完整祖先路径区分块，每次仅淘汰未锁定叶子。只计算连续整块命中，保留最后一个 token 求 logits；超出容量的尾部不驻留。保护策略把复用过的块放入最多占 75% 容量的保护队列，老化版在连续 8 个其他请求未命中后撤销保护。模拟器遍历叶子，适合教学与小规模回放。

| 40 块容量，按输入 token 计 | LRU | 保护 | 保护加老化 |
|---|---:|---:|---:|
| 4 个热点混入 25% 一次性文档 | 65.93% | 76.58% | 68.09% |
| 每 60 次切换一组热点 | 85.54% | 72.76% | 83.74% |
| 8 文档轮转 | 12.38% | 12.38% | 12.38% |
| 成对重复 | 55.79% | 55.79% | 55.79% |

每次回放 480 请求，每条 129 token，块长 16。4 种轨迹 × 3 个容量 × 3 种策略 × 5 个种子共 180 组，表中取均值。轮转与成对轨迹固定，种子不会产生额外样本。扫描场景可试保护，变化频繁时优先 LRU。结果中的 p95_uncached 单位为 token，不代表时间。

### 本轮真实服务与工具复核

使用 WSL 原生 vLLM 0.30.0，与历史 0.35.0 环境分开记录。Qwen2.5-0.5B-Instruct、FP16、eager、36 块 × 64 token。32 块配置启动时服务仅估计支持 1984 token，低于要求的 2048。独占实例的两次请求分别命中 0 和 320，累计命中 320、查询 686。按文档三问构造离线工作集，先交错、再分组两轮、最后交错。每轮先发送三条长输入，校验所有文档首次访问均冷。下表排除冲刷请求。

| 规模 | 交错命中 / 输入 | 分组命中 / 输入 | 文本校验 |
|---|---:|---:|---|
| [8 份文档](results/ordering_8.json) | 4096 / 7344 | 4096 / 7344 | 24 条一致 |
| [12 份文档](results/ordering_12.json) | 0 / 11022 | 6144 / 11022 | 两轮分组均有同一条差异，校验失败 |

**不建议默认重排。** 12 份文档下分组命中率达 55.74%，但两轮请求耗时合计的均值为 3.714 秒，交错为 3.483 秒。每轮 36 条，每条生成 4 token。两轮分组中请求 `[6,2]` 的文本都从 “What is the purpose” 变为 “Define TTFT.”。尚未区分数值差异、执行路径或缓存实现的影响。后续已固定输入 ID 并完成候选概率与独立 logits 对照，详见[分歧证据](docs/cache_ablation.md#分歧证据)。8 份文档的耗时波动较大，未据此计算速度比。

通过 `KV_DOCUMENTS=8` 或 `12` 选择规模。脚本按请求标识比对贪心文本，差异保存在 `ordering.json` 并触发非零退出。仓库记录另附服务版本和脱敏后的冷热校验。关停时观察到引擎退出与信号量清理告警，未验证长期反复启停的资源回收。此实验不衡量在线排队公平性。

| 复核项 | 本轮证据 |
|---|---|
| Windows Python 3.13.5 / WSL Python 3.10.12 | 标准库回归 16 项，另有 6 条路由示例。两平台回放 JSON 一致 |
| CUDA 算子 | [复测数据](results/operator_audit.json)。向量加法 1.252 / 1.055 ms，RMSNorm 1.085 / 4.322 ms，分步注意力与 SDPA 3.392 / 0.253 ms。与初版环境及负载不同 |
| SGLang 1.0.1 | 真实 RadixCache 示例复跑得到 4、4、6，未重跑官方完整测试 |
| llama.cpp 5e6424e | 量化函数 CTest 1/1，Qwen3.5-0.8B Q4_0、CPU 4 线程、3 轮，pp128 为 157.79 ± 41.89，tg32 为 9.13 ± 5.96 token/s。同期有其他测试运行 |

### 研究依据与差距

- [KIVI](https://arxiv.org/abs/2402.02750) 提出 K、V 不同量化轴。[InnerQ](https://arxiv.org/abs/2602.23200) 关注硬件友好的反量化与异常值。这里使用独立实现的 INT8 两阶段内核，没有复刻论文的 2-bit 或混合精度方案。
- [PrefixShield](https://arxiv.org/abs/2608.01657) 和 [Harvard Systems 2026-12 实验](https://systems.seas.harvard.edu/blog/prefix-cache-eviction/) 提示需检查一次性流量和 LRU 基线。模拟器没有实现多租户计费或债务机制。
- [Feather](https://arxiv.org/abs/2605.06046) 研究批内前缀同质性。下方只测离线串行重排，未实现强化学习调度。[RR-Evict](https://arxiv.org/abs/2609.32278) 和 [Penelope](https://arxiv.org/abs/2611.00391) 提示进一步验证多轮尾延迟和非连续重算成本，当前不复用缺失祖先的后缀。

## 内容范围

- **GPU 算子**：CUDA 并行映射、合并访存、Roofline、Triton 向量加法、RMSNorm、融合 SDPA。
- **KV Cache**：MHA/GQA、容量计算、分页、内部碎片、前缀复用、多级 GPU/CPU/远端缓存。
- **推理框架**：vLLM 的块池与调度、SGLang 的 RadixCache、llama.cpp 的 GGUF 与分层分片接口。
- **服务优化**：连续批处理、Chunked Prefill、PD 分离、量化、投机解码、TP/PP/DP/EP。
- **具身端云协同**：多模型路由、置信度、数据年龄、schema、异步取消、重规划与安全降级。

## 目录

```text
kv-running/
├── examples/                 # 带详细注释的可运行示例
│   ├── kv_cache_lab.py       # KV 容量、分页与多级缓存收益
│   ├── prefix_policy_lab.py  # 有界前缀回放与淘汰对照
│   ├── kv_int8_lab.py        # INT8 压缩页与 Triton 注意力
│   ├── cuda_operator_lab.py  # Triton/CUDA 算子正确性与性能
│   ├── vllm_service_lab.py   # vLLM 服务与前缀缓存验证
│   ├── sglang_prefix_demo.py # 真实 RadixCache 前缀树示例
│   └── embodied_router.py    # 具身多模型路由与安全降级
├── results/                  # 可机读的实验结果 JSON
├── docs/                     # 配套 PDF 教材与实验报告
├── requirements.txt          # 轻量 CPU 示例依赖
├── requirements-gpu.txt      # GPU 示例依赖提示
└── .gitignore                # 排除模型、虚拟环境、构建目录和密钥
```

## 快速开始

### 1. KV Cache 容量与分页

只需要 Python 标准库：

```bash
python examples/kv_cache_lab.py
```

每 token 的理论 KV 字节数为：

```text
2 × 层数 × KV 头数 × 每头维度 × 每元素字节数
```

因子 2 分别对应 K 和 V。实际系统还需考虑对齐、页元数据、混合状态、激活、CUDA Graph、工作区和分配器缓存。

### 2. 具身路由与安全降级

```bash
python examples/embodied_router.py
```

示例覆盖正常路径、低置信度、旧数据、异常理解、长尾能力和非法置信度，并使用确定性断言验证路由结果。

### 3. Triton/CUDA 算子实验

需要支持 CUDA 的 PyTorch、Triton 和兼容 NVIDIA GPU：

```bash
python examples/cuda_operator_lab.py
```

实验顺序固定为：构造输入 → 自定义算子 → 独立参考实现 → 正确性断言 → 预热 → CUDA 基准 → 保存 JSON。不能用主机提交时间冒充 GPU 完成时间。

### 4. vLLM

源码分析使用官方仓库；服务运行可使用官方发布 wheel。请按当前官方文档选择 Python、PyTorch 和 CUDA 版本。

```bash
mkdir -p repos
git clone --depth 1 https://github.com/vllm-project/vllm.git repos/vllm
cd repos/vllm
uv venv --python 3.14 .venv-release
uv pip install --python .venv-release/bin/python vllm --torch-backend=auto
cd ../..
# 模型放入 models/Qwen2.5-0.5B-Instruct；也可用 VLLM_BIN 指定服务程序。
python examples/vllm_service_lab.py
```

可通过 `VLLM_BIN`、`VLLM_MODEL`、`VLLM_PORT`、`KV_RESULTS` 指定程序、模型、端口与输出目录。请使用独占服务，新脚本要求首条冷、第二条命中，且最多等待 30 秒核对累计查询与命中计数。失败会返回非零状态。可选的离线顺序实验使用小 KV 池，需支持块数覆盖参数。

```bash
KV_ORDERING=1 KV_RESULTS=build/order python examples/vllm_service_lab.py
```

服务脚本会启动本地小模型、轮询 `/health`、发送具有公共前缀的请求、读取 `cached_tokens` 与 Prometheus 指标，并在结束后关闭服务。模型路径、端口和资源参数在脚本顶部集中配置。

本机旧 CUDA 12.4 与 FlashInfer 0.7.6.post1 的采样 JIT 存在编译选项不兼容，因此示例通过官方开关 `VLLM_USE_FLASHINFER_SAMPLER=0` 使用原生采样器。该设置只改变采样路径；FlashAttention、前缀缓存和 KV 管理仍由 vLLM 执行。其他环境应先按官方兼容性配置，不需要机械复制这一开关。

### 5. SGLang RadixCache

```bash
mkdir -p repos
git clone --depth 1 https://github.com/sgl-project/sglang.git repos/sglang
# 按仓库 python/pyproject.toml 创建受支持的环境；完整服务建议采用官方容器。
PYTHONPATH=repos/sglang/python python examples/sglang_prefix_demo.py
```

真实对象来自 `sglang.srt.mem_cache.radix_cache.RadixCache`，不是用普通字典模拟前缀树。本机使用 Python 3.11.18 和 SGLang 1.0.1，示例两次前缀匹配均为 4 token，共享后树中总计 6 token；结果见 `results/sglang_demo.json`。官方测试最终为 48 passed、63 subtests passed，日志见 `results/sglang_test.log`。官方单元测试路径为：

```text
test/registered/unit/mem_cache/test_radix_cache_unit.py
```

### 6. llama.cpp

```bash
git clone --depth 1 https://github.com/ggml-org/llama.cpp.git
cd llama.cpp
cmake -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build -j 8
./build/bin/llama-bench -m /path/to/model.gguf -p 128 -n 32
```

`n_gpu_layers`、`split_mode`、`tensor_split` 和 KV dtype 应按当前官方接口与构建后端核对。仅写入 offload 参数并不能证明实际使用了 GPU，必须读取后端日志。

## 初版历史实验摘要

### 算子与 KV 容量

| 实验 | 实现/配置 A | 实现/配置 B | 本机结果 |
|---|---|---|---|
| 16,777,216 个 FP16 向量加法 | 自定义 Triton | PyTorch | 0.28365 ms / 0.28440 ms |
| 4096×4096 FP32 RMSNorm | 融合 Triton | 分步 PyTorch | 0.62821 ms / 1.67441 ms |
| [2,8,1024,64] FP16 因果注意力 | 分步 QK/mask/softmax/PV | 融合 SDPA | 2.08010 ms / 0.28194 ms |
| 8192 token KV，示例 7B 结构 | MHA FP16 | GQA FP16 | 4096 MiB / 1024 MiB |
| 同上 | GQA FP16 | GQA FP8 | 1024 MiB / 512 MiB |

这些是特定形状、硬件和软件版本下的局部结果，不是所有模型上的固定加速比。完整配置见教材和 `results/operator_results.json`、`results/kv_cache_results.json`。

### llama.cpp

| 项目 | 本机记录 |
|---|---|
| 模型 | Qwen3.5-0.8B，Q4_0 GGUF |
| 参数与模型表大小 | 752.39M / 526.50 MiB |
| 后端 | CPU，4 线程 |
| `llama-bench` pp128 | 222.76 ± 22.87 token/s |
| `llama-bench` tg32 | 18.84 ± 4.59 token/s |
| 官方量化函数 CTest | 1/1 通过 |

llama.cpp 的本机证据是 CPU 构建和真实推理，不冒充 CUDA 构建或 GPU offload 结果。

### vLLM 与前缀缓存

本机使用 vLLM 0.35.0、Qwen2.5-0.5B-Instruct、FP16、单 RTX 3070 Laptop 和 eager 模式完成真实 HTTP 请求。服务日志确认 24 个 FLASH_ATTN 层、5760 个 KV 块（约 4.22 GiB）和 368,640 个 KV token 容量。

| 请求 | 输入/输出 token | `cached_tokens` | 主机总时间 |
|---|---:|---:|---:|
| 第一次，TTFT 问题 | 343 / 16 | 0 | 1740.78 ms |
| 第二次，TPOT 问题 | 343 / 16 | 320 | 1493.56 ms |

320 个命中 token 是前缀复用的直接证据。第二轮复测也得到 320 个命中 token，Prometheus 汇总为查询 686、命中 320；该轮两次请求为 889.93/706.77 ms。两轮时间差不同，因此不作为固定加速比。首轮指标为空，默认 JSON 与首轮相同。两轮分别见 `results/vllm_service_results_run1.json` 和 `results/vllm_service_results_run2.json`，服务日志与原始 Prometheus 指标一并保存。

## 统一的实验评价口径

1. **正确性**：输出满足参考实现和任务要求；浮点比较使用有依据的容差。
2. **容量**：分别列出权重、KV、激活、Graph、workspace 和碎片。
3. **性能**：区分冷启动与稳态，报告 TTFT、TPOT、吞吐和 p95/p99。
4. **缓存**：同时记录命中 token、实际节省的 prefill、传输和驱逐。
5. **成本**：使用满足质量和 SLO 的有效 token，而非只统计原始输出。
6. **可靠性**：保存失败、取消、OOM、超时、降级和回退记录。

## 开源源码导读

| 项目 | 重点路径 | 用途 |
|---|---|---|
| [vLLM](https://github.com/vllm-project/vllm) | `vllm/v1/core/`、`vllm/v1/attention/backends/` | 块池、KV 分配、前缀和注意力后端 |
| [SGLang](https://github.com/sgl-project/sglang) | `python/sglang/srt/mem_cache/` | RadixCache、分配器与 KV 事件 |
| [llama.cpp](https://github.com/ggml-org/llama.cpp) | `src/`、`include/llama.h`、`ggml/` | 本地推理、KV、量化与后端分片 |

vLLM 的历史 PagedAttention 文档用于理解原理，但当前实现应阅读实际 backend 与 KV manager，不应把已删除的旧 kernel 当成现行代码。

## 常见误区

- 手写 Triton 不一定比成熟的简单 PyTorch kernel 快。
- 前缀缓存主要减少 prefill，不会自动降低所有 decode 成本。
- 多级缓存只有在命中总成本低于重算成本时才有收益。
- 局部 kernel 加速比不能直接当成端到端加速比。
- 权重文件大小不等于运行总显存。
- 高缓存命中率不保证低 p99，高吞吐也不保证高任务成功率。
- Qt/工作线程、普通服务器线程与硬实时执行属于不同保障层级。

## 安全与合规

- 不提交 GitHub Token、账号密码、私有模型密钥或本机凭据。
- 不提交体积庞大的模型、第三方源码副本、虚拟环境和构建缓存。
- 模型、数据集和第三方依赖分别遵守其许可证。
- 具身示例不连接真实执行器；真实系统需要独立的安全控制、限位、故障注入和回退验证。

## 后续扩展

- 增加更多 GPU、模型和长上下文对照组。
- 增加真实多租户请求轨迹与连续批/PD 分离实验。
- 增加 TP/PP/EP 的通信和并行效率测量。
- 增加多级 KV 的异步预取、失效与故障恢复实验。
- 增加端侧功耗、模型换入换出和真实任务难例评估。
