"""Generate the operator report, companion tables and paper statistics from raw traces."""

from shape_common import chapter, finish, p, prepare, table

prepare("01_evidence/operator")
d = p.read("operator/summary")
grid = d["grid"]
cases = d["operator"]
labels = {"7b": "Qwen 7B", "q05": "Qwen 0.5B", "smol": "Smol 135M"}
arms = {
    "hot": "普通热",
    "adaptive": "自适应",
    "first": "仅首层",
    "suffix": "仅后缀",
    "blind": "统一补 64",
    "bi_hot": "不变模式热",
    "bi_cold": "不变模式冷",
    "cold": "普通冷",
}
edits = {
    "hot": "普通热",
    "sham": "原值回写",
    "repair": "冷值修复热",
    "inject": "热值注入冷",
    "page": "补 64 行",
    "half": "半长",
    "full": "原长",
    "cold": "普通冷",
}


def bad(m, k):
    return len(grid[m][k]["bad"])


def total(k):
    return sum(bad(m, k) for m in labels)


def count(k, field):
    return sum(len(grid[m][k][field]) for m in labels)


def change(m):
    x = grid[m]["adaptive"]
    return [
        f"{x['time_pct'][0]:+.2f}%",
        f"{x['peak_mib'] - grid[m]['hot']['peak_mib']:+.1f}",
    ]


def effect(k):
    return "相同" if not k else f"第 {k} 步"


def graph():
    p.header(
        "保持同一请求与默认冷参考",
        "每个模型 128 题，每组 8 批。数字为 32 步内至少有一个 token ID 不同的请求数。",
    )
    for i, (k, t) in enumerate(list(arms.items())[:6]):
        y = 134 + i * 61
        p.txt(32, y + 15, t, 19, p.N, bold=True)
        w = 180
        for m, color in zip(labels, [p.T, p.B, p.O]):
            n = bad(m, k)
            if n:
                p.box(w, y, min(27, 710 / max(total(k) for k in arms)) * n, 31, color)
                p.txt(
                    w + min(27, 710 / max(total(k) for k in arms)) * n / 2,
                    y + 16,
                    str(n),
                    16,
                    p.W,
                    "center",
                    True,
                )
                w += min(27, 710 / max(total(k) for k in arms)) * n
        p.txt(w + 12, y + 15, str(total(k)), 18, p.N, bold=True)
    for i, (m, t) in enumerate(labels.items()):
        p.box(181 + i * 242, 502, 16, 16, [p.T, p.B, p.O][i])
        p.txt(207 + i * 242, 510, t, 16, p.M)


chapter(
    "overview_ops",
    graph,
    "缓存复用时，哪一步改变了答案？",
    "研究一增补    /    逐算子干预、误差传播与自适应补行    /    三种模型，五种批形，八条执行路径。",
    [],
    [
        (
            "按请求配对，而非只比较总数",
            f"自适应补行使 {count('adaptive', 'fixed')} 个原有偏离恢复，同时新增 {count('adaptive', 'induced')} 个偏离。普通热与自适应分别偏离 {total('hot')} 和 {total('adaptive')} 个模型与题号组合。不同模型可能共用同一题。",
        ),
        (
            "保留两种参照",
            f"不变模式热运行相对自身冷参考偏离 {sum(x['within_bi'] for x in grid.values())} 次，相对默认冷参考偏离 {total('bi_hot')} 次。测试仅检查固定长度贪心 ID，不评价答案语义。",
        ),
    ],
    "results/operator/summary.json",
)


def trace():
    p.header(
        "真实后缀与相同位置的冷路径比较",
        "每格是不同元素数与最大绝对差。只记录目标行。层号从 1 开始。",
    )
    rows = []
    for k, title in [
        ("qkv1", "首层 QKV"),
        ("attention", "首层注意力输出"),
        ("o", "首层输出投影"),
        ("post", "残差后归一化"),
        ("up", "门控与上投影"),
        ("act", "SiLU 乘法"),
        ("down", "下投影"),
        ("norm2", "次层输入归一化"),
        ("qkv2", "次层 QKV"),
    ]:
        rows.append(
            [title]
            + [
                f"{x['hot']['rows'][k][0]:,}   /   {x['hot']['rows'][k][1]:.6f}"
                for x in cases
            ]
        )
    table(["观测点", "2 × 512", "8 × 2048"], rows, [42, 353, 674], 110, 40, 17)


