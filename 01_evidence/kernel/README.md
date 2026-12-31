# 实际行数选核与量化模型迁移

## 四次消费同一前缀 · 从专门预写到首请求建缓存

[英文论文](article.pdf) · [中文报告](kernel_zh.pdf) · [原始记录](../../results/turns/) · [审计](../../examples/turn_audit.py) · [历史成果](../../RESEARCH_LEDGER.md)

**14B AWQ 同硬件对照。** 184 道额外的 GSM8K 训练题，46 条首次请求、138 条后续复用。首条执行冷路径并保留 KV，后续使用压缩排布。总耗时比全部冷执行低 38.92%（按 14 组配对重抽样区间 30.56%–45.93%），比首冷后普通复用多用 34.85%。三者的峰值分配都是 12,302.51 MiB。压缩策略复用阶段 4,416 个末层隐藏向量和全词表分数与同批冷路径相等。普通复用有 4 个序列偏离。

![四次消费](figures/turns.svg)

各组四批按顺序执行，同一批次位置使用同一缓存命名空间，不同位置分开。共享前缀后第一个 64-token 块随题号变化，逐请求核对实际命中数。512、2048、4096、8192 组的批量为 4、4、2、1，命中长度依次为 256、1728、3840、7936。各题独立提问，共用固定背景，未模拟累积对话。184 个目标排除上一批 104 个目标和更早几轮目标。首次搜索另计 4.67 秒。

$$
T(q)=T_1^{\rm cold}+\sum_{i=2}^{q}T_i^{\rm reuse}.
$$

![累计开销](figures/lengthturn.svg)

### 包含排队的 HTTP 测试

只使用长度 512 和 2048 的 160 条目标，分两块各 80 条。按公开到达间隔的十分之一启动本机 HTTP 线程，按原序等齐四条后执行。每块六个方法以固定随机顺序执行，再按逆序复测。每种方法四轮，每轮含 5 组，每组四批，每批四请求。每个前缀在预写组单独写入一次。首冷组直接用首请求写入。共 1,920 次客户端调用，仍是 160 道题。计入预写、排队、生成和传输，未采集逐步张量，排除启动和 4.70 秒探针搜索。

![六种策略对照](figures/clientturn.svg)

相对全冷，首冷后压缩的平均轮内 P95 从 51.589 秒降至 35.821 秒，降低 30.56%。相对预写后压缩降低 13.34%，相对首冷后普通复用高 44.32%。短组全冷分流为 35.977 秒，差距很小。四轮不能证明稳定的生产收益，未证明显存和速度同时优于普通复用。

**只改变写入方式也会产生新偏离。** 预写普通热 7/160，首冷后普通热 3/160。排除涉及首次请求的 3 个偏离，双方真正复用的 120 条中，math-2259 和 math-5318 都偏离，math-3611 和 math-5889 恢复，但 math-277 在第二次请求的首个词元新增偏离。两种压缩策略均为零。保留逐题对照，不能把净减少 4 条理解成只修复、不引入新偏离。

### 复现本轮

固定上轮环境，使用同一 14B 权重及上一阶段输入生成脚本。运行前准备下文的输入和 tokenizer 目录。先生成 slot-input.gz 所需的历史文件，构建本轮输入时会核对历史目标。以下复测输出写入 build 内独立目录。

~~~bash
export OMP_NUM_THREADS=2 HF_HUB_OFFLINE=1
python examples/turn_inputs.py "$TOKENIZER_ROOT"
mkdir -p build/turn-replication
for op in turns service; do
  KV_ROWS=$op python examples/lt_awq.py "$M14" build/turn-input.gz "build/turn-replication/$op.json" 0
done
# 下方命令核验仓库记录
python examples/turn_audit.py
python -m unittest discover -s tests -p test_turns.py
python tools/lt_report.py
~~~

以下为前一阶段的一次性请求结果，两轮题目和组构成不同，不直接相减估计重复使用的效果。

## 追加验证 · 104 道新题、行容量下界与一次性请求

[英文论文](article.pdf) · [中文报告](kernel_zh.pdf) · [原始数据](../../results/slots/) · [计算与核验](../../examples/slot_audit.py)

**同代第三张 RTX 3090，14B AWQ**。GSM8K 训练集排除 online、dec、state 和 rank 目标及 rank 背景池。104 题共 35 批，各生成 32 个 ID。普通热偏离 5 条，两种恢复均为 0，末层隐藏和词表分数均有 3,328 个位置相等。压缩排布比完整恢复少用 49.37% 生成时间，比普通热仍多用 68.76% 和 204.09 MiB 峰值分配。计时包含观测复制，搜索另需 5.63 秒。

