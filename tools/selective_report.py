"""Build the scheduling paper's figures and tables from measured ID traces."""

import risk_report
from shape_common import chapter, effect, finish, p, prepare, table

prepare("02_selective")
d = p.read("shape/summary")
models = list(zip(("Qwen", "Smol"), d["local"].values()))
g = d["large"]
overall = g["all"]
natural = d["natural"]
nat = natural["all"]
names = {
    "full": "原批",
    "subset": "缩批",
    "tight": "尾批不补齐",
    "half": "半宽",
    "pack": "满宽合并",
    "lane": "保留原列",
    "slot": "单 token 替身",
    "reverse": "反转原列",
    "slim": "强制限容",
    "fit": "按需定容",
    "warm": "普通热请求",
    "draft": "带检测草稿",
    "cold": "零命中",
}
source = "02_selective/measurements.md"


def packing():
    p.header(
        "把不同原批次中的目标请求放进同一次重算",
        "示例取 B = 4，每批只有一行需要恢复。绿色表示目标，浅色为未选输入。目标行保留来源与列号。",
    )
    for i, j in enumerate([3, 1, 0, 2]):
        y = 160 + i * 79
        p.txt(34, y, "来源 " + str(i + 1), 18, p.M)
        for k in range(4):
            x = 135 + k * 83
            p.box(x, y - 23, 72, 46, p.T if k == j else p.L, 4)
            p.txt(
                x + 36,
                y,
                str(i + 1) if k == j else "·",
                20,
                p.W if k == j else p.M,
                "center",
                True,
            )
    p.arrow(490, 273, 598, 273, p.B)
    p.txt(774, 192, "按列号装入同一批次", 20, p.N, "center", True)
    for j, i in enumerate([3, 2, 4, 1]):
        x = 614 + j * 85
        p.box(x, 247, 74, 52, p.B, 4)
        p.txt(x + 37, 273, str(i), 22, p.W, "center", True)
    p.txt(774, 359, "执行 4 行，返回 4 行", 19, p.T, "center", True)
    p.txt(
        36,
        492,
        "原批恢复需要执行 16 行。这里只计算重算负载，不包括首次草稿、等待或显存预留。",
        17,
        p.M,
    )


def retries():
    p.header(
        "固定窗口  /  每八个来源批次汇集一次",
        "时间为三轮的平均重算总秒数，差异相对初始独立冷输出。每轮使用同一批请求。",
    )
    for j, (t, v) in enumerate(models):
        x = 31 + 484 * j
        p.txt(
            x,
            145,
            t + "   /   " + ("29" if not j else "48") + " 个目标",
            20,
            p.N,
            bold=True,
        )
        p.txt(x + 371, 145, "分歧数", 16, p.M)
        for i, a in enumerate(("full", "subset", "tight", "half", "pack", "lane")):
            cur = v["queue"][a]
            y = 205 + 53 * i
            c = p.O if cur["diff"] else p.T if a == "pack" else p.B
            p.txt(x, y, names[a], 17, p.N)
            w = cur["ms"] / 15000 * 173
            p.box(x + 113, y - 10, w, 20, c)
            p.txt(x + 125 + w, y, f"{cur['ms'] / 1000:.2f} s", 16, c)
            p.txt(x + 390, y, cur["diff"], 18, c, "center", True)
    p.txt(
        31,
        505,
        "橙色表示至少发生一次序列偏离。窗口大小为 8，不代表每个批次恰有 8 个触发行。",
        17,
        p.M,
    )


def waiting():
    p.header(
        "窗口增大减少计算，也可能推高等待",
        "横轴为窗口中的来源批次数，纵轴为每个触发行平均完成时长（秒）。服务时长实测，来源间隔模拟。",
    )
    for j, (t, v) in enumerate(models):
        x = 86 + 475 * j
        p.txt(x, 148, t, 19, p.N, bold=True)
        for n in (0, 3, 6, 9, 12):
            y = 431 - n * 21
            p.line(x, y, x + 357, y, p.G)
            p.txt(x - 16, y, n, 15, p.M, "right")
        for i, w in enumerate(v["sweep"]):
            p.txt(x + i * 71, 455, w["window"], 15, p.M, "center")
        for idx, c in enumerate((p.B, p.T, p.O)):
            prev = None
            for i, w in enumerate(v["sweep"]):
                point = (x + i * 71, 431 - w["mean_completion_ms"][idx] / 1000 * 21)
                if prev:
                    p.line(*prev, *point, c, 2)
                p.dot(*point, 4, c)
                prev = point
    for i, (c, t) in enumerate(
        zip((p.B, p.T, p.O), ("全部就绪", "间隔 50 ms", "间隔 250 ms"))
    ):
        p.dot(218 + i * 205, 505, 6, c)
        p.txt(234 + i * 205, 505, t, 17, c)


def online():
    p.header(
        "只合并已到达的请求  /  不额外等待",
        "间隔单位 ms，时间均为每个目标从到达到收到输出的平均毫秒数。虚拟单工作进程，每格一条轨迹。",
    )
    rows = []
    for t, v in models:
        for gap, z in v["ready"].items():
            rows.append(
                [t if gap == "0" else "", gap]
                + [f"{z[a]['mean_ms']:.1f}" for a in ("full", "subset", "ready")]
                + [z["ready"]["calls"], z["ready"]["diff"]]
            )
    table(
        ["模型", "间隔", "原批", "缩批", "就绪合并", "调用", "合并分歧"],
        rows,
        [40, 168, 292, 430, 568, 736, 860],
        134,
        46,
    )
    p.txt(
        32,
        496,
        "没有积压时，满宽策略可能退回原批重算。单次时序比较不用于宣称在线系统的吞吐提升。",
        17,
        p.M,
    )