chapter(
    "trace",
    trace,
    "从首层注意力到第二层 QKV",
    "Qwen2.5-7B-Instruct · RTX 3090 · FP16 · vLLM 0.28.0 · 两个历史故障均在第 26 步首次偏离。",
    [r"\widehat f_m(x)=f(x)+e_m(x)"],
    [
        (
            "首个观测差异",
            f"两个热路径依次从 {cases[0]['hot']['first']} 和 {cases[1]['hot']['first']} 出现差异。o 为注意力输出投影，up 为门控与上投影，down 为下投影。相同输入下出现误差，说明该次有限精度执行随形状变化。",
        ),
        (
            "观测范围",
            "单独核对共享的旋转位置编码模块，避免后续层覆盖记录。输出投影与注意力规约属于不同计算。首个差异不等于最终翻转的充分原因。",
        ),
    ],
    "examples/kv_operator.py",
)


def arm_table():
    p.header(
        "修复、反向注入与补行",
        "在首次差异的投影层干预。显示干预后首个不同算子及输出首次偏离步。横线表示所测节点相同。",
    )
    rows = []
    for k, t in edits.items():
        rows.append(
            [t]
            + [v for c in cases for v in (c[k]["first"] or "—", effect(c[k]["flip"]))]
        )
    table(
        ["条件", "512 算子", "512 输出", "2048 算子", "2048 输出"],
        rows,
        [38, 266, 432, 620, 820],
        121,
        43,
        17,
    )


chapter(
    "patch",
    arm_table,
    "消除最早差异，能否恢复冷答案？",
    "两例各八个条件，各重复两次，冷、热先采集，其余干预顺序随机。补行只改变一个投影的输入行数。",
    [],
    [
        (
            "必要性和充分性需要分别检验",
            f"直接回填冷激活恢复 {sum(not c['repair']['flip'] for c in cases)}/2 个案例。向冷路径注入热激活后有 {sum(bool(c['inject']['flip']) for c in cases)}/2 个案例出现偏离。不同路径可以产生相同 token，因此还要检查下游激活。",
        ),
        (
            "证据限制",
            "替换只针对目标行后缀。缓存前缀、其他算子的形状和后续运算均可贡献误差。两例均为事先选中的反例，不能估计线上故障频率。",
        ),
    ],
    "results/operator/op.json",
)


def theory():
    p.header(
        "把已存误差和本次运算误差分开",
        "B 是每个 token 的二范数误差上界。每一节点的舍入残差差值上界记为 η。",
    )
    for j, (title, body) in enumerate(
        [
            ("线性投影", "输入误差乘权重谱范数，再加本次运算残差。"),
            (
                "残差与归一化",
                "先相加两支误差，再按连接两输入的线段最小均方根控制放大。",
            ),
            (
                "注意力与历史页",
                "按键误差约束概率变化，值误差单独累加。已存页继承写入时的误差。",
            ),
            ("门控前馈层", "分别约束 SiLU 导数、上投影幅度与下投影谱范数。"),
            ("贪心输出", "用词表行差约束相对分数变化，逐步检查候选分差与同分优先级。"),
        ]
    ):
        y = 124 + j * 76
        p.box(25, y, 950, 68, p.S if j % 2 else p.L)
        p.txt(43, y + 34, title, 18, p.T, bold=True)
        p.txt(261, y + 34, body, 17, p.N)


chapter(
    "bound",
    theory,
    "误差怎样沿缓存与残差路径传播？",
    "推导假定共同历史、相同位置、相同可见键与有限数值。各运算允许使用不同的浮点实现。",
    [
        r"B_A=\max_i B_{v_i}+D_V\min\{1,R(\Delta s)/4\}+\eta_A",
        r"T=\max_{i,j}\Vert W_i-W_j\Vert_2 B_{\rm final}+2\eta_{\rm logits}",
    ],
    [
        (
            "有条件的上界",
            "上式中 R 是极差，D 是值向量集合的直径。若分差严格超过 T，则本步贪心结果保持。相等时还需核对候选 ID。全文给出各节点的证明。",
        ),
        (
            "在线证书仍缺什么",
            "只有各节点的残差界和输入界独立有效，才能据此作安全保证。有限随机探针提供的是经验选择依据，不能替代误差证书。",
        ),
    ],
    "01_evidence/operator/theory.tex",
)