![新题对照](figures/heldout.svg)

令 $s_c(m)$ 为高度 $m$ 的可用响应类行数，$d_c$ 为所需行数。若每次调用遵循同一测得的响应表，每行最多使用一次，则任何多次调用都必须满足

$$
\rho_c=\max_m\frac{s_c(m)}m,\qquad \sum_i m_i\ge\max_{c:d_c>0}\left\lceil d_c/\rho_c\right\rceil.
$$

先检查 16 的倍数，再以独立探针逐个扫描 1 到 2048 的全部高度。首层和第 48 层的四种投影各存在需求 128、最大占比 1/16 的响应类。4 条长度 512、命中 256 的请求，1024 个有效行最少仍需合计 2048 行。更大高度不可能降低总和。对任意尚未满足的类别，最优解中总有一次调用能供应它，且可先执行该调用。扣除该次供应量后递归求最优剩余量。动态规划也找到两次 1024 行的容量解。该结论只适用于给定权重、内核和实测摘要表，不是所有实现的时间下界。没有执行两次拆分计时。

![行容量下界](figures/capacitygrid.svg)

**服务实验**复用上述四请求批的 84 条目标，按 Azure 到达时间的十分之一在本机 HTTP 发送，固定分组、每阶段各方法两轮反序复测，峰值重叠 80。每组缓存只写一次、使用一次。12 轮共 1008 次请求，不能重复计入独立样本。若后缀四种投影都需要完整高度，直接冷执行，否则走压缩排布。分流相对本阶段始终压缩的 P95 降低 9.55%，相对全部冷执行仍高 28.23%。本结果不支持在一次性请求上默认建立缓存。多次消费同一前缀仍需单独验证。

![分流与冷路径](figures/bypass.svg)

### 复现本轮

驱动 580.196.07，其余环境见[环境记录](../../results/slots/environment.json)。按下文准备上游语料、旧输入和权重。先运行 lt_inputs.py 重建 rank 题号。目录令牌化文件与上一轮一致。新数据保存到独立位置。

~~~bash
export OMP_NUM_THREADS=2 HF_HUB_OFFLINE=1
python examples/slot_inputs.py "$TOKENIZER_ROOT"
mkdir -p build/slot-replication
for op in fresh clients; do
  KV_ROWS=$op python examples/lt_awq.py "$M14" build/slot-input.gz "build/slot-replication/$op.json" 0
done
python examples/slot_sweep.py "$M14" build/slot-replication/sweep.json
# 核验已发布数据
python examples/slot_audit.py
python -m unittest discover -s tests -p test_slots.py
python tools/lt_report.py
~~~

下文为上轮 96 条历史回放及方法定义。

## 2026 年 12 月 31 日复查 · 用更小的矩阵恢复行位置

[英文论文](article.pdf) · [中文 PDF](kernel_zh.pdf) · [分组测量](measurements.md) · [原始记录](../../results/placement/) · [审计](../../examples/row_audit.py)

在第二张 RTX 3090 上，14B AWQ 的 96 条冷输出和普通热输出分别复现了各自历史结果。新方案将生成阶段的相对耗时从同轮普通热的 3.02 倍降到 1.67 倍。与完整行恢复相比减少 44.86%（按批配对重抽样区间 35.96% 至 52.60%），峰值分配减少 546 MiB。与普通热相比仍多用 66.51% 生成时间和 204.09 MiB。计入一次缓存写入后，相对两个基线分别为 −26.06%、+27.70%。首次搜索约 5.46 秒另计，不含在线排队。

![压缩行排布](figures/placement.svg)

### 为什么可以少补一些行

令冷位置为 $r=iL+h+t$。相同探针向量放到所有行，按每行输出的 FP16 位模式加权求和生成摘要。对每种摘要 $c$，需要放置的行数为 $d_c$，候选高度 $m$ 的可用行数为 $s_c(m)$。无重复分配的充要条件为

$$
\forall c,\quad d_c \le s_c(m).
$$

必要性来自每类槽位数量，充分性来自同类依次取出、不同类别互不重叠。结论仅保证摘要分配可行。摘要可能碰撞，且输出关系可能依赖输入。因此在首层用另一组稠密随机输入逐元素复核，再将通过的分配应用到相应投影的全部层。找不到较小可用高度时恢复原行位置。写入与读取分别搜索，额外测试 64 行的整数倍。完整输出比较覆盖末层隐藏向量、全词表分数和每个生成 ID，不能推出未测输入也相等。

![按长度比较](figures/rowlength.svg)

### 反例与消融

