# 风险检测与 HTTP 并发复现实验

[研究一](01_evidence/README.md) · [研究二](02_selective/README.md) · [汇总](results/risk/summary.json) · [逐组统计](RISK_TABLES.md) · [历史试验](REPRODUCE_SHAPE.md)

## 审核归档

```bash
python -m unittest discover -s tests
python examples/risk_analysis.py
git diff --exit-code -- results/risk/summary.json
```

纯标准库可读原始记录。测试会复核冷、热 ID，行映射，题号交集，客户端时钟，缓存命中，校准阈值，禁用区间，误触发、漏检及重算后偏离。离线对照只分析检测器，不据此推算时间。GPU 重采样会有波动，请在独立副本中进行。

## 工作负载

- [Azure 公开 LLM 推理轨迹](https://github.com/Azure/AzurePublicDataset/blob/master/AzureLLMInferenceDataset2023.md) 的 conversation 文件，读取前 32768 字节，取表头后前 879 行。截去时间戳的小数第七位。在这些记录中选跨度最短的连续 128 次到达，零基起点 724。A、B 组各长度都从片段首条重新开始；C 组依次消耗前 72 个到达时刻。每个窗口保留原始间隔并单独归零。由拥挤片段构造压力试验，不能推断全天负载。
- 提示来自 [GSM8K](https://github.com/openai/grade-school-math)，前 96 题组成共享示例，按 token 截取；排除上轮 7B 的 512 题候选集合，再用种子 711 洗牌，保留问题尾部不超过 256 tokens 的记录。每模型 56 题校准、A、B、C 各 72 个请求位置。初版测试循环在不同长度重置了题号索引，导致 A 和 B 各只有 32 个不同题号。归档保留实际配置并显式核对各窗口的嵌套关系。C 是修正后追加的 72 个不重复新题，三个测试组的题号与校准集互斥。三个模型可能使用相同题号。B 组在看到 A 组后设计，不用 B 组学习参数。数据集没有提供 Azure 用户文本，本实验未使用真实用户内容，也不重放 Azure 的长度列。
- 7B、0.5B 为 Qwen2.5-Instruct，Smol 为 SmolLM2-135M-Instruct。四组的“批宽 × 输入 × 输出，测试条数”依次是 4×512×32（16）、4×2048×64（32）、4×4096×64（16）、2×8192×64（8）。Smol 最长输入 6144。强制固定生成长度，忽略 EOS。每个模型与试验组的 72 个请求共有 20 个服务批次，四个独立突发窗口。未覆盖混合长度连续批处理。
- 7B 用 RTX 3090 24 GB 与 vLLM 0.28.0，另两模型用 RTX 3070 Laptop 8 GB 和 vLLM 0.30.0。PyTorch 2.13.0+cu130、FP16、贪心、单卡、单引擎进程。模型路径、语料、环境说明见[上一轮指南](REPRODUCE_SHAPE.md)。7B 和 0.5B 的 tokenizer.json 哈希相同，7B 直接使用小模型生成的输入。项目不发布权重。

## 重新采集

在具有兼容驱动、vLLM 与 tokenizers 的独立 Linux 环境中执行。准备好 build/stability/gsm.jsonl，设置 M 为模型目录绝对路径，K 依次取 7b、q05、smol。按模型分开运行。同一张卡上不要同时启动第二个测试。代码修改了进程内的贪心采样函数，不可嵌入共享服务。使用单进程 V1 引擎和固定的 CUDA 图捕获尺寸。请保留 Python 断言。

```bash
set -eu
mkdir -p build results/risk
curl -fsSL -r 0-32767 https://raw.githubusercontent.com/Azure/AzurePublicDataset/master/data/AzureLLMInferenceTrace_conv.csv -o build/azure.csv
head -c 32768 build/azure.csv | sha256sum
# 012c4f8d307be1e4c757f9b58151269982699028a8b0b9397fa94668ed21c39b
python examples/risk_data.py build/stability/gsm.jsonl build/azure.csv "$M" "build/$K.gz"
for a in normal fit bi sparse fresh; do
  python examples/risk_live.py "$M" "build/$K.gz" "$a" "results/risk/$K-$a.json"
done
if [ "$K" = 7b ]; then
  python examples/shape_inputs.py build/stability/gsm.jsonl "$M/tokenizer.json" build/shape_inputs.gz
  python examples/risk_revisit.py "$M" build/shape_inputs.gz results/risk/7b-normal.json results/risk/revisit.json
fi
```

normal 首先配对执行 56 条零命中冷生成和相同问题的热草稿，重算门控只在完成草稿后执行。A 组利用首次分歧步学习两段阈值，fit 复用该阈值改变物理容量，bi 在导入 vLLM 前设置 VLLM_BATCH_INVARIANT=1，分别生成自己的冷、热 ID。sparse 读取 normal 中的 cal 字段，搜索四段阈值并在 B 组中实测四条路径。fresh 在原 56 条校准记录上加入 A 组固定门控的 72 条草稿及其冷参考，仅用上述记录重新估计四段阈值，再以 C 组测试。C 不参与选择，不能把 B 与 C 的时长差作为仅改变校准集的效应。B、C 组所有路径都使用 261 页，A 组仅 fit 使用 261 页，其余 304 页。B、C 组四段路径对关闭的区间不执行 topk，原始 gaps 用 −1 标识未采集。分差检测仍保留 ID 对齐审计，不能解释为无开销。

revisit 重用旧 120 题、上下文、原顺序与冷参考，分离热路径、带检测的完整草稿，按真实触发清单在窗口内满宽合并重算。每项策略总时间为相同草稿时间加对应重算，预热另存。它与并发组有不同的调度、计时和输入，绝对时长不能相减。

## HTTP 时钟和显存

每个窗口在 127.0.0.1 启动临时 HTTP 服务。客户端各自按时间表 POST token ID，服务器按预定编号凑齐原形状，单引擎处理，返回完整 token 序列。等待缺失同批请求的时间记入客户端。无共享云服务、认证开销、流式返回或外网往返。请求确实重叠，但同卡模型调用串行。记录 clients 的实际发送与收齐时间，服务端另记批次开始时间和服务时间。P95 为经验最近秩。窗口时长由计划零点到最后响应，四窗相加。另列含每窗一次前缀预热的时长，不含模型加载与离线校准。缓存按列盐值隔离并在后续批次中复用，冷路径与重算每次用新盐。若触发，整个来源批按原行序冷跑，只替换标记行。不同路径重算改变后续缓存状态，因此同题热草稿可能不同。

峰值为各窗口从预热开始的 PyTorch 最大已分配量，不含外部 CUDA 分配。KV 池读取去重存储。这里测静态页预算，未在运行中收缩池。重算后出现的零命中支持进一步研究缓存污染，单凭命中率不能确定驱逐原因。

每个组合每条路径只跑一条并发轨迹，种子固定、窗口内顺序打乱。没有轮间方差，窗口内的请求相关，不把单次均值差解释为显著因果效应。无逐 token 流式 TTFT、无线上生产 A/B、无文本质量判断。不能凭零次观测建立确定性保证。

## 生成图片和报告

在[上一轮报告环境](REPRODUCE_SHAPE.md)执行下列命令。先生成全部测量汇总，再运行两份报告。共享版式使用中文字体，SVG 文本转路径。

```bash
python examples/risk_analysis.py
python tools/risk_tables.py
python tools/evidence_report.py
python tools/selective_report.py
```