def probe():
    p.header(
        "用未参与选择的输入检查补行是否有效",
        "每个矩阵取同一组 48 行随机向量，改变矩阵总行数。计数为至少一个元素不同的层、形状、投影组合。",
    )
    rows = []
    for m, t in labels.items():
        r = d["transfer"][m]
        rows.append(
            [t, r["base"]["total"]]
            + [r[k]["diff"] for k in ["base", "blind", "adaptive"]]
        )
    table(
        ["模型", "组合数", "原形状", "统一补 64", "自适应"],
        rows,
        [42, 287, 453, 630, 807],
        130,
        62,
        18,
    )
    p.txt(
        43,
        437,
        "离线选择时用首层 32 行随机输入。独立检查读取所有层的真实权重，使用 PyTorch 线性算子。",
        17,
        p.M,
    )


chapter(
    "transfer",
    probe,
    "只调整可能发生差异的投影",
    "给矩阵末端补零行，算完丢弃。序列位置、可见键和 KV 页长保持不变。",
    [
        r"m^*=\arg\min_{m\in\mathcal{M}}\left(\#\{F_m(X)_{1:32}\ne F_M(X)_{1:32}\},m\right)"
    ],
    [
        (
            "最小差异，再选最短",
            "候选额外行数为 0、32、64、128、256、512，上限为目标冷行数。不同权重形状分开选，预热和后缀分别选。在线只查表，使用同一策略处理各层。",
        ),
        (
            "迁移边界",
            "独立测试使用不同激活，仍属于相同硬件和权重。矩阵组合共享数据，不是独立回答。即使投影输出相同，注意力、残差、后续解码仍可能改变结果。",
        ),
    ],
    "examples/kv_sweep.py",
)


def costs():
    p.header(
        "相对普通热复用的配对变化",
        "每组 40 个批次，时间为同步请求合计的相对变化。区间由整批重采样得到。显存是已分配峰值差。",
    )
    rows = []
    for m, t in labels.items():
        a = grid[m]["adaptive"]
        rows.append(
            [
                t,
                change(m)[0],
                "[{:+.1f}, {:+.1f}]".format(*tuple(a["time_pct"][1:])),
                change(m)[1],
                f"{grid[m]['profile_ms']:.0f}",
            ]
        )
    table(
        ["模型", "时间", "95% 区间 (%)", "显存 MiB", "建表 ms"],
        rows,
        [41, 268, 438, 691, 856],
        134,
        62,
        18,
    )
    p.txt(
        42,
        441,
        "预热和建表另计。不同引擎进程与共享 GPU 的计时受负载影响，不能作为服务级加速证据。",
        17,
        p.M,
    )


chapter(
    "cost",
    costs,
    "输出兼容性与运行成本必须一起报告",
    "每个模型 128 条输入，批宽 2 或 4，输入长度 512 至 8192，Smol 上限 6144，强制生成 32 步。",
    [],
    [
        (
            "与普通热运行比较",
            "没有证据支持三种模型同时获得加速、降低显存和零偏离。动态选择可按投影跳过不必要补行，但 Python 包装、填充和额外矩阵行也会消耗时间与显存。",
        ),
        (
            "如何继续验证",
            "现有测试重用历史题库。下一轮应冻结策略，用独立提示、异构连续批处理、混合 EOS 和隔离设备做多日复测。强一致性路径需另行验证，不能仅依赖随机探针。",
        ),
    ],
    "examples/kv_adaptive.py",
)
lines = ["# 逐算子测量附表", ""]


def md(headers, rows):
    lines.extend(["|" + "|".join(headers) + "|", "|" + "---|" * len(headers)])
    lines.extend("|" + "|".join(map(str, r)) + "|" for r in rows)
    lines.append("")


for i, c in enumerate(cases):
    lines.extend(
        [
            f"## 7B 案例 {i + 1}",
            "",
            "层级数值为不同元素数、最大绝对差、差的 Frobenius 范数。相同指 32 步生成一致。",
            "",
        ]
    )
    md(
        ["条件", "首次不同算子", "首次偏离", "输出投影", "次层 QKV"],
        [
            [
                t,
                c[k]["first"] or "无",
                effect(c[k]["flip"]),
                c[k]["rows"]["o"],
                c[k]["rows"]["qkv2"],
            ]
            for k, t in edits.items()
        ],
    )
    md(
        ["观测点", "普通热", "回填冷值", "反向注入"],
        [
            [k] + [c[a]["rows"][k] for a in ("hot", "repair", "inject")]
            for k in c["hot"]["rows"]
        ],
    )
