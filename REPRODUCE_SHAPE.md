# 重算实验复现指南

[研究一 · 失效实证](01_evidence/README.md)　[研究二 · 选择性重算](02_selective/README.md)

两项研究共享题目索引和部分冷答案。全部路径在同一检出目录使用相对引用。研究一可以独立运行。研究二使用研究一公开的历史触发清单作为小模型压力测试，新增窗口实验与 7B 证据。引用两项研究时须披露共用部分。

## 不需要 GPU 的复核

在仓库根目录使用 Python 3.10 以上版本。仅重算汇总和执行回归测试，无需模型权重或网络。

```bash
python examples/shape_analysis.py
python -m unittest discover -s tests
```

原始记录在 [results/engine](results/engine/) 与 [results/shape](results/shape/) 中。测量记录格式为 JSON。每项计时使用毫秒，peak 以字节记录。每条序列保存整数 ID，未保存整份 logits。每轮实验保留运行顺序。摘要中的 ci 是相对各自完整重算路径的耗时变化百分比区间，负值较快。汇总以同一组样本的时间总和之比计算，避免少量极短请求过度加权。

## 重新执行 GPU 实验

在独立检出目录中执行。脚本会覆盖目标 JSON。保持模型目录的末级名称与下表一致。先按 [双模型复现说明](docs/engine_study.md) 下载 SQuAD v1.1 开发集和 GSM8K 公开测试集，分别放入 build/stability/dev.json 和 build/stability/gsm.jsonl。GSM8K 来源为 [OpenAI grade-school-math](https://github.com/openai/grade-school-math)，SQuAD 来源为 [Stanford SQuAD Explorer](https://rajpurkar.github.io/SQuAD-explorer/)。题库与模型按上游许可获取。下载后脚本会检查语料快照。只做 7B 实验时仅需 GSM8K。

|任务|环境|模型|
|---|---|---|
|已触发行的单批、队列、窗口实验|RTX 3070 Laptop 8 GB，WSL，vLLM 0.30.0，PyTorch 2.13.0+cu130|[Qwen2.5-0.5B-Instruct](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct)、[SmolLM2-135M-Instruct](https://huggingface.co/HuggingFaceTB/SmolLM2-135M-Instruct)|
|受控、容量约束、自然触发|RTX 3090 24 GB，Linux，vLLM 0.28.0，PyTorch 2.13.0+cu130，FlashAttention 2|[Qwen2.5-7B-Instruct](https://huggingface.co/Qwen/Qwen2.5-7B-Instruct)，FP16 执行|

每个 Python 进程只持有一个引擎。使用贪心、独立缓存盐、64 token 页和单卡。vLLM 使用 V1 采样器，内部接口有版本依赖。不得将采样器替换逻辑导入共享服务。测试关掉反分词，经过本地 tokenizer 编码后直接传整数 ID。不要以 `python -O` 运行，代码保留了部分实验断言。

### 实证研究与小模型调度

```bash
set -e
export Q=/path/to/Qwen2.5-0.5B-Instruct
export S=/path/to/SmolLM2-135M-Instruct
mkdir -p results/shape
for m in "$Q" "$S"; do
  python examples/shape_replay.py "$m"
  python examples/shape_packed.py "$m"
  python examples/shape_sweep.py "$m"
  python examples/shape_ready.py "$m"
done
```

小模型使用上轮归档的 75 批问题索引及被拒绝的行，所有轮次都包含原始冷答案不同和相同的样本。重新跑上游 `engine_batch.py` 会改变清单，复核时应保留原文件。

|文件名，以模型名开头|采样单位|字段|
|---|---|---|
|模型名.json|来源批次，2 轮|batch 为原批次，pos 为目标原行。每种路径保存 ids、hits、steps、prefill、ms、peak|
|模型名-queue.json|8 个连续来源批次，3 轮|keys 按来源批号、行号排列。groups 每项为实际宽度、输入 token 和按长度估计的活动页数|
|模型名-sweep.json|6 种窗口，2 轮|first 与 end 是窗口边界。elapsed 为该窗口开始到本次调用完成的累计时间|

另有模型名-ready.json，记录按到达顺序调度的调用起点、实测服务时间和输出。固定到达间隔为假设，单工作进程时钟在队列空闲时跳到下一批到达时刻。

### 7B 实验

```bash
set -e
export M=/path/to/Qwen2.5-7B-Instruct
mkdir -p build results/shape
python examples/shape_inputs.py build/stability/gsm.jsonl "$M/tokenizer.json" build/shape_inputs.gz
python examples/shape_large.py "$M" build/shape_inputs.gz results/shape/large.json
(cd results/shape && python ../../examples/shape_slim.py "$M" ../../build/shape_inputs.gz slim.json)
(cd results/shape && python ../../examples/shape_slim.py "$M" ../../build/shape_inputs.gz fit.json fit)
python examples/shape_natural.py "$M" build/shape_inputs.gz results/shape/natural.json
```

M 必须是绝对路径。两个 Qwen 模型的 tokenizer.json SHA-256 均为 `c0382117ea329cdf097041132f6d735924b697924d6f6fc3945713e96ce87539`。本次将公开语料编码为压缩的 ID 文件后送至 3090，7B 检查同一哈希。权重和机器标识不在代码中分发。可在 7B 模型目录中对照[权重哈希](results/shape/weights.sha256)检查 4 个分片。

- large.json 的每一行是一组 B 个来源批次，各批 B 个请求。chosen 是每批指定的目标原行，keys 是展平后的题号。full、subset、slot、half、pack、reverse 各有独立计时。steps 表示每次执行的宽度、输入 token 合计与推算活动页数。304 块为配置容量。每个模型路径都要通过缓存曝光和输出长度核验。
- fit.json 根据所有已知作业预留满宽所需的最大页数，再加一个空页，采用 273 块实例。它是已知工作负载的静态定容，不支持在线缩放现有页池。
- slim.json 用独立的 144 块实例重放相同选择，按上界判断是否拆批。bytes 读取去重的实际底层张量存储，peak 为 PyTorch 分配峰值。不要把页面估算、物理容量和峰值混为同一个指标。
- natural.json 的 source 同时保存冷路径、普通热路径、带分差检查的热草稿，以及独立前缀预热时间。tickets 只由热草稿的分差选出。重算记录不读取冷答案。窗口内所有来源请求假定已同时到达，先执行带检测的草稿，再执行候选策略。窗口耗时为共享草稿时间加各自实际重算时间，未重复测同一份草稿。不能据此推算在线请求排队分位数。

## 生成研究报告

Windows 上使用 Python、matplotlib、PyMuPDF 和微软雅黑。其他系统可设置 KV_FONT 与 KV_BOLD 指向可用的中文字体。两份报告均使用早期项目的版式与字体函数。

```bash
python examples/shape_analysis.py
python tools/evidence_report.py
python tools/selective_report.py
```

上述命令重新生成统计附表、SVG 及 PDF。正文中的研究结论针对当前归档，换模型或重新采样后须人工审查解释、分母与失败样例。完整性检查不能验证外部系统上的可复现性。