- 固定完整高度并只改变放置位置。六个历史诊断批共 24 条，统一尾补偏离 4 条，原行号循环移一位偏离 2 条，原位置为 0。只取前 512 通道的探针在 16 个组合上全部回退完整高度。相同候选高度、相同六批，覆盖全部通道后 16 个组合中有 8 个能缩小。生成耗时从 16.688 秒降至 10.879 秒，两者均为 0/24 偏离。两次运行分开执行，耗时差仅作描述。
- 在三个后缀形状、四种首层投影上切换 Marlin 的 FP32 规约选项，保持原子加法关闭。12 个冷输出都发生数值变化。每种设置内部重复冷调用相等，直接紧凑执行 12 组均有差异，压缩排布 12 组均与各自冷输出相等。未追踪硬件指令的加法顺序。
- 32B 仅回放含 math-4677 的一个四请求批。第 18 步冷选择 1191，普通热、集中补行和循环移一行选择 1156。原位置与压缩排布均恢复 128 个位置的隐藏向量和分数。本例后缀仍需完整高度，压缩排布 13.112 秒，原位置 13.125 秒，普通热 9.748 秒。实际参数卸载约 3.06 GiB，上轮约 2.05 GiB，不跨轮比较绝对时间。

![位置消融](figures/positions.svg)
![规约与32B反例](figures/transfer.svg)

### 独立复现

Linux，驱动 595.112.07，PyTorch 2.13.0+cu130，vLLM 0.28.0。用下方相同的历史输入及权重。完整的候选列表、槽位、拒绝原因和实测模型版本见各 JSON。pilot 和 coarse 复用全组中的六批，case 来自历史 32B 批次 23，均不新增独立题目。重复硬件属于同一代。

~~~bash
export OMP_NUM_THREADS=2 HF_HUB_OFFLINE=1
O=build/row-replication
mkdir -p "$O"
KV_CHANNELS=512 KV_ROWS=pilot python examples/lt_awq.py "$M14" build/state-q05.gz "$O/pilot.json" 0
KV_GRID=coarse KV_ROWS=pilot python examples/lt_awq.py "$M14" build/state-q05.gz "$O/coarse.json" 0
KV_ROWS=all python examples/lt_awq.py "$M14" build/state-q05.gz "$O/all.json" 0
KV_ROWS=case python examples/lt_awq.py "$M32" build/state-q05.gz "$O/case.json" 3
python examples/row_reduce.py "$M14" "$O/all.json" "$O/reduce.json"
# 以下核验已发布记录，复现输出另存
python examples/row_audit.py
python -m unittest discover -s tests -p test_placement.py
python tools/lt_report.py
~~~

## 上轮结果与基础实验

[英文论文](article.pdf) · [中文 PDF](kernel_zh.pdf) · [分组结果](measurements.md) · [全量原始数据](../../results/kernel/) · [历史成果归并](../../RESEARCH_LEDGER.md) · [审计代码](../../examples/lt_audit.py)

**7B 的主要收益是降低保持冷参考的额外开销。** 同轮 30 个批次，生成阶段比补行快 10.51%，比普通热复用慢 1.16%。峰值分配比补行少 60.75 MiB，与普通热持平。尚未证明能同时加速、节省显存并维持冷输出。原始参数、模型及精度固定，每次贪心生成 32 步。整条 ID 序列任意一处不同计一次偏离，不评价回答的正确性。

![实际行数选核与补行的分组对照](figures/overview.svg)

## 证据划分与去重

1. 回放 [957b51b](../state/README.md) 的两组目标，每组每模型 96 条。前一组仅重跑选核，后一组随机顺序执行普通热、补行与选核。相对各自默认同批冷参考，历史 8 条及另组 13 条偏离全部消失。六个历史故障批和后一组全部批另启进程复核，9,984 个位置末层隐藏向量及完整词表分数在所测精度下相等。无新增独立目标。
2. GSM8K 训练集另抽 716 个新题号，排除 online、dec 和 state 对应目标，三个模型复用这些题号。前 476 题用于校准，最后 240 题留出，每模型各 60 个留出批次。720 个模型与目标组合中，普通热偏离 35 条，选核偏离 0 条。共同背景与重复模型降低独立性。只测试 512、2048 两种长度，不能外推到 8K。
3. 并发回放复用第二组三域数据的 84 条四人批请求。14B 和 32B AWQ 使用同一组三域目标。14B 定位集刻意包含失败案例，各轮均不得叠加为新增样本。

## 算法、理论与失效条件

[内核搜索](../../examples/lt_rows.py)对每种曾需补行的形状取实际行数候选，并检查由冷形状迁移的算法。在首、中、末层使用同权重和稠密随机输入，要求全部实际行逐元素满足