lines += [
    "## 小模型案例回放",
    "",
    "match 表示冷、热整批 32 步都复现无钩子对照。若没有投影差异则只记录冷、热。",
    "",
]
md(
    ["模型", "题号", "match", "条件", "首次差异", "首次偏离"],
    [
        [
            labels[m],
            x["key"],
            x["match"],
            edits[k],
            v["first"] or "无",
            effect(v["flip"]),
        ]
        for m, xs in d["small"].items()
        for x in xs
        for k, v in x["arms"].items()
    ],
)
for m, t in labels.items():
    r = grid[m]
    lines += [
        f"## {t}",
        "",
        "偏离按默认冷参考计算。时间与预热为 40 批合计。时间变化及偏离率变化依次给出估计、95% 区间下限与上限。显存为 PyTorch 请求期已分配峰值。",
        "",
    ]
    md(
        [
            "策略",
            "偏离",
            "恢复",
            "新增",
            "耗时 ms",
            "预热 ms",
            "峰值 MiB",
            "时间变化 %",
            "偏离变化 pp",
            "符号检验 p",
        ],
        [
            [
                label,
                len(r[k]["bad"]),
                len(r[k]["fixed"]),
                len(r[k]["induced"]),
                r[k]["ms"],
                r[k]["prime_ms"],
                r[k]["peak_mib"],
                r[k]["time_pct"],
                r[k]["delta_pp"],
                r[k]["sign_p"],
            ]
            for k, label in arms.items()
        ],
    )
    md(
        ["策略", "4×512", "4×2048", "4×4096", "2×长输入", "2×2048", "偏离题号"],
        [[label, *r[k]["by_grid"], r[k]["bad"]] for k, label in arms.items()],
    )
    lines += [f"不变模式内部偏离 {r['within_bi']} 条。独立矩阵探针如下。", ""]
    md(
        ["条件", "组合数", "不同组合数", "元素数", "不同元素", "最大绝对差"],
        [
            [k, v["total"], v["diff"], v["size"], v["elements"], v["max"]]
            for k, v in d["transfer"][m].items()
        ],
    )


def accuracy():
    p.header(
        "只切换 FP16 低精度归约许可",
        "同一组 48 行随机输入与首层真实权重。数字为热尺寸与冷尺寸的不同元素数，不是错误回答数。",
    )
    rows = []
    for m, xs in d["precision"].items():
        for a, b in zip(xs[::2], xs[1::2]):
            assert (
                a["allow"] and not b["allow"] and (a["M"], a["n"]) == (b["M"], b["n"])
            )
            rows.append(
                [
                    labels[m],
                    a["op"],
                    f"{a['n']} / {a['M']}",
                    a["within"],
                    b["within"],
                    b["compat"],
                ]
            )
    table(
        ["模型", "投影", "热 / 冷行数", "默认", "限制后", "对旧冷"],
        rows,
        [35, 219, 332, 546, 687, 835],
        119,
        44,
        17,
    )
    p.txt(
        40,
        478,
        "默认与限制后各用本模式冷尺寸参考。最后一列比较限制后的热尺寸与默认冷尺寸。",
        17,
        p.M,
    )


chapter(
    "precision",
    accuracy,
    "限制低精度归约能否保留旧答案？",
    "PyTorch 单投影探针，比较默认与关闭 FP16 低精度中间归约许可。该开关并未改变存储精度。",
    [],
    [
        (
            "内部一致与历史兼容仍会分离",
            "Smol 的 384 与 4096 行在限制后内部差异归零，但相对原冷参考仍有 40,155 个不同元素。Qwen 0.5B 的 1280 对 8192 行也有类似现象。",
        ),
        (
            "这一对照检验的内容",
            "归约许可可以改变可选内核，不能证明只改变了一条指令。每组保存内核名称与相对 FP64 的平均、最大绝对差。独立矩阵测量没有替代逐请求生成验证。",
        ),
    ],
    "examples/kv_precision.py",
)
lines += [
    "## 归约精度对照",
    "",
    "allow 为 PyTorch 是否允许 FP16 低精度中间归约。within 为相对同模式冷尺寸，compat 为相对默认冷尺寸。最后两列为相对相同 FP16 输入及权重转 FP64 后计算的绝对误差。",
    "",
]
md(
    [
        "模型",
        "投影",
        "热",
        "冷",
        "allow",
        "within",
        "compat",
        "元素数",
        "平均绝对差",
        "最大绝对差",
    ],
    [
        [
            labels[m],
            v["op"],
            v["n"],
            v["M"],
            v["allow"],
            v["within"],
            v["compat"],
            v["elements"],
            f"{v['mean']:.8f}",
            f"{v['max']:.8f}",
        ]
        for m, vs in d["precision"].items()
        for v in vs
    ],
)
finish("operator_zh.pdf", "缓存复用的逐算子追踪与自适应干预", lines)
