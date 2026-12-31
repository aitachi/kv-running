# 方向性认证与在线满宽拼批

[结果汇总](summary.json) · [版本与校验值](environment.json) · [论文一](../../01_evidence/kernel/article.pdf) · [论文二](../../02_selective/article.pdf)

## 一、检测假设

Qwen2.5-0.5B-Instruct 与 SmolLM2-135M-Instruct 共用既有 GSM8K 题号。各自取 A、B 前 14 组，用 A 校准，B 测试。每套 184 题，138 条复用。每个前缀组有四批，第一次建缓存，其余使用不同后缀。输入 512、2048、4096、8192 词元，Smol 最长 8128。长上下文由数学题拼接，不能代表自然长文。另在 Qwen 的 B 后 14 组上冻结 A 的参数，比较全局和逐位置阈值。B 后半组使用已核验的历史冷标签，重新运行普通热复用和两种策略。未新增独立数学题。每组各策略乱序，计时覆盖首次调用、分数读取、判断和冷重试。计时不含模型加载、校准和一次性的输出头扫描。配对区间按前缀组重抽 5000 次，仅描述单次会话。

[Du 等](https://arxiv.org/abs/2609.26621) 讨论精度变化与候选方向。这里固定精度，考察前缀复用。令热路径前三名为 a、b、c。g 与 u 分别为第一名相对第二、第三名的分差。d 为前两名输出权重行之差的二范数。B 为最大权重行范数的数值估计。在线只读当前热分数与权重行，缓冲 32 步后决策。

- **条件界**。R 限制同历史步的隐藏状态二范数差，E 限制实际候选分差变化相对线性投影的残差，T 限制两倍全词表最大分数误差。若各步前提成立且 g > dR + E、u > T，冷路径在每个共同历史步仍选择 a。证明见论文。浮点实现没有向外舍入，校准最大值也不能保证未来成立。该控制在两模型上均拒绝全部测试批次。
- **经验规则**。取 min(g/max(d,1e-12), u/(2B))，阈值为校准首次分歧处的最大分数，没有分歧则为零。完整路径实跑，去掉尾部的双候选版本只在日志上消融。条件界与经验规则不要混用。对固定规则和可交换组，漏掉下一组任何偏离的边际概率至多为 1/(n+1)，还要求回退不会改变被检测草稿。分层固定采样并未证明可交换性，恢复引入的新错误也不在此界内。
- **分位置消融**。按缓存命中长度和行号分别校准。新请求从未参与拟合，无分歧的层次保留并列触发。此次流程明确分开自适应检测和恢复正确性。
- **14B 诊断**。[已记录的 14B AWQ 路径](../guard/diag.json) 与 CPU 读取的实际 FP16 输出头行对应。取冷赢家与热赢家方向。冷赢家未必是热路径第二名。此结果依赖冷标签，仅用于解释阈值迁移，未重新测量该模型服务性能。

## 二、调度假设

对比 [LLM-42](https://arxiv.org/abs/2601.17768) 的验证回退思路、[BlockLock](https://arxiv.org/abs/2611.06977) 的固定形状和 [Park 等](https://arxiv.org/abs/2612.31105) 对填充槽位的利用。本实现把已完成的不同请求的重试合并，不复刻上述系统。直接同卡强基线为 [vLLM 批次不变模式](https://docs.vllm.ai/en/stable/features/batch_invariance/)。它有自己的冷参考，另与默认冷输出比较。

- 从相同 SQuAD 1.1 排列中取第 81 至 120 段合格文本，160 个题号排除前两套 320 题。两种分词器各自组装，Smol 无段落截断。256 词元前缀，64 后缀，贪心生成 32 步。每块 80 个真实回环 HTTP 客户端，按 Azure 轨迹前 80 项除以 10 发起。固定四人一组，按请求序号入场。非生产连续批处理。
- p0 为立即补齐，p5、p20、p50、p300、p700 为毫秒等待目标。先返回所有未报警行，其他行按顺序排队。满四行、到期或无后续草稿时冷重试，不足四行时复制已到达的首个选中输入并用不同缓存命名空间。a50 和 a700 从剩余预算扣除最近四批最大草稿用时的 1.15 倍，避免启动可能超时的新草稿。不可抢占的执行和软件开销仍可引发超时。
- 每轮 P95 为第 76 个有序请求延迟，P99 为第 80 个，先按轮计算再平均。等待从草稿就绪至重试启动。超时按实际等待严格大于预算计，零预算的非零时间仅表示调度开销。重试调用、超时行和选中行均按 80 人单轮平均。偏离按唯一题号计。峰值为每轮各次调用的 PyTorch 分配峰值之最大值再跨轮平均，未计整卡总占用。
- 标准池 134 页，短池 78 页，同为最大 384 词元。配置独立启动，无法排除进程和负载波动。每块标准池主对照打乱顺序后反向重复，其余只有一次。Smol 使用与 Qwen 一致的 1/64 服务阈值，不使用其数学题阈值。原始输出、选择、每轮时间与峰值均归档。

## 复现实验

先按 [前轮说明](../guard/README.md) 准备数据、模型及环境。在仓库独立副本执行以下命令。GPU 过程会覆盖同名文件。CPU 汇总可直接从已归档记录生成。

```bash
export OMP_NUM_THREADS=2
python examples/guard_cohort.py "$ROOT"
python examples/guard_inputs.py "$ROOT" trial
Q="$ROOT/Qwen2.5-0.5B-Instruct"
S="$ROOT/SmolLM2-135M-Instruct"
R=results/dispatch
KV_ROWS=guarddirection python examples/lt_awq.py "$Q" build/guard-dir-wide.gz "$R/dir-q.json" 0
KV_ROWS=guarddirection python examples/lt_awq.py "$S" build/guard-dir-small.gz "$R/dir-s.json" 0
KV_ROWS=guarddirection DIR_FROZEN="$R/dir-q.json" python examples/lt_awq.py "$Q" build/guard-fresh-wide.gz "$R/tail.json" 0
KV_ROWS=guarddirection DIR_FROZEN="$R/dir-q.json" python examples/lt_awq.py "$Q" build/guard-trial-wide.gz "$R/trial.json" 0
python examples/guard_head14.py "$ROOT/Qwen2.5-14B-Instruct-AWQ" results/guard/diag.json > "$R/head14.json"
run_queue(){
  KV_ROWS=guardshort DISPATCH_POOL="$4" DISPATCH_REVERSE="$5" DISPATCH_ARMS="$6" python examples/lt_awq.py "$1" "build/guard-$2.gz" "$R/$3.json" "$7"
}
run_queue "$Q" next queue 134 1 cold,native,early,p0,p5,p20,p50,p300,p700 0
run_queue "$Q" next bi 134 0 cold,native bi
run_queue "$Q" next short 78 0 cold,native,early,p0,p700 0
run_queue "$S" next-smol smol 134 0 cold,native,early,p0,p700 0
run_queue "$Q" next reserve 78 0 cold,native,p50,a50,p700,a700 0
python -m examples.guard_dispatch
python -m unittest discover -s tests
```

## 原始文件

[主队列](queue.json) · [批次不变基线](bi.json) · [短池](short.json) · [时间预留](reserve.json) · [Smol](smol.json) · [Qwen 方向记录](dir-q.json) · [Smol 方向记录](dir-s.json) · [分位置复验](tail.json) · [14B 输出头诊断](head14.json)


## 追加检验

B 后半段按位置决策漏掉 math-5749。保留该失败记录，再从候选题中排除 A 和 B，以种子 349155 重排，选前 184 个合格目标，组成 C 组。允许背景内容重叠。固定混合阈值为位置阈值与两倍全局阈值之和除以三，系数在查看 B 之后确定。C 组整批执行全冷、普通复用、原始分差、全局方向、位置方向和混合方向。题号与 A、B 不交叉，未验证与模型预训练语料互斥。仅 Qwen 0.5B 执行 C 组，Smol 的并行输入仅归档。

[新题输入元数据](trial-wide.json) · [C 组原始记录](trial.json)

新增 C 组 184 道数学题。普通复用偏离 9 条，原始分差和全局方向规则均重算 33/42 批并全部恢复。按位置设阈值仍偏离 2 条，混合阈值仍偏离 1 条，发生在 8192 词元的 math-376。

## 7B AWQ 扩展实验

在同一张 RTX 3070 Laptop 上执行，沿用上面的 ROOT、R 和 run_queue 函数。先复现原始输入与 queue7，再进行位置干预。完整运行会覆盖同名输出，请使用独立副本。模型分片与输入校验值见 [environment.json](environment.json)。

```bash
M="$ROOT/Qwen2.5-7B-Instruct-AWQ"
python examples/guard_qa.py "$ROOT" fresh hold
python -c "from examples.guard_cohort import reduce_width;reduce_width()"
run_queue "$M" next queue7 78 0 cold,native,p0,p700,a700 0
run_queue "$M" next full7 134 0 cold,native,p700,a700 0
DISPATCH_BLOCKS=1 run_queue "$M" next bi7 78 0 cold,native bi
KV_ROWS=guardshort DISPATCH_POOL=78 DISPATCH_REVERSE=0 POSITION_TRACE="$R/queue7.json" python examples/lt_awq.py "$M" build/guard-next.gz "$R/geometry7.json" 0
run_queue "$M" next lane7 78 0 cold,native,early,p700,l700,p2500,l2500 0
KV_ROWS=guarddirection DIR_REDUCED=1 python examples/lt_awq.py "$M" build/guard-dir-reduced.gz "$R/dir7.json" 0
run_queue "$M" hold hold7 78 0 cold,native,p700,l700,l2500 0
DISPATCH_LIMIT=0.03125 run_queue "$M" hold post7 78 0 cold,native,early,p2500,l2500 0
python -m examples.guard_scale
python -m unittest discover -s tests
```

- [长序列子集](reduced.json) 与 [逐步诊断](dir7.json) 取已有数学题的前若干行。原全宽任务在显存余量约 30 MiB 时长时间无进展，主动中止，[残留记录](dir-7.json) 不进入统计。缩小批宽和单次调度预算同时改变了数值条件，不能与小模型作单因素比较。
- [首轮](queue7.json) 与 [大池](full7.json) 的上下文上限同为 384。仅改变预留块数，峰值记录为框架分配量。两组均检出 2 条并留下 1 条。每个客户端回放使用 320 词元提示，固定生成 32 步。单个策略访问每块一次，报告两块各自 P95 的平均值。回环 HTTP 使用真实并发客户端，服务端按预定四行分组，时序来自压缩轨迹。没有生产流量、线上 SLA 或开放式连续拼批的验证。
- [位置干预](geometry7.json) 对 7 条报警逐一做 4 种循环移位和 1 种重复填充，共 35 次独立调用。编号 11 移到 0、1、2 号槽位后偏离，39 移到 2 号后偏离。28 次配对比较未观察到同槽位更换同伴带来的额外变化。样本经过筛选，不能外推槽位敏感率或锁定具体 CUDA 算子。
- [调度消融](lane7.json) 的 p 为紧凑放置后补足四行，l 为各槽位独立先进先出，数字是软等待目标（毫秒）。[留出集](hold.json) 来自随后 40 个合格段落，按问题 ID 排重。[新题结果](hold7.json) 与原组分开报告，禁止把访问次数当样本量。批次不变模式 [bi7](bi7.json) 仅首块 80 题，首访含编译影响。比较时区分模式内部冷路径和默认冷路径。
- [复算结果](scale.json) 核对题号、到达时间、缓存命中、草稿、重算、响应位置和最终 ID。position 中记录零起始下标。针对相同题目的重复测量不独立。

**事后探索**　看到第 87 号漏检后，将阈值提高到 1/32，再跑同一批新题。普通复用 P95 13.232 秒、偏离 1 条；整批早停 P95 18.814 秒、偏离 0 条；紧凑 2500 ms P95 17.398 秒、偏离 2 条；原位 2500 ms P95 18.696 秒、偏离 0 条。这组结果不能代替独立盲测。

[事后复测](post7.json) · [第一篇逐步消融与界的推导](../../01_evidence/kernel/article.pdf)

## 后续复核 · 固定阈值和首警停止

沿用上面的模型、环境和 run_queue。先生成相同的 reduced 输入及 dir7 参考。新问题选择种子 14433 打乱后下标 160 至 199 的合格段落。服务端到达和分组不变。first_alarm 中 33 表示未报警。单调规则使用固定草稿检测，不提供实测服务时间。第一篇计时按四轮前缀组配对，第二篇分别取两块的 P95 再平均。

~~~bash
python examples/guard_qa.py "$ROOT" fresh audit
DISPATCH_LIMIT=0.03125 run_queue "$M" audit audit7 78 0 cold,native,early,p2500,l2500 0
KV_ROWS=guarddirection DIR_REDUCED=1 DIR_STOP=1 python examples/lt_awq.py "$M" build/guard-dir-reduced.gz "$R/stop7.json" 0
python -m examples.guard_followup
python -m unittest discover -s tests
~~~

[首警停止](stop7.json) · [新题元数据](audit.json) · [客户端回放](audit7.json) · [逐组结果](frontier20.json)

## 分量、算子及跨模型队列复验

同一张 RTX 3070 Laptop，vLLM 0.30.0，PyTorch / CUDA 版本和原始文件摘要在 [环境记录](environment.json)。按 97cd106 的方法生成 trial-wide、dir-wide、audit 后，沿用前述 ROOT、Q、S、R 和 run_queue。先在 C 组检查 K/V 和算子，再补齐缺少的四个双算子组合。B 组使用归档问题的子集。两组不是本轮新采集的数据。以下命令在独立副本执行，避免覆盖归档。

~~~bash
python -c 'from examples.guard_cohort import convert;from pathlib import Path;import sys;convert(Path(sys.argv[1]),"audit")' "$ROOT"
python -c 'from pathlib import Path;import gzip,json;d=json.loads(gzip.decompress(Path("build/guard-dir-wide.gz").read_bytes()))[56:];Path("build/guard-verify21.gz").write_bytes(gzip.compress(json.dumps(d).encode(),mtime=0))'
KV_ROWS=guardcomponent python examples/lt_awq.py "$Q" build/guard-trial-wide.gz "$R/components.json" 0
KV_ROWS=guardcomponent COMPONENT_OP=1 python examples/lt_awq.py "$Q" build/guard-trial-wide.gz "$R/operators21.json" 0
KV_ROWS=guardcomponent COMPONENT_OP=2 python examples/lt_awq.py "$Q" build/guard-trial-wide.gz "$R/pairs21.json" 0
KV_ROWS=guardcomponent COMPONENT_OP=2 python examples/lt_awq.py "$Q" build/guard-verify21.gz "$R/verify21.json" 0
arms=cold,native,early,p700,l700
DISPATCH_LIMIT=0.015625 run_queue "$Q" audit q64 78 1 "$arms" 0
DISPATCH_LIMIT=0.03125 run_queue "$S" audit-smol s32b 134 1 "$arms" 0
DISPATCH_LIMIT=0.015625 run_queue "$S" audit-smol s64b 134 1 "$arms" 0
DISPATCH_LIMIT=0.03125 run_queue "$Q" audit q32 78 1 "$arms" 0
DISPATCH_PROTECT=1 DISPATCH_LIMIT=0.03125 run_queue "$S" audit-smol protect21 78 1 "$arms" 0
DISPATCH_PROTECT=1 DISPATCH_LIMIT=0.03125 run_queue "$S" audit-smol wide21 134 1 "$arms" 0
python -m examples.guard_ablation21
python -m unittest discover -s tests
~~~

**失败复核**　SmolLM2、78 页、1/32、关闭保护，其他参数同 protect21。首次运行及带详细断言的重试均只完成三次访问，见 [首次记录](s32.json)、[重试](scheck.json)、[报错](fail21.txt)。后者观测到预期 256 个命中变为 0/128/128/128。原始 HTTP 处理在调度抛错后可能等待 360 秒，已加入中止通知和服务线程清理。保护规则在同一前缀组相邻草稿之间最多允许插入一次重算。不同进程的延迟会受到负载波动影响。失败组不计入 9600 次完整 HTTP 请求。

**口径**　每一档服务配置为两块 80 个客户端、5 个策略、正反顺序各一次。复用 120 行，每组使用相同 160 个题号。Smol 重新分词，无文段截断。固定槽位与紧凑排布的选择集合相同。延迟采用四次访问各自客户端 P95 的均值。原始运行没有额外题目。第一篇的时长仅计 42 次后缀生成调用，不含已建立的前缀。通过实际执行次数检查干预钩子，逐项核对普通及冷输出、命中长度与历史结果。

[分量](components.json) · [算子](operators21.json) · [双算子](pairs21.json) · [B 组复验](verify21.json) · [保护组](protect21.json) · [大池控制](wide21.json) · [全部汇总](ablation21.json)

## 7B 迁移与新题服务

使用前述 ROOT、Q、S、M（7B AWQ）、R 和 run_queue 定义。先准备 guard-dir-reduced.gz。7B 以原 B 组为参考，先建缓存再随机执行六个干预。8192 输入恢复最后一个预填充块的布局。服务取打乱后下标 200 至 239 的合格文段。固定 1/64、保护前缀和 78 页。每块顺序随机后反向再测。

~~~bash
KV_ROWS=guardcomponent DIR_REDUCED=1 COMPONENT_OP=3 python examples/lt_awq.py "$M" build/guard-dir-reduced.gz "$R/od7.json" 0
python examples/guard_qa.py "$ROOT" fresh serve22
python -c 'from examples.guard_cohort import convert;from pathlib import Path;import sys;convert(Path(sys.argv[1]),"serve22")' "$ROOT"
arms=cold,native,early,p700,l700,down,od,total
DISPATCH_LIMIT=0.015625 DISPATCH_PROTECT=1 run_queue "$Q" serve22 serve22-q 78 1 "$arms" 0
DISPATCH_LIMIT=0.015625 DISPATCH_PROTECT=1 run_queue "$S" serve22-smol serve22-s 78 1 "$arms" 0
python -m examples.guard_transfer22
python tools/lt_review22.py
python -m unittest discover -s tests
~~~

[7B](od7.json) · [Qwen](serve22-q.json) · [Smol](serve22-s.json) · [复算汇总](transfer22.json)。各模型共用问答题号。冷参考、首次命中与实际干预钩子数量独立核对。未对生产负载或跨 GPU 迁移进行验证。