def scaling():
    p.header(
        "7B  /  同宽、等长的受控目标重算",
        "每个窗口有 B 个原始批次，每批各选择一行，各列恰好一次。加速比以同组完整原批重算为基准。",
    )
    rows = []
    for k, z in g.items():
        if k == "all":
            continue
        rows.append(
            [
                k.replace("x", " × "),
                z["targets"],
                f"{z['pack']['speed']:.2f}×",
                z["subset"]["diff"],
                z["slot"]["diff"],
                z["reverse"]["diff"],
                z["pack"]["diff"],
            ]
        )
    table(
        [
            "宽 × 输入 × 输出",
            "目标",
            "合并加速",
            "缩批偏离",
            "替身偏离",
            "换列偏离",
            "合并偏离",
        ],
        rows,
        [37, 292, 402, 540, 652, 770, 884],
        120,
        42,
    )


def capacity():
    p.header(
        "内存预算  /  304、273 与 144 页",
        "每页可容纳 64 token。左侧是预留 KV 池，右侧为 PyTorch 跨窗口最大已分配显存。单位均为 MiB。",
    )
    for j, (a, tag, mem, c) in enumerate(
        [
            ("full", "原批", 1064, p.B),
            ("pack", "满宽合并", 1064, p.T),
            ("fit", "按需定容", 955.5, p.T),
            ("slim", "强制限容", 504, p.O),
        ]
    ):
        y = 158 + j * 85
        p.txt(28, y, tag, 19, p.N, bold=True)
        p.box(160, y - 18, mem * 0.36, 36, c)
        p.txt(172 + mem * 0.36, y, mem, 18, c, bold=True)
        p.txt(810, y, f"{overall[a]['peak']:.1f}", 20, p.N, "right", True)
        p.txt(970, y, f"{overall[a]['diff']} 条偏离", 17, p.M, "right")
    p.txt(
        32,
        498,
        "减小 KV 池与合并调度分别施加。拆成半宽作业会丢失原始批宽这一条件。",
        17,
        p.M,
    )


def end_to_end():
    p.header(
        "带草稿的 7B 测试  /  对总时间负责",
        "四组输入在各自窗口起点就绪。总时间包含生成草稿和重算，不含独立前缀预热。",
    )
    lines = []
    for a in ("cold", "warm", "draft", "subset", "full", "pack", "lane"):
        x = nat[a]
        lines.append(
            [
                names[a],
                f"{x['ms'] / 1000:.2f}",
                f"{x['retry_ms'] / 1000:.2f}",
                f"{100 * (x['ms'] / nat['warm']['ms'] - 1):+.1f}%",
                x["diff"],
                x["retry_diff"],
            ]
        )
    table(
        ["路径", "总秒数", "重算秒数", "对普通热", "分歧", "触发行偏离"],
        lines,
        [39, 244, 391, 556, 729, 834],
        127,
        46,
    )


