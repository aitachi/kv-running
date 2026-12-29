"""Recreate empirical study without requiring the intervention files."""

import sys

import risk_report
from shape_common import chapter, effect, finish, p, prepare, table

sys.path.insert(0, str(p.BASE))
from examples.shape_analysis import MODELS, local

prepare("01_evidence")
data = [(t, local(m, False)) for t, m in zip(("Qwen", "Smol"), MODELS)]
arms = [
    ("full", "完整原批"),
    ("subset", "只留触发行"),
    ("slot", "单 token 替身"),
    ("aligned", "对齐 128"),
    ("bucket", "填至 4096"),
]


def design():
    p.header(
        "同一目标行，三种执行环境",
        "示意一个八路批次。绿色为保留的目标输入，蓝色为原伴随输入，橙色为替身。",
    )
    for i, title in enumerate(["完整重算", "仅目标行", "保留位置"]):
        y = 160 + i * 115
        p.txt(30, y, title, 20, p.N, bold=True)
        for j in range(8):
            x = 215 + j * 93
            if i == 1 and j != 0:
                continue
            selected = j == (0 if i == 1 else 3)
            c = p.T if selected else p.B if i == 0 else p.O
            p.box(x, y - 20, 75, 42, c, 4)
            p.txt(x + 37, y, "目标" if selected else "原行" if i == 0 else "替身", 16, p.W, "center")
        p.txt(
            215,
            y + 50,
            [
                "保留伴随请求、打包长度和原始顺序。",
                "缩小预填充规模，也可能改变解码矩阵形状。",
                "保留初始宽度与目标位置，预填充长度仍发生变化。",
            ][i],
            17,
            p.M,
        )
    p.txt(28, 505, "比较标准为每条目标输出的完整 token ID 序列。预热与冷重算均核验命中数。", 17, p.N)


def controls():
    p.header(
        "错误数  /  每个请求只计一次",
        "两轮重放。数值是目标输出与独立原始冷路径不一致的请求数，分母只包含触发行。",
    )
    for x, (t, z), n in zip((32, 520), data, (29, 48)):
        p.txt(x, 144, f"{t}   /   {n} 条", 20, p.N, bold=True)
        for i, (a, label) in enumerate(arms):
            v = z[a]["diff"]
            y = 203 + 55 * i
            p.txt(x, y, label, 17, p.N)
            if v:
                p.box(x + 148, y - 10, v * 34, 20, p.O if a == "subset" else p.B)
            p.txt(x + 159 + v * 34, y, str(v), 18, p.N, bold=True)
    p.txt(
        30,
        497,
        "Qwen 中，缩批和单 token 替身同为 5 例，只有 2 例重合。看总数会漏掉新增分歧。",
        17,
        p.M,
    )


def flips():
    p.header(
        "首次分歧的生成位置  /  缩批重算",
        "每行代表一个失败案例。来源批号和行号从 0 开始，生成位置从 1 开始。",
    )
    ids = [(t, *row) for t, z in data for row in z["subset"]["bad_cases"]]
    for j in range(8):
        p.txt(325 + j * 82, 143, str(j + 1), 17, p.M, "center")
    for i, (t, b, k, pos) in enumerate(ids):
        y = 185 + i * 38
        p.txt(35, y, f"{t}    {b} / {k}", 17, p.N)
        for j in range(8):
            p.box(
                293 + j * 82,
                y - 12,
                64,
                24,
                p.O if j + 1 == pos else p.PALE if j + 1 < pos else p.L,
                3,
            )
    p.txt(32, 508, "绿色为共同历史，橙色为首次不同，后续分数已依赖不同历史。", 17, p.M)


def costs():
    p.header(
        "付出的代价  /  相对原批的重算时间",
        "分组重放两轮后汇总。区间按原始触发批次配对抽样 4000 次，未包含跨设备或时段差异。",
    )
    rows = []
    for t, z in data:
        for a, label in arms[1:]:
            v = z[a]
            rows.append(
                [
                    t if a == "subset" else "",
                    label,
                    f"{v['ms'] / 1000:.2f}",
                    f"{v['speed']:.2f}×",
                    f"{v['ci'][0]:+.1f}% 至 {v['ci'][1]:+.1f}%",
                    v["diff"],
                ]
            )
    table(
        ["模型", "路径", "秒 / 轮", "加速", "时延变化区间", "分歧"],
        rows,
        [41, 161, 353, 495, 627, 893],
    )


