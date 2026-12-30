# 逐算子实验复现手册

默认从仓库根目录运行，保留原始结果。所有推理脚本都针对单卡、单进程 vLLM V1 实验引擎。仅在独立副本执行 GPU 重采样。安装与数据准备见 [风险实验指南](../../REPRODUCE_RISK.md) 和 [冷恢复指南](../../REPRODUCE_SHAPE.md)。先复核旧的 results/probe 与 results/shape/natural.json 是否匹配，无法匹配时不得给新实验套用旧案例号。

## 离线

```bash
python -m unittest discover -s tests
python examples/kv_diagnosis.py
python examples/kv_audit.py
git diff --exit-code -- results/probe/summary.json results/operator/summary.json
```

检查 cold、hot 的行与题号、首个不同步、预热命中页数、探针选择的最小误差及最短行数、默认与不变模式配对、响应时间、重复干预和共享参考。重复采集时只验证实验结构，硬件或驱动变化可能导致原始 token 不再相同。复测与归档不同应保留两份结果。

## 真实推理

7B 用 NVIDIA RTX 3090 和 vLLM 0.28.0，另两模型用 RTX 3070 Laptop 与 0.30.0。执行脚本从日志记录同名模型目录、软件版本和设备。FP16，块长 64，304 页。配置中显存比例 7B 为 0.81，小模型为 0.72。此前探针 7B 为 0.85。比例改变后页数固定。不同引擎进程独立预热。设置 K 为 7b、q05 或 smol，M 为对应模型目录。7B 复用相同分词器的 Qwen 0.5B 输入。build 中的输入文件通过前述指南生成，归档副本附有实际使用的 gzip 文件。

```bash
set -eu
export OMP_NUM_THREADS=2
mkdir -p results/operator results/probe
T=build/fresh-Qwen2.5-0.5B-Instruct.gz
if [ "$K" = smol ]; then T=build/fresh-SmolLM2-135M-Instruct.gz; fi
python examples/kv_adaptive.py "$M" "$T" "results/operator/$K-std.json" std
python examples/kv_adaptive.py "$M" "$T" "results/operator/$K-bi.json" bi
python examples/kv_sweep.py "$M" "results/operator/$K-std.json" "results/operator/$K-sweep.json"
if [ "$K" = 7b ]; then
  python examples/kv_probe.py "$M" build/shape_inputs.gz results/probe/probe.json
  python examples/kv_attention.py "$M" build/shape_inputs.gz results/probe/attention.json
  python examples/kv_operator.py "$M" build/shape_inputs.gz results/operator/op.json
else
  python examples/kv_operator.py "$M" "$T" "results/operator/$K-op.json" "results/operator/$K-std.json"
fi
python examples/kv_boundary.py "$M" "$T" "results/probe/$K.json"
```

三个模型完成后再汇总。独立矩阵试验使用 safetensors 和 torch.nn.functional.linear，仅在 profiler 可用时保存设备核函数名。该试验与 vLLM 真实生成隔离，不能直接把它的内核名称归给另一进程。若库版本对 RMSNorm、RoPE、MLP 等模块做了融合，请重新定义观测点并记录版本。对共用 RoPE 实例须按 QKV 调用顺序区分第一、第二层。

## 数据字典

- std 与 bi 的 batches 按批次记录 b、l、s、keys、order。每条路径的 ids 是逐行 32 个 token，ms 从安装补行包装前到生成并同步后，mib 为 PyTorch 已分配峰值，patched 为该次包装的模块数。prime 是预填充前缀加一枚占位 token 后生成一步的独立调用。所有策略预热与主调用按各自的 salt 对齐，不跨组共享状态。
- plans 的键为完整 token 行数 / 实际计算行数。scores 是首层 32 行随机输入在各候选长度下相对完整行数的不同元素数。chosen 最小化不同元素数，再选行数最少者。计划对同名各层复用。模型权重与输入值均不被补行操作改写。该方法需要预知目标批形及预热形状，不支持任意未知未来请求。
- op 与小模型的 -op 文件保存生成 ID 和目标后缀激活的不同元素数、最大绝对差、Frobenius 范数。输入归一化、QKV、旋转、注意力结果、输出投影、残差归一化、门控投影、激活、下投影、下一层归一化与 QKV 分别记录。_aux 对旋转表示 K，对融合归一化表示残差。回填条件记录替换后激活。
- sweep 为权重级交叉检查，固定 48 个独立于校准的随机行，按层与形状比较完整尺寸下相同位置。每条 base、blind、adaptive 为不同元素数与最大绝对差。合并投影按 Q、K、V 及 gate、up 顺序拼接。相同激活在多个尺寸重复，不能作为独立请求。
- 早期 7B 干预运行保留原脚本分支。一次启动因空闲显存不足退出，一次因共享 RoPE 钩子覆盖而中止，均未计入统计。修正共享实例后从头重跑。历史、校准、当前评估有题号重叠。当前 128 题来自各模型 fresh 文件前 128 个位置，属于复用题目的受控实验。每个形状八批。固定种子 931，单轮交错，BI 另开进程。时长比例按 40 组整批重采样 4000 次，采用第 100 与 3900 顺序统计量。批级符号检验排除净变化为零的批，双侧二项尾概率仅作探索。若偏离为零或极少，退化区间不能解释为风险为零。

## 案例扩展与矩阵精度

三个模型分别运行。7B 额外回放本次 128 条中普通热生成偏离的案例。此处 7B 的精度试验以两个历史案例为形状来源，小模型以本轮偏离案例为来源。完整输入目录保持与主试验一致。

```bash
P="results/operator/$K-op.json"
if [ "$K" = 7b ]; then
  python examples/kv_operator.py "$M" "$T" "$P" "results/operator/$K-std.json"
  P=results/operator/op.json
fi
python examples/kv_precision.py "$M" "$P" "results/operator/$K-precision.json"
```

kv_precision 使用 torch.backends.cuda.matmul.allow_fp16_reduced_precision_reduction，最后恢复原设置。设备 profiler 的名称只代表当前微基准。实验不更改模型文件。比较的 FP64 参考使用已转为 FP16 的输入，衡量矩阵乘的数值差，不评价原始训练精度。近似相同的内核名不能唯一确定具体规约树。

## 文档构建

在 Windows 配置可用中文字体，安装 matplotlib、PyMuPDF、markdown、beautifulsoup4、latex2mathml。运行以下命令。英文稿用 pdflatex 在 01_evidence/operator 内连续编译 article.tex 两次。除外部文献链接外，HTML 阅读与数据查看不需要联网。

```bash
python tools/kv_operator_report.py
python tools/kv_history.py build/KV_History.html
```
