# KV 缓存实验图册

[中文 PDF（14 页）](../kv_research_report_zh.pdf) · [逐组数据](../cache_ablation.md) · [生成脚本](../../tools/research_report.py)

SVG 保留曲线、节点与公式以外的图形元素，中文转轮廓便于跨平台显示。PDF 标题和正文可以搜索，公式与插图均以矢量排版。PNG 为便于演示的高清预览。

| 页 | 图形 | 数据范围 |
|---|---|---|
| 01 | [总览](overview.svg) · [PNG](overview.png) | 研究范围与 KV 页示意 |
| 02 | [知识图谱](knowledge.svg) | 容量、工作量、输出 |
| 03 | [物理页结构渲染](capacity.svg) | 7B 示例理论载荷 |
| 04 | [实验流程](workflow.svg) | 输入、独立实例、探针与配对 |
| 05 | [六组服务比较](service.svg) | A/B 各六轮 |
| 06 | [配对耗时分布](pairs.svg) | 每个点一对，无置信区间 |
| 07 | [冷热实验](lengths.svg) · [PNG](lengths.png) | 36 对固定尾部请求 |
| 08 | [首词分数差](margin.svg) | 六组各 15 次探针 |
| 09 | [独立精度对照](precision.svg) | Transformers FP16 / FP32 |
| 10 | [替换策略](policy.svg) | 180 次合成轨迹回放 |
| 11 | [两阶段内核](kernel.svg) · [PNG](kernel.png) | 单步注意力 |
| 12 | [异常值误差](quant.svg) | 合成张量、相对 L2 |
| 13 | [研究定位](methods.svg) | 已有机制、项目实现、待验证问题 |
| 14 | [算子复核](audit.svg) | 本机测量与未测项 |

## 从归档重新生成

使用归档版本 2e480a5 的数据，图形和表格按 JSON 绘制，正文中的解释、部分数值和判断为固定版本的研究记录。替换数据集后需重新审阅正文和公式。无需 CUDA 或模型即可构建。

在仓库根目录、独立的 Python 环境运行。实测 Python 3.13，Matplotlib 3.10.8，PyMuPDF 2.0。默认系统字体为 Windows 微软雅黑；其他系统请将环境变量 KV_FONT 和 KV_BOLD 分别指定为支持中文的常规与粗体字体文件。

```bash
python -m pip install matplotlib==3.10.8 pymupdf==2.0
python -m unittest discover -s tests -v
python tools/research_report.py
```

脚本写入本目录的 SVG 与 PNG、上一级的 PDF、README 中 KV RESEARCH 标记之间的内容，并在 build/report 生成逐页检查图。直接编辑生成区的改动会在下次构建时被覆盖。