chapter(
    "packing",
    packing,
    "跨批合并能否降低选择性重算成本？",
    "研究二   /   三个模型配置，两个执行环境。小模型回放真实触发清单，7B 另测长序列与动态触发。",
    [
        r"N_{\mathrm{pack}}=\lceil K/B\rceil,\quad N_{\mathrm{lane}}=\max_j n_j,\quad P=B N-K"
    ],
    [
        (
            "何时能减少调用",
            "窗口中有 K 个真实重算请求，宽度 B，原列 j 有 n 个请求。允许换列时顺序填充达到容量下界。必须保留列号时，每列向下排，调用次数取决于最拥挤的列。",
        ),
        (
            "与固定形状方法的关系",
            "参考 CoRun、LLM-42 和近期利用空位做推测验证的研究。这里用其他来源的真实恢复任务填充空位。未复现论文的完整系统，不能据此宣称超越 SOTA。",
        ),
    ],
    "02_selective/README.md",
)
chapter(
    "retries",
    retries,
    "把 63 次完整重算压缩为 19 次调用",
    "Qwen2.5-0.5B 与 SmolLM2-135M   /   RTX 3070 Laptop · vLLM 0.30.0   /   每个目标至多 8 步",
    [r"S_{\mathrm{retry}}=\frac{\sum T_{\mathrm{full}}}{\sum T_{\mathrm{pack}}}"],
    [
        (
            "比较同轮基准",
            "满宽合并将两模型的原批重算分别加速 2.79 和 3.72 倍。若以廉价缩批为基准，时间分别为 1.52 和 0.84 倍。不能把重算节省率解释成端到端加速。",
        ),
        (
            "风险仍然存在",
            "合并的 77 个触发行三轮均与冷序列一致。将结果回填历史清单，Qwen 仍有 5/600 偏离，全部未触发；Smol 为 0/600。重复测量不增加独立样本数。",
        ),
    ],
    "examples/shape_packed.py",
)
chapter(
    "waiting",
    waiting,
    "窗口过大会增加请求等待",
    "每个窗口配置执行两轮，间隔固定为 0、50、250 ms 三种情景。窗口按来源批次划分。",
    [r"C_k=\max(C_{k-1},r_k)+s_k,\quad L_i=C_{k(i)}-a_i"],
    [
        (
            "读数",
            "所有请求同时就绪时，扩大窗口有利于减少无效计算。若每隔 250 ms 才到达一批，等待全部 75 批会使两模型的平均完成时间达到约 11 秒与 9.8 秒。",
        ),
        (
            "使用限制",
            "每次服务时长取自真实 GPU，来源到达时刻由假设设定。时钟只计重算进程和排队，未加入首次生成、网络传输及多租户干扰。",
        ),
    ],
    "examples/shape_sweep.py",
)
chapter(
    "online",
    online,
    "不主动凑批能否缓解等待？",
    "空闲时立即开始一个作业，繁忙时按先来先服务取就绪行。只有一个来源时恢复原始列号。",
    [r"K(t)=\min\left(B,\sum_{i\in Q(t)}\mathbf{1}[a_i\leq t]\right)"],
    [
        (
            "策略边界",
            "触发在历史清单中已确定。该队列只依赖当前已经到达的重算项，重新执行每个作业并回填输出。记录实际服务时长，空闲时将模拟时钟推进到下一次到达。",
        ),
        (
            "如何比较",
            "原批策略也只在有触发时运行。缩批可更快，但可能再次偏离。完整附表同时列出工作总时长、平均响应、P95、调用数与不一致数。",
        ),
    ],
    "examples/shape_ready.py",
)
chapter(
    "scaling",
    scaling,
    "扩大到 7B、8192 输入与 256 步输出",
    "Qwen2.5-7B-Instruct   /   RTX 3090 · FP16 · vLLM 0.28.0   /   25 个计时窗口，题号有复用。",
    [
        r"y_{t+1}=F_{s_t,j}(h_t,x_t),\qquad s_t=(B,L,T,\mathrm{layout},\mathrm{kernel},\ldots)"
    ],
    [
        (
            "高填充率的受控结果",
            f"共 {overall['targets']} 个目标。满宽合并整体重算加速 {overall['pack']['speed']:.2f} 倍，观察到 {overall['pack']['diff']} 个偏离。该实验预设每个原批恰有一个需要重算的目标，不能推断实际触发率。",
        ),
        (
            "等价条件",
            "若每步状态、形状、位置、计算实现相同且目标行不依赖伴随行内容，按步归纳可得相同输出。换列还需位置不变性。真实系统并未验证所有前提。",
        ),
    ],
    "examples/shape_large.py",
)
chapter(
    "capacity",
    capacity,
    "显存受限时显式检查形状代价",
    "标准为 304 页。按整组需求上界加一页，得到 273 页。强制限制为 144 页时，超预算作业拆半。",
    [r"B\left\lceil\frac{\ell+n-1}{64}\right\rceil\leq N_{\mathrm{blocks}}-1"],
    [
        (
            "物理分配",
            f"标准池按配置计算。独立进程实测 273 页和 144 页的去重存储。两者相对标准原批分别加速 {overall['fit']['speed']:.2f} 和 {overall['slim']['speed']:.2f} 倍。缩池前后可能存在运行时段差异。",
        ),
        (
            "不能混用指标",
            "累计预填充量减少不一定释放设备内存。预留容量缩小也不保证框架峰值同比下降。整卡驱动与非框架工作区不包含在 PyTorch 指标中。",
        ),
    ],
    "examples/shape_slim.py",
)
chapter(
    "natural",
    end_to_end,
    "实际风险触发后，还能加速吗？",
    f"7B 完整草稿   /   {nat['n']} 个请求位置，触发 {nat['triggers']} 条。按最小间隔不高于 1/64 选择。",
    [
        r"T_{\rm total}=T_{\rm draft}+T_{\rm retry},\qquad D=D_{\rm missed}+D_{\rm retry}"
    ],
    [
        (
            "按实际触发位置计费",
            f"满宽合并相对原批恢复的总时间变化 {100 * (nat['pack']['ms'] / nat['full']['ms'] - 1):+.2f}%，相对普通热请求变化 {100 * (nat['pack']['ms'] / nat['warm']['ms'] - 1):+.2f}%。未触发但仍不同的请求有 {nat['pack']['missed']} 条。",
        ),
        (
            "研究判断",
            "30 条触发中 28 条原本与冷参考相同。计入各批预热后，合并为 124.13 秒，独立冷请求为 90.26 秒。自然触发未联测缩池。当前证据不足以保证三项目标同时达成。",
        ),
    ],
    "examples/shape_natural.py",
)

