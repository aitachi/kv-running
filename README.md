# kv-running

面向大模型推理的算子、KV Cache 与端云系统优化学习项目。项目把数学公式、带注释的代码、真实开源项目源码和可复现实验放在同一套流程中，重点关注 **正确性、TTFT、TPOT、有效吞吐、显存容量、缓存命中率、尾延迟与单位 Token 成本**。

配套教材：[《大模型算子与 KV Cache 推理优化实战教材》](docs/operator_kv_cache_textbook.pdf)。实验环境以 Windows + WSL Ubuntu、NVIDIA RTX 3070 Laptop 8GB 为主要示例；CPU-only 的容量与路由示例不要求 GPU。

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

## 本机实验摘要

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

320 个命中 token 是前缀复用的直接证据。第二轮复测也得到 320 个命中 token，Prometheus 汇总为查询 686、命中 320；该轮两次请求为 889.93/706.77 ms。两轮时间差不同，因此不作为固定加速比。完整结果见 `results/vllm_service_results.json` 和 `results/vllm_service_results_run1.json`，服务日志与原始 Prometheus 指标一并保存。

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