$$
F_{j}(X_{1:n},W_\ell,b_\ell)=F_{\mathrm{native}}(X,W_\ell,b_\ell)_{1:n}.
$$

按启发式顺序取首个通过者，作用于缓存写入和后缀执行。34 个形状与投影组合均有候选。仅作用于所测单流 FP16 连续布局。未通过时 bare 保留原算子，hybrid 尝试补行，均需重新验证。固定工作区组统一保留 8 MiB。独立监测与 HTTP 版本按本次串行投影的最大需求分配，调用后释放引用，搜索本身仍用 8 MiB。单独报告分配峰值，未测整机驻留下降或 KV 页池收缩。硬件、驱动、权重、后端、对齐、批次或流发生变化时须重新筛选。

令 $\Delta z=z_c-z_r$，$a$ 为复用胜者，$D=\max_j\Delta z_j-\Delta z_a$，$\gamma$ 为复用前两名分差。对共同历史直至首次分歧，定义批次分数

$$
S_b=\max_{i,t}\{\|\Delta h\|_\infty,\|\Delta z\|_\infty,D\},\quad q=\max_{b\le119} S_b.
$$

若 $S_b\le q$ 且 $\gamma>q$，冷胜者不变，因为每个竞争者对胜者的相对增益至多为 $D$。若 $q=0$ 且满足该分数事件，完整分数相等，确定性并列处理相同即可归纳保持全序列。冻结算法后，在批次可交换假设下，120 个批次中每个批次成为唯一严格最大值的概率相同且事件互斥，故下一批严格超界的边际概率不超过 $1/120$。这个界平均了校准集随机性，不提供给定请求的确定性上界。离线统计必须计算冷参考，未将严格门控与重算计入选核实测。

| 模型 | 留出热偏离 | 选核偏离 | 校准上限 | 超界批 | 严格门控拒绝批 |
|---|---:|---:|---:|---:|---:|
| Qwen 7B | 10 | 0 | 0.0 | 0 | 6 |
| Qwen 0.5B | 12 | 0 | 0.0 | 0 | 22 |
| Smol 135M | 13 | 0 | 0.0 | 0 | 19 |

每模型 60 批中即使观测到零失败，在独立同分布二项假设下，单侧 95% 上限仍为 $1-0.05^{1/60}=4.87\%$。不能据此宣布未来风险为零。

## 并发客户端

本机 HTTP，每轮 84 个线程按 Azure 会话到达时间的十分之一发送，服务端按原序等齐四条后执行，包含写入、排队和回包。提示内容由数学、阅读和代码片段构成。初测顺序为热、补、选、选、补、热。下表为两轮各自 P95 的均值（ms）。另对三个模型分别追加 12 对，每种先后顺序六次，末列为变化百分数、配对重抽样 95% 区间下限与上限。仅反映该次串行服务队列，不能替代生产连续批处理。

| 模型 | 普通热 | 补行 | 选核 | P95 变化 | 追加复测 (%) |
|---|---:|---:|---:|---:|---|
| Qwen 7B | 29324 | 31426 | 29917 | 2.02% | [1.93, 1.38, 2.7] |
| Qwen 0.5B | 4828 | 5394 | 5383 | 11.48% | [0.69, -1.15, 2.35] |
| Smol 135M | 1745 | 1525 | 1509 | -13.48% | [-0.1, -4.74, 5.23] |

![并发复测](figures/repeat.svg)

## 量化迁移与反例

同一 RTX 3090 的 vLLM 0.28.0 auto_awq 采用前阶段形状筛选，首层 32 行哨兵，沿全部层应用。这里没有将 FP16 专用内核用于压缩权重。14B 普通热与双阶段均为 4/96 且错误题号相同。32B 分别为 1/96 与 1/96。32B 请求卸载 2 GiB，运行时记录约 2.05 GiB，不能与全驻留延迟直接排名。两模型均开启逐步张量观测，冷、热、补行组计入 GPU 克隆，后续 CPU 诊断单列在计时外。[权重来源与散列](../../results/kernel/weights.json)来自 ModelScope 的 Qwen 官方目录。

![五条首次分歧](figures/cases.svg)

32B 的 math-4677 在第 18 步热分数并列，冷路径选择 1191，热路径与双阶段均选择 1156。两种量化配置共五个反例，三个具有严格正间隔，故单靠并列检查会漏检。

14B 选择四个失败批及两个控制批。48 层全部四种投影恢复完整高度，集中尾补仍偏离 4 条，按原行位置放置仍偏离 0 条，分母均为 24。冷路径重新运行，普通热对照取自先前同批。不能将此目的抽样结果解释为总体发生率。