chapter(
    "design",
    design,
    "缩小重算批次为何会改变输出？",
    "研究一   /   系统实证   /   Qwen2.5-0.5B 与 SmolLM2-135M   /   vLLM 0.30.0 · RTX 3070 Laptop",
    [r"D_i(a)=\mathbf{1}\{Y_i^{(a)}\ne C_i\},\qquad R(a)=\frac{\sum_{i\in F}D_i(a)}{|F|}"],
    [
        (
            "问题与样本",
            "从两个模型各 600 个数学问题中，沿用已冻结的风险触发记录。77 个触发行来自 63 个批次。每次独立冷重算都逐行确认缓存命中数为零。",
        ),
        (
            "主要发现",
            "只提交风险行时 8 个输出发生分歧。原批重算恢复了所有观察到的目标序列。仅保持原始请求数或对齐位置偏移均未可靠复现原输出。",
        ),
    ],
    "01_evidence/README.md",
)
chapter(
    "controls",
    controls,
    "保留八路位置是否足够？",
    "所有路径保持目标行的输入不变。每个来源内部随机排列五种方式，最多生成 8 个 token。",
    [r"\ell'_j=1+((\ell_j-1)\ \mathrm{mod}\ 128)\qquad(j\notin F)"],
    [
        (
            "负对照",
            "对齐组将未选输入缩到 1 至 128 个 token，并保留各自长度的模 128 余数。分桶组再按 128 递增填至至少 4096 或原始总长。两者都是实验选择。",
        ),
        (
            "不能推断的机制",
            "伴随内容、打包总长度、实际内核及规约顺序可能共同改变。不能将差异归咎于某个算子。",
        ),
    ],
    "examples/shape_plan.py",
)
chapter(
    "flips",
    flips,
    "只看第一个 token 会漏掉全部八例",
    "首个不同位置来自完整输出序列比对。两轮实验的缩批失败集合相同。",
    [r"k_i=\min\{t:Y_{i,t}\ne C_{i,t}\}"],
    [
        (
            "输出一致性与正确性",
            "上轮八路实验中，Qwen 的首个数字匹配数为 47/600，Smol 为 18/600，各路径没有提高。短截断结果不能当作完整解题得分。",
        ),
        (
            "风险分母",
            "8/77 是已被风险策略拒绝的条件样本。它不代表自然请求的分歧率。重复运行复现了现象，没有扩大独立样本数。",
        ),
    ],
    "results/engine/quality.json",
)
chapter(
    "costs",
    costs,
    "节省重算时间与恢复原输出的矛盾",
    "比较只计重算阶段。完整原批是计时基准，初始八路冷输出是序列比较基准。",
    [r"S=\frac{\sum_i T_{i,\mathrm{full}}}{\sum_i T_{i,a}}"],
    [
        (
            "与既有工作的关系",
            "CoRun 采用预填充隔离和定形解码，Vosti 讨论更强的逐步 logits 一致性。本实验只核验 ID，尚未直接复现这两个系统。",
        ),
        (
            "下一步验证",
            "在首次分歧前采集同一历史的逐层激活和内核轨迹，分别固定预填充或解码形状。研究二另行评估合并重算，并披露共享触发样本。",
        ),
    ],
    "01_evidence/measurements.md",
)

lines = [
    "# 研究一 · 单批重算明细",
    "",
    "[研究设计](README.md) · [原始记录](../results/shape/)",
    "",
    "耗时为每轮合计的平均数。区间为相对同轮原批的变化。位置从零开始，最后一项是从一开始的首次分歧步。",
]
for t, z in data:
    lines += [
        "",
        "## " + t,
        "",
        "|路径|每轮毫秒|加速|变化与 95% 区间|两轮分歧|预填充 token|峰值 MiB|",
        "|---|---:|---:|---|---|---:|---:|",
    ]
    for a, label in arms:
        v = z[a]
        lines.append(
            f"|{label}|{v['ms']:.2f}|{v['speed']:.2f}×|{effect(v)}|{v['diffs']}|{v['prefill']}|{v['peak']:.2f}|"
        )
    for a, label in arms[1:]:
        lines += ["", f"**{label}**  `{z[a]['bad_cases']}`"]
risk_report.evidence()
finish("evidence_zh.pdf", "研究一 · KV 重算批次实证", lines)
