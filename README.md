# kv-running

面向大模型推理的算子、KV Cache 与端云系统优化学习项目。项目把数学公式、带注释的代码、真实开源项目源码和可复现实验放在同一套流程中，重点关注 **正确性、TTFT、TPOT、有效吞吐、显存容量、缓存命中率、尾延迟与单位 Token 成本**。

配套教材：[《大模型算子与 KV Cache 推理优化实战教材》](docs/operator_kv_cache_textbook.pdf)。实验环境以 Windows + WSL Ubuntu、NVIDIA RTX 3070 Laptop 8GB 为主要示例；CPU-only 的容量与路由示例不要求 GPU。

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