![前两层逐请求追踪](figures/trace.svg)

在 19 处张量边界重新监测前两层，24 条冷、热首词均复现各自原始 ID。写入时去掉额外占位词，14 条最早在首层 QKV 出现差异，2 条在首层输出投影，8 条未观察到差异。读取时 18 条最早在首层 QKV，4 条在注意力输出进入线性投影之前，2 条未观察到差异。检查覆盖每条请求的全部可比行。差异未必在末行，也不能据此证明某个算子单独导致后续偏离。每个边界的三元组依次记录不同元素数、最大绝对差和末行不同元素数。


**扩展到全部 96 条后**，同轮普通热、集中补行、按原行位置恢复分别偏离 4、4、0 条。按行恢复在全部 3,072 个位置的末层隐藏状态和全词表分数均相等。生成时间分别为 25.015、76.242、76.561 秒。按行恢复比集中补行多 0.42%，比普通热多 206.07%，分配峰值比普通热多 750.09 MiB。说明同样的矩阵高度下数据放置方式会影响兼容性。尚未确定内部规约机制。其余 72 条此前已在原基线测过，属于回归检查。32B 尚未进行原行位置干预。

首次六批试验因冷对照错误进入补行分支而中止，没有产生可用记录。修正后要求冷对照不替换任何投影，重新采集全部六批，并对 30 批扩展复测做相同校验。


![14B 全组验证](figures/wide.svg)

## 相关工作和比较范围

[Goyo](https://arxiv.org/abs/2612.41668) 固定规约顺序以获得跨批次一致性。[Certunda](https://arxiv.org/abs/2612.12468) 研究跨实现的舍入认证。本研究要保留指定历史冷参考，用有限探针筛选库算法。未运行两项论文的官方系统，无法主张超过它们。既有 vLLM 批次不变模式的对照见[上一阶段](../state/README.md)。

## 复现步骤

先按[数据说明](../state/README.md)生成历史输入和冷对照，固定仓库版本及原始题目。CUDA 13，Linux，单 GPU。Qwen 7B 使用 RTX 3090 与 vLLM 0.28.0，Qwen 0.5B 和 SmolLM2 135M 使用 RTX 3070 Laptop 与 vLLM 0.30.0。长序列三域实验中批量随长度取 4、4、2、1，最长 8192，Smol 为 8128。固定 64-token 页，FP16 为 144 页，AWQ 为 134 页。只在隔离进程运行。以下先写复现实验目录，避免改写原记录。

~~~bash
python examples/lt_inputs.py "$TOKENIZER_ROOT"
export OMP_NUM_THREADS=2 HF_HUB_OFFLINE=1
O=build/replication
mkdir -p "$O"
# K 为 7b、q05 或 smol，M 为相应的模型目录
T=q05
if [ "$K" = smol ]; then T=smol; fi
I="build/dec-$T.gz,build/state-$T.gz"
A="results/state/$K-std.json"
python examples/lt_run.py "$M" "$I" "$O/$K.json" "$A"
for op in verify http; do
  KV_RUN=$op python examples/lt_run.py "$M" "$I" "$O/$K-$op.json" "$A"
done
KV_RUN=rank python examples/lt_run.py "$M" "build/lt-$T.gz" "$O/$K-rank.json" "$A"
KV_PAIRS=1 KV_RUN=http python examples/lt_run.py "$M" "$I" "$O/$K-pairs.json" "$A"
python examples/lt_awq.py "$M14" build/state-q05.gz "$O/awq14.json" 0
python examples/lt_awq.py "$M32" build/state-q05.gz "$O/awq32.json" 2
KV_LANES=1 python examples/lt_awq.py "$M14" build/state-q05.gz "$O/lane.json" 0
KV_LANES=all python examples/lt_awq.py "$M14" build/state-q05.gz "$O/wide.json" 0
python examples/lt_trace.py "$M14" build/state-q05.gz "$O/trace14.json"
# 以下仅核验仓库记录。复现输出在独立副本中替换同名原始记录后再重算。
python examples/lt_audit.py
python -m unittest discover -s tests -p test_lt.py
python tools/lt_report.py
~~~

[执行脚本](../../examples/lt_run.py)中 lt 和 padrows 分别为安装的投影替换数量与计划补行总数，不是 GPU 指令计数。verify、rank 的 paths 为隐藏无穷范数差、分数无穷范数差、最大不利漂移、复用间隔。AWQ 的 path 为隐藏二范数差、隐藏无穷范数差、间隔、最大不利漂移、分数无穷范数差。所有时长原始单位为毫秒。