lines = [
    "# 研究二 · 各路径配对测量",
    "",
    "[方法与结论](README.md) · [机器可读汇总](../results/shape/summary.json)",
    "",
    "除另有说明，基准为同组完整原批重算。变化为均时或相同工作清单总时长的百分比变化，负值更快。95% 区间按来源窗口配对重采样 4000 次，固定种子 721。每模型每窗口的重复测量始终同抽。峰值单位 MiB，时长单位 ms。",
]
for t, v in models:
    lines += [
        "",
        "## " + t + " · 八批窗口",
        "",
        "|路径|每轮调用|每轮总时长|加速|变化与 95% 区间|三轮偏离|预填充 token|峰值|",
        "|---|---:|---:|---:|---|---|---:|---:|",
    ]
    for a, x in v["queue"].items():
        lines.append(
            f"|{names[a]}|{x['calls']}|{x['ms']:.2f}|{x['speed']:.2f}×|{effect(x)}|{x['diffs']}|{x['prefill']}|{x['peak']:.2f}|"
        )
    lines += [
        "",
        "### 窗口扫描",
        "",
        "到达间隔的三列对应模拟得到的平均完成时长，工作时间来自实测。",
        "",
        "|来源批次窗口|调用|偏离|工作时间|同时就绪|间隔 50 ms|间隔 250 ms|",
        "|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for w in v["sweep"]:
        lines.append(
            f"|{w['window']}|{w['calls']}|{w['diff']}|{w['work_ms']:.2f}|"
            + "|".join(f"{x:.2f}" for x in w["mean_completion_ms"])
            + "|"
        )
    lines += [
        "",
        "### 就绪队列 · 每格一条轨迹",
        "",
        "|间隔|策略|调用|工作时间|平均完成时间|P95|偏离|",
        "|---:|---|---:|---:|---:|---:|---:|",
    ]
    for gap, z in v["ready"].items():
        for a, x in z.items():
            lines.append(
                f"|{gap}|{a}|{x['calls']}|{x['work_ms']:.2f}|{x['mean_ms']:.2f}|{x['p95']:.2f}|{x['diff']}|"
            )
lines += [
    "",
    "## 7B · 受控重算",
    "",
    "每组标题为宽度 × 输入 × 输出。预填充量为该组累计处理的 token。活动页为单次最大估算值。容量约束在单独进程执行，其区间没有纳入跨进程漂移。",
]
for k, z in g.items():
    lines += [
        "",
        f"### {k} · {z['count']} 窗口 · {z['targets']} 目标 · {z['unique']} 个不同题号",
        "",
        "|路径|总时长|加速|变化与 95% 区间|偏离|预填充 token|最大活动页|分配峰值|",
        "|---|---:|---:|---|---:|---:|---:|---:|",
    ]
    for a in ("full", "subset", "slot", "half", "reverse", "pack", "fit", "slim"):
        x = z[a]
        lines.append(
            f"|{names[a]}|{x['ms']:.1f}|{x['speed']:.2f}×|{effect(x)}|{x['diff']}|{x['prefill']}|{x['blocks']}|{x['peak']:.2f}|"
        )
lines += [
    "",
    "## 7B · 风险检测后实际执行重算",
    "",
    "总计时使用实测草稿与对应重算之和。分歧的两列分别列出在统一触发清单外、内的偏离数。普通热请求不执行重算；其两列按相同位置分组。各窗口只跑一次。",
]
for k, z in natural.items():
    lines += [
        "",
        f"### {k} · {z['n']} 个请求位置 · {z['triggers']} 个触发",
        "",
        "|路径|总时长|其中重算|含一次建前缀|分歧|未触发行偏离|触发行偏离|",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for a in ("cold", "warm", "draft", "subset", "full", "tight", "lane", "pack"):
        x = z[a]
        prime = (
            0 if a == "cold" else z["warm_prime_ms"] if a == "warm" else z["prime_ms"]
        )
        lines.append(
            f"|{names[a]}|{x['ms']:.2f}|{x['retry_ms']:.2f}|{x['ms'] + prime:.2f}|{x['diff']}|{x['missed']}|{x['retry_diff']}|"
        )
lines += [
    "",
    "## 7B · 分差阈值的离线敏感性",
    "",
    "正例表示整段热草稿与冷参考存在 ID 分歧。TP 是触发且不同，FP 是触发但相同，FN 是未触发却不同。无分母记为 —。仅 1/64 实际调度重算，其他行只评估同一组草稿的检测覆盖，不能推断改变阈值后的延迟或恢复效果。",
    "",
    "|阈值|触发数|TP|FP|FN|召回率|精确率|",
    "|---:|---:|---:|---:|---:|---:|---:|",
]
for point in d["gate_curve"]:
    vals = [str(point[k]) for k in ("tau", "selected", "tp", "fp", "fn")]
    vals.extend(
        "—" if point[k] is None else f"{point[k]:.1%}" for k in ("recall", "precision")
    )
    lines.append("|" + "|".join(vals) + "|")
risk_report.selective()
sv15 = p.read("guard/summary")["service"]


def qachart(stem, title, subtitle, records, notes):
    cols = ["模型", "策略", "偏离", "触发 / 误报", "P95 秒", "峰值 MiB"]
    rows = [
        [
            label,
            kname,
            len(v["errors"]),
            f"{v['triggers']} / {v['fp']}",
            round(v["p95"] / 1000, 3),
            round(v["peak"], 2),
        ]
        for n, label, k, kname in records
        for v in [sv15[n][k]]
    ]

    def paint():
        p.header(title, subtitle)
        table(cols, rows, [27, 199, 440, 557, 732, 856], h=40, fs=18)

    chapter(
        stem,
        paint,
        title,
        subtitle,
        [r"\overline{Q}_{.95}=\frac{1}{4}\sum_{i=1}^{4}L_{i,(76:80)}"],
        notes,
        "results/guard/summary.json",
    )
    lines.extend(
        [
            "",
            "## " + title,
            "",
            subtitle,
            "",
            "|" + "|".join(cols) + "|",
            "|" + "---|" * len(cols),
        ]
    )
    lines.extend("|" + "|".join(map(str, r)) + "|" for r in rows)
    for a, b in notes:
        lines.extend(["", a + "。" + b])


qachart(
    "earlyqa",
    "提前停止能降低排队代价吗？",
    "独立 SQuAD 回放，40 篇文段每篇四问，每策略四轮，每轮 80 个客户端。",
    [
        (n, label, k, lbl)
        for n, label in [("qa05", "0.5B"), ("qa14", "14B AWQ")]
        for k, lbl in [
            ("cold", "全冷"),
            ("native", "普通复用"),
            ("late", "并列全程"),
            ("early", "并列早停"),
        ]
    ],
    [
        (
            "任务",
            "每批四人，输入 320、输出 32。复用 256 个前缀词元。首次并列时整批中止草稿，冷重试后再提交。两模型分别在各自 GPU 上配对比较。",
        ),
        (
            "失败",
            "0.5B 提前停止和完整草稿均留下 5 条偏离。14B 普通复用本身无偏离，不能估计门控召回率。客户端 P95 不能当成服务端吞吐量。",
        ),
    ],
)
qachart(
    "fitqa",
    "缩小缓存池能否换来全面收益？",
    "同一问答子集，标准池 134 块，短请求池 26 块。缩池也把最大上下文改为 384。",
    [
        (n, label, k, lbl)
        for n, label in [
            ("full", "0.5B 标准"),
            ("fit", "0.5B 短池"),
            ("full14", "14B 标准"),
            ("fit14", "14B 短池"),
        ]
        for k, lbl in [("native", "普通复用"), ("adaptive", "校准早停")]
    ],
    [
        (
            "定容",
            "四行每行最多需要六个 64 词元页，额外留两页。使用其他数据集校准的首次分歧间隔。数字按 PyTorch 峰值分配统计，未测整卡总占用。",
        ),
        (
            "边界",
            "同一策略的四轮平均。池配置分进程串行测试，启动次序和负载可能影响计时。短池无法接受长请求。这里测量静态定容，未实现动态迁移。",
        ),
    ],
)


def retry_control():
    arms = p.read("frontier/summary")["http"]["arms"]
    title = "只消除误报，延迟能否回到普通复用水平？"
    subtitle = "同一张 RTX 3070 Laptop，0.5B 问答回放。每组四轮，先随机排序再反序。"
    cols = ["策略", "偏离题数", "重试批", "误报批", "P95 秒", "完成秒"]
    rows = [
        [
            label,
            len(a["errors"]),
            a["triggers"],
            a["false"],
            round(a["p95"] / 1000, 3),
            round(a["span"] / 1000, 3),
        ]
        for k, label in [
            ("native", "普通复用"),
            ("monitor", "仅监测"),
            ("gate", "完整草稿门控"),
            ("oracle", "已知标签过滤"),
        ]
        for a in [arms[k]]
    ]

    def paint():
        p.header(title, subtitle)
        table(cols, rows, [27, 240, 395, 527, 675, 832], h=55, fs=18)

    notes = [
        (
            "口径",
            "160 道旧题共 1280 次回环请求。30 个复用批次去重计数。P95 为每轮 80 人第 76 位耗时的四轮均值。完成秒为最后一人完成时刻的均值。",
        ),
        (
            "限制",
            "用历史标签排除 20 批误报后，P95 比完整门控低 53.42%，但仍比普通复用高 61.87%。此诊断依赖冷路径答案，不能直接部署。",
        ),
    ]
    chapter(
        "oracle",
        paint,
        title,
        subtitle,
        [r"G\leq 1/64\quad\wedge\quad Y_{\rm archived}=1"],
        notes,
        "results/frontier/summary.json",
    )
    lines.extend(
        [
            "",
            "## " + title,
            "",
            subtitle,
            "",
            "|" + "|".join(cols) + "|",
            "|" + "---|" * 6,
        ]
    )
    lines.extend("|" + "|".join(map(str, r)) + "|" for r in rows)
    lines.extend(["", *(b for a, b in notes), ""])


retry_control()


def rowtest():
    arms = p.read("rowtest/summary")["service"]
    title = "只重算高风险行，输出和响应时间会怎样？"
    subtitle = "另一组 160 道问答，四人一批。误报按行统计，计时包括排队和返回。"
    cols = ["方法", "重算行", "误报行", "偏离", "新增", "P95 秒", "峰值 MiB"]
    rows = [
        [
            label,
            int(a["rows"]),
            int(a["false_rows"]),
            len(a["errors"]),
            len(a["new"]),
            round(a["p95"] / 1000, 3),
            round(a["peak"], 2),
        ]
        for k, label in [
            ("cold", "全部冷算"),
            ("native", "普通复用"),
            ("batch", "整批重算"),
            ("rows", "逐行缩批"),
            ("early", "整批早停"),
        ]
        for a in [arms[k]]
    ]

    def paint():
        p.header(title, subtitle)
        table(cols, rows, [25, 190, 325, 454, 555, 685, 825], h=54, fs=18)

    notes = [
        (
            "成本",
            "三个门控都重试 26 批。缩批节省 67 行，仍需 26 次调用。第一轮缩批 P95 为 7.374 秒。只看两次反序轮，缩批为 3.973 秒，整批为 4.661 秒。",
        ),
        (
            "输出",
            "缩批选中全部 5 个偏离，修复 2 个，留下 3 个并新增 5 个。首行答案的词元 F1 对五种方法均为 19.78 分。序列一致性与答案质量需分别衡量。",
        ),
    ]
    chapter(
        "rowtest",
        paint,
        title,
        subtitle,
        [r"N_{\rm final}=N_{\rm native}-N_{\rm fixed}+N_{\rm new}"],
        notes,
        "results/rowtest/summary.json",
    )
    lines.extend(
        [
            "",
            "## " + title,
            "",
            subtitle,
            "",
            "|" + "|".join(cols) + "|",
            "|" + "---|" * 7,
        ]
    )
    lines.extend("|" + "|".join(map(str, r)) + "|" for r in rows)
    lines.extend(["", *(b for a, b in notes), ""])


rowtest()


def repack():
    result = p.read("rowtest/summary")
    counts = result["width"]["counts"]
    title = "四行执行能否恢复缩批后改变的输出？"
    sub = "同一批 37 条已选请求。前四组重放原批次，末组离线跨批拼接。"
    headers = ["冷算控制", "调用数", "比较行数", "偏离数"]
    rows = [
        [label, 26, 37, counts[key]]
        for key, label in [
            ("original", "保留原批"),
            ("rotate", "循环移动所有行"),
            ("replace", "替换未选同伴"),
            ("compact", "仅保留选中行"),
        ]
    ]
    rows.append(
        [
            "跨批拼接，每轮",
            result["packed"][0]["calls"],
            37,
            max(len(x["wrong"]) for x in result["packed"]),
        ]
    )

    def draw():
        p.header(title, sub)
        table(headers, rows, [32, 385, 603, 825], h=52, fs=18)

    notes = [
        (
            "控制",
            "缩批后 8 条偏离全部重现，其中 2 条保持原行号。保持批宽为四时，换位置和替换同伴均无偏离。此处不能单独识别底层算子。",
        ),
        (
            "拼批",
            "37 行另补 3 行，顺序、逆序与两次洗牌均无偏离。四轮重复同一组请求。假设任务已到齐，未计入凑批等待，不据此推断线上加速。",
        ),
    ]
    chapter(
        "repack",
        draw,
        title,
        sub,
        [r"C=\lceil 37/4\rceil=10"],
        notes,
        "results/rowtest/summary.json",
    )
    lines.extend(
        [
            "",
            "## " + title,
            "",
            sub,
            "",
            "|" + "|".join(headers) + "|",
            "|" + "---|" * 4,
        ]
    )
    lines.extend("|" + "|".join(map(str, r)) + "|" for r in rows)
    lines.extend(["", *(b for a, b in notes), ""])


repack()


def queue_panels():
    values = p.read("dispatch/summary")["service"]

    def panel(key, title, subtitle, labels, rows, xs, formula, notes):
        def draw():
            p.header(title, subtitle)
            table(labels, rows, xs, h=min(57, 370 // (len(rows) + 1)), fs=18)

        chapter(
            key,
            draw,
            title,
            subtitle,
            [formula],
            notes,
            "results/dispatch/transfer22.json"
            if key == "serve22"
            else "results/dispatch/ablation21.json"
            if key.endswith("21")
            else "results/dispatch/frontier20.json"
            if key == "audit20"
            else "results/dispatch/scale.json"
            if key.endswith("19")
            else "results/dispatch/summary.json",
        )
        lines.extend(
            [
                "",
                "## " + title,
                "",
                subtitle,
                "",
                "|" + "|".join(labels) + "|",
                "|" + "---|" * len(labels),
            ]
        )
        lines.extend("|" + "|".join(map(str, r)) + "|" for r in rows)
        for a, b in notes:
            lines.extend(["", a + "。" + b])

    panel(
        "queue18",
        "满宽拼批能否降低实际等待？",
        "每轮 80 个 HTTP 客户端，四轮均值。重试调用按轮计，偏离按 160 个独立题号去重。",
        ["方案", "重试调用", "选中行", "等待 P95 ms", "响应 P95 秒", "偏离"],
        [
            [
                label,
                a["calls"],
                a["size"] if k.startswith("p") else "—",
                round(a["wait95"], 1) if k.startswith("p") else "—",
                round(a["p95"] / 1000, 3),
                len(a["errors"]),
            ]
            for k, label in [
                ("cold", "全冷"),
                ("native", "普通复用"),
                ("early", "整批早停"),
                ("p0", "立即补齐"),
                ("p5", "5 ms"),
                ("p20", "20 ms"),
                ("p50", "50 ms"),
                ("p300", "300 ms"),
                ("p700", "700 ms"),
            ]
            for a in [values["queue"][k]]
        ],
        [26, 193, 354, 486, 705, 899],
        r"\lceil m/4\rceil\leq C\leq m",
        [
            (
                "服务",
                "新一组 SQuAD 文段。完成草稿后直接返回未报警行，其他请求进入先进先出队列。最多拼四行，未凑齐时复用第一条已到达的输入补位，使用不同缓存命名空间。",
            ),
            (
                "限制",
                "等待从草稿完成算到重试启动。GPU 调用不能中途抢占，正预算仍可能超时。回环并发采用固定的原始四人分组，不能替代生产环境连续批处理。",
            ),
        ],
    )
    panel(
        "reserve18",
        "预留下一次执行时间能否减少超时？",
        "每轮 80 人，两轮均值。78 页，最大上下文 384。P95 为客户端耗时。",
        ["策略", "重试调用", "超时行", "等待 P95 ms", "P95 秒", "偏离"],
        [
            [
                label,
                v["calls"],
                v["over"],
                round(v["wait95"], 2),
                round(v["p95"] / 1000, 3),
                len(v["errors"]),
            ]
            for k, label in [
                ("native", "普通复用"),
                ("p50", "50 ms"),
                ("a50", "50 ms 预留"),
                ("p700", "700 ms"),
                ("a700", "700 ms 预留"),
            ]
            for v in [values["reserve"][k]]
        ],
        [22, 239, 404, 538, 759, 902],
        r"L=1.15\max_{i\in\mathrm{last}\ 4}t_i",
        [
            (
                "预留",
                "预算余额小于最近四次草稿最大用时的 1.15 倍时提前补齐。系数未经跨日调优。减少等待可能增加调用，不能保证严格截止时间。",
            ),
            (
                "口径",
                "超时行按每次选中请求的实际等待与预算比较。未报警请求不参与重试等待分位数。相同题目重复执行不增加独立样本量。",
            ),
        ],
    )
    panel(
        "samegpu18",
        "在同一张 GPU 上拆分显存与参考路径",
        "全部限制为 384 词元。峰值按 PyTorch 分配计量，偏离按题号去重。",
        ["模型与模式", "策略", "页数", "峰值 MiB", "P95 秒", "自身冷", "默认冷"],
        [
            [
                label,
                policy,
                78 if n == "short" else 134,
                round(v["peak"], 2),
                round(v["p95"] / 1000, 3),
                len(v["errors"]),
                len(v["vs_default"]),
            ]
            for n, label in [
                ("queue", "Qwen"),
                ("short", "Qwen 短池"),
                ("bi", "Qwen BI"),
                ("smol", "Smol"),
            ]
            for k, policy in [("native", "普通复用"), ("p700", "700 ms")]
            if k in values[n]
            for v in [values[n][k]]
        ],
        [24, 220, 365, 459, 628, 761, 887],
        r"M_{\rm pool}\propto N_{\rm pages}",
        [
            (
                "基线",
                "BI 为实跑的 vLLM 批次不变模式。分别比较同一模式的冷输出和该模型默认冷输出。两个模型不互作数值参考。",
            ),
            (
                "局限",
                "标准池四轮，其余各两轮。不同配置分进程运行。没有测量整卡总显存，也没有热迁移或动态缩池。",
            ),
        ],
    )

    large = p.read("dispatch/scale")
    panel(
        "lane19",
        "只补齐批宽，为什么还会改错答案？",
        "7B AWQ 同组 160 题。每块访问一次，P95 和重算次数为两块均值。新增指原本一致、干预后不同。",
        ["调度规则", "重算次数", "响应 P95 秒", "偏离", "新增", "超时行"],
        [
            [
                name,
                a["calls"],
                round(a["p95"] / 1000, 3),
                len(a["errors"]),
                len(a["introduced"]),
                a["over"] if k.startswith(("p", "l")) else "—",
            ]
            for k, name in [
                ("cold", "全冷"),
                ("native", "普通复用"),
                ("early", "整批早停"),
                ("p700", "紧凑 700 ms"),
                ("l700", "原位 700 ms"),
                ("p2500", "紧凑 2500 ms"),
                ("l2500", "原位 2500 ms"),
            ]
            for a in [large["service"]["lane7"][k]]
        ],
        [26, 246, 443, 654, 778, 894],
        r"C_{\rm lane}\geq\max_j m_j\geq\lceil \sum_jm_j/4\rceil",
        [
            (
                "干预",
                "对 7 条报警分别旋转整批及复制单条。11 号移到前三个槽位均偏离，39 号移到第三个槽位偏离。紧凑策略延长等待后将 39 号移到该位置。原位策略保留各自槽位。",
            ),
            (
                "成本",
                "每次调用的每个位置仅能服务一条请求。首块五条报警中四条占用相同位置，至少重算四次。超时行按每块平均超过软等待目标的行数计算。",
            ),
        ],
    )
    panel(
        "hold19",
        "冻结调度规则后，在新题上复核",
        "随后 40 个合格文段，共 160 个新题号。两块各 80 个回环 HTTP 客户端，固定四行。每项使用 78 页。",
        ["方式", "重算次数", "响应 P95 秒", "偏离", "新增", "峰值 MiB"],
        [
            [
                name,
                a["calls"],
                round(a["p95"] / 1000, 3),
                len(a["errors"]),
                len(a["introduced"]),
                round(a["peak"], 2),
            ]
            for k, name in [
                ("cold", "全冷"),
                ("native", "普通复用"),
                ("p700", "紧凑 700 ms"),
                ("l700", "原位 700 ms"),
                ("l2500", "原位 2500 ms"),
            ]
            for a in [large["holdout"][k]]
        ],
        [26, 240, 411, 626, 725, 826],
        r"\Delta M=(134-78)\times 3.5=196\ {\rm MiB}",
        [
            (
                "容量",
                "另在原题上将 134 页改为 78 页，峰值分配下降 196 MiB。普通复用同样获益，不能归因于原位调度。上下文上限为 384，输入 320，生成 32 步。",
            ),
            (
                "基准",
                "原题首块 80 条上，批次不变模式的热输出与自身冷路径一致，两者与默认冷路径均有 5 条不同。首访有编译影响。两块不足以推断稳定的生产尾延迟。",
            ),
        ],
    )

    panel(
        "post19",
        "提高阈值能否补回漏检？",
        "同一批 160 道新题，看过漏检后将分差阈值提高一倍。结果仅用于敏感性分析。",
        ["方式", "重算次数", "响应 P95 秒", "偏离", "新增", "峰值 MiB"],
        [
            [
                name,
                a["calls"],
                round(a["p95"] / 1000, 3),
                len(a["errors"]),
                len(a["introduced"]),
                round(a["peak"], 2),
            ]
            for k, name in [
                ("cold", "全冷"),
                ("native", "普通复用"),
                ("early", "整批早停"),
                ("p2500", "紧凑 2500 ms"),
                ("l2500", "原位 2500 ms"),
            ]
            for a in [large["posthoc"][k]]
        ],
        [26, 240, 411, 626, 725, 826],
        r"\min_t g_t\leq 1/32",
        [
            (
                "起因",
                "在原阈值 1/64 下，新题中第 87 号在第四步发生分歧，最小间隔为 1/32。第 74 号原本一致，在紧凑重算中从第三个位置改到第二个位置后偏离。编号从零开始。",
            ),
            (
                "限制",
                "提高阈值后复用同一题集。全冷和普通复用的词元序列均已与前轮逐一核对。不同进程的耗时有波动。阈值是否可以迁移到其他请求，仍需新数据验证。",
            ),
        ],
    )

    other = p.read("dispatch/frontier20")["queue"]
    panel(
        "audit20",
        "新题没有偏离，误报的代价有多大？",
        "另 160 道新题，冻结 1/32。每块 80 个客户端，四行预分组，共 800 次回环 HTTP。",
        ["策略", "重算次数", "响应 P95 秒", "偏离", "超时行", "峰值 MiB"],
        [
            [
                name,
                a["calls"],
                round(a["p95"] / 1000, 3),
                len(a["errors"]),
                a["over"] if k.startswith(("p", "l")) else "—",
                round(a["peak"], 2),
            ]
            for k, name in [
                ("cold", "全冷"),
                ("native", "普通复用"),
                ("early", "整批早停"),
                ("p2500", "紧凑 2500 ms"),
                ("l2500", "原位 2500 ms"),
            ]
            for a in [other[k]]
        ],
        [26, 242, 420, 629, 728, 836],
        r"13-8=(9-6)+(4-2)",
        [
            (
                "误报",
                "普通复用本已一致。选中 21/120 条复用请求，全部冗余。原位调度的 P95 高出 50.05%。重算与超时按每块均值，超时仅指超过软等待目标。",
            ),
            (
                "分解",
                "原位与紧凑策略累计调用 13 次和 8 次。其中 3 次差距由离线最少调用数决定，另 2 次来自两种策略超出各自下限的差值。不能据此分解延迟或推断召回率。",
            ),
        ],
    )

    ab = p.read("dispatch/ablation21")
    panel(
        "cross21",
        "提高阈值能否跨模型改善检出？",
        "同 160 题，每组 120 条复用，两个到达块各正反执行一次。P95 取四次访问均值，单位为秒。",
        ["模型", "阈值", "选中", "冗余", "漏检", "普通", "紧凑", "原位"],
        [
            [
                label,
                "1/" + d,
                len(v["selected"]),
                len(v["redundant"]),
                len(v["missed"]),
                *[
                    round(v["arms"][k]["p95"] / 1000, 3)
                    for k in ("native", "p700", "l700")
                ],
            ]
            for model, label in [("q", "Qwen 0.5B"), ("s", "Smol 135M")]
            for d in ("64", "32")
            for v in [ab["service"][model][d]]
        ],
        [25, 205, 322, 423, 531, 644, 763, 882],
        r"F_{1/64}\subseteq F_{1/32}",
        [
            (
                "结论",
                "普通复用在两个模型各有 7 条和 5 条偏离。两种调度都恢复全部。提高阈值只新增 15 和 22 条冗余报警。本组使用固定 700 毫秒目标。",
            ),
            (
                "边界",
                "Qwen 用 78 页，Smol 用 134 页。同一模型逐题核对普通和冷输出。跨模型分词不同，未截断文段。相同题号曾用于 7B，不能视作独立新问题。",
            ),
        ],
    )
    panel(
        "protect21",
        "小缓存池如何保留下一批的可复用前缀？",
        "SmolLM2，1/32。重算占用新页。每个四轮组内，下一次复用前最多允许插入一次重算。",
        ["规则", "页数", "重算次", "超时行", "P95 秒", "峰值 MiB", "偏离"],
        [
            [
                label,
                pages,
                x["calls"],
                x["over"],
                round(x["p95"] / 1000, 3),
                round(x["peak"], 2),
                len(x["errors"]),
            ]
            for pages, data in [
                (134, ab["service"]["s"]["32"]["arms"]),
                ("134*", ab["wide"]),
                ("78*", ab["protect"]),
            ]
            for k, label in [("native", "普通复用"), ("p700", "紧凑"), ("l700", "原位")]
            for x in [data[k]]
        ],
        [26, 201, 316, 458, 589, 720, 910],
        r"N_{\rm retry}(D_i,D_{i+1})\leq 1",
        [
            (
                "反例",
                "无保护的 78 页原位运行两次中断。复测中本应各命中 256 词元，实际为 0、128、128、128。两次失败均保留，不计算完整延迟。",
            ),
            (
                "权衡",
                "星号表示限制连续重算。分进程测试，不能排除运行波动。超时行指每轮超过软等待目标的平均请求数。未证明任意到达条件下均能保护前缀。",
            ),
        ],
    )

    t = p.read("dispatch/transfer22")["service"]
    panel(
        "serve22",
        "直接恢复投影能省去重算队列吗？",
        "160 个新问题，同一题集两种架构。每列时延为四次客户端 P95 的均值，单位毫秒。",
        ["策略", "Qwen 0.5B", "偏离", "Smol 135M", "偏离"],
        [
            [
                label,
                round(t["q"][k]["p95"]),
                len(t["q"][k]["errors"]),
                round(t["s"][k]["p95"]),
                len(t["s"][k]["errors"]),
            ]
            for k, label in [
                ("cold", "全冷"),
                ("native", "普通复用"),
                ("early", "早停"),
                ("p700", "紧凑"),
                ("l700", "原位"),
                ("down", "下投影"),
                ("od", "两类投影"),
                ("total", "全投影"),
            ]
        ],
        [27, 235, 463, 616, 865],
        r"N=160\times 8\times 2\times 2=5120",
        [
            (
                "反例",
                "两类投影在 Qwen 上偏离清零，在 Smol 上仅修复一条并新增三条。两种队列均漏掉 Smol 第 134 号请求。该请求最小分差为 1/32。",
            ),
            (
                "收益",
                "全投影对两个模型均无偏离。相对普通复用，Qwen 慢 20.86%，Smol 快 4.34%，后者仅四次中的两次较快。各模型内峰值分配相同。",
            ),
        ],
    )


queue_panels()

finish("selective_zh.pdf", "研究二 · 批次形状感知的选择性重算", lines)
