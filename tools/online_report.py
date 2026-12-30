"""Build the batch risk report using archived measurements only."""

from shape_common import chapter, finish, p, prepare, table

prepare("01_evidence/online")
d = p.read("online/summary")
models = {"7b": "Qwen 7B", "q05": "Qwen 0.5B", "smol": "Smol 135M"}
refs = ["hot", "adaptive", "gate", "bi"]


def num(m, k):
    return len(d[m]["cost"][k]["bad"])


def total(k):
    return sum(num(m, k) for m in models)


def choices(m):
    return d[m]["gates"]["calibrated"]


def grid():
    p.header(
        "274 个新题，三种模型",
        "偏离按完整 32 步生成计数。前四列比较默认冷答案，最右列使用不变模式自己的冷答案。",
    )
    table(
        ["模型", "普通热", "补行", "门控", "不变模式", "模式内"],
        [
            [t] + [num(m, k) for k in refs] + [d[m]["cost"]["bi"]["within"]]
            for m, t in models.items()
        ],
        [42, 270, 413, 533, 654, 834],
        138,
        62,
        19,
    )
    p.txt(
        43,
        445,
        "三款模型使用同一批问题。822 个模型与问题组合不能解释为 822 个独立问题。",
        17,
        p.M,
    )


chapter(
    "online",
    grid,
    "局部数值改善能否保护整条输出？",
    "研究一续篇   /   新问题集、有限样本风险上界与全批回退   /   FP16，贪心，单卡 vLLM。",
    [],
    [
        (
            "先检验最终输出",
            f"上轮局部异常组合减少 73.36%，但 7B 出现两个新偏离。本轮普通热路径偏离 {total('hot')} 条，投影补行偏离 {total('adaptive')} 条，风险门控偏离 {total('gate')} 条。",
        ),
        (
            "校准与留出分开",
            "排除与原测试集完全相同的问题。先以 49 批 182 题校准，再冻结阈值并测试 71 批 274 题。旧题 450 与 937 单独复测，不参与统计。",
        ),
    ],
    "results/online/summary.json",
)


def risk():
    p.header(
        "按批次计算风险，原批宽重跑",
        "阈值取校准集所有首次偏离步的最大热分差。误触发表示该批热草稿全部正确仍触发。",
    )
    rows = [
        [
            t,
            d[m]["budget"],
            d[m]["cal_batches"],
            choices(m)["triggers"],
            choices(m)["false"],
            choices(m)["miss"],
        ]
        for m, t in models.items()
    ]
    table(
        ["模型", "阈值", "校准偏离批", "重跑批", "误触发", "漏掉批"],
        rows,
        [38, 244, 402, 591, 723, 850],
        134,
        60,
        18,
    )
    p.txt(
        41, 440, "漏掉批只计含有错误却未触发的批次。重跑本身的偏离需另行核对。", 18, p.M
    )


chapter(
    "risk",
    risk,
    "哪些风险可以在提交前控制？",
    "每步仅记录前两名分数差。整段生成结束后，在结果返回前判断。任一行触发就用新缓存盐重算原批。",
    [
        r"T=\max_{b\leq 49}S_b,\quad S_b=\max\left(\{0\}\cup\{\gamma_{i,d_i}:d_i<\infty,\ i\in b\}\right)",
        r"\Pr(\mathrm{error\ and\ no\ alarm})\leq\Pr(S_{50}>T)\leq 1/50",
    ],
    [
        (
            "排序证明",
            "若未触发却有偏离，首次偏离步的差距必大于阈值。50 个可交换位置只有一个可能取严格唯一最大值，因此下一批漏放错误的边际概率至多 2%。",
        ),
        (
            "适用范围",
            "该上界不保证单条正确，不能理解为正例漏检率。还需计入触发后冷重跑失败的风险。硬件争用和输入分布改变可能破坏可交换性。",
        ),
    ],
    "examples/online_audit.py",
)


def costs():
    p.header(
        "同为 144 页时，重算成本由谁承担？",
        "每项时间为 71 批同步请求之和，单位为秒。显存是门控相对普通热复用的分配峰值变化。",
    )
    rows = []
    for m, t in models.items():
        a = d[m]["cost"]
        rows.append(
            [t]
            + [f"{a[k]['ms'] / 1000:.2f}" for k in ["hot", "watch", "gate", "cold"]]
            + [f"{a['gate']['peak'] - a['hot']['peak']:+.1f}"]
        )
    table(
        ["模型", "普通热", "监控草稿", "含重跑", "直接冷", "显存 MiB"],
        rows,
        [41, 260, 396, 560, 696, 834],
        130,
        64,
        18,
    )
    p.txt(
        42,
        454,
        "预热与策略建表另报。大池对照采用 304 页。缩小池容量的收益不能归给检测器。",
        17,
        p.M,
    )


chapter(
    "costs",
    costs,
    "与冷运行和普通热复用分别比较",
    "主试验在同一引擎内按批交错执行。304 页和不变模式另起引擎。共享设备计时只反映该轮负载。",
    [
        r"C_{\rm gate}=C_{\rm monitored}+C_{\rm decision}+\mathbf{1}_{\rm alarm} C_{\rm retry}"
    ],
    [
        (
            "资源结论",
            "没有证据支持所有模型同时加速、降低显存和完全复现旧参考。峰值为 PyTorch 已分配值，不含驱动的所有开销，门控保留整批缓冲。",
        ),
        (
            "为什么需要直接冷基线",
            "在重算频繁的场景，先热后冷可能比直接冷跑更贵。按长度选择直接冷或门控只能用校准集估计，测试集不能反过来调节规则。",
        ),
    ],
    "examples/online_gate.py",
)


def replay():
    p.header(
        "风险与开销的敏感性分析",
        "每格为实际记录中需要保留的重算批数及最终偏离条数。每个模型 71 批，274 条。",
    )
    table(
        ["模型", "2%", "4%", "6%", "10%", "20%"],
        [
            [t] + [f"{a['calls']} / {len(a['bad'])}" for a in d[m]["frontier"]]
            for m, t in models.items()
        ],
        [42, 252, 405, 556, 711, 860],
        138,
        60,
        18,
    )
    p.txt(
        42,
        435,
        "所列百分比为事先固定一个秩时的条件性边际上界。各点按记录回放，不能当作独立上线测试。",
        17,
        p.M,
    )


chapter(
    "rank",
    replay,
    "放宽漏放风险能减少多少重算？",
    "只适合缓冲输出。错误批取整段最小热分差，正确批记为负一。校准批第 k 大值决定是否触发。",
    [r"\Pr\{\mathrm{error\ and\ no\ alarm}\}\leq k/50"],
    [
        (
            "回放边界",
            "只删去原记录中不再触发的重算。没有假设未测请求重跑后必然正确，也没有重新执行整个服务队列。该策略允许在首次错误之后报警。",
        ),
        (
            "下一步",
            "固定风险预算，在独立的真实流量、长回答和隔离显卡上重复比较。应优先测能否在提交前验证局部候选，且固定验证路径本身必须与目标冷参考一致。",
        ),
    ],
    "01_evidence/online/README.md",
)
lines = [
    "# 请求级风险与开销",
    "",
    "所有时间为 ms。完整输出与本模式参考的差异在模式内列。偏离列统一使用 144 页普通冷参考。配对时间变化 % 的三元组是估计值、95% 下限、上限。",
    "",
]


def detail(headers, rows):
    lines.extend(["|" + "|".join(headers) + "|", "|" + "---|" * len(headers)])
    lines.extend("|" + "|".join(map(str, row)) + "|" for row in rows)
    lines.append("")


detail(
    ["旧题", "冷、热、补行复现", "首次不同步（0 相同）", "回退", "最终匹配旧冷"],
    [[x["key"], x["repeat"], x["first"], x["fired"], x["exact"]] for x in d["targets"]],
)
labels = {
    "cold": "普通冷",
    "hot": "普通热",
    "gate": "提交前门控",
    "watch": "仅监控草稿",
    "adaptive": "投影补行",
    "bi": "不变热",
    "bi_cold": "不变冷",
    "wide": "304 页热",
    "wide_cold": "304 页冷",
}
for m, t in models.items():
    r = d[m]
    lines.extend(
        [
            "## " + t,
            "",
            f"首次分歧预算 {r['budget']}，校准偏离 {r['cal_errors']} 条。补行建表耗时 {r['profile_ms']:.2f} ms。带监控草稿相对普通热改变 {r['monitor_drift']} 条。回退后不匹配 {r['retry_drift']} 条。门控新增偏离题号 {r['introduced']}。",
            "",
        ]
    )
    detail(
        [
            "条件",
            "偏离",
            "模式内",
            "合计",
            "热身",
            "P95",
            "峰值 MiB",
            "相对热变化 %",
            "偏离题号",
        ],
        [
            [
                labels[k],
                len(z["bad"]),
                z["within"],
                z["ms"],
                z["prime"],
                z["p95"],
                z["peak"],
                z["delta"],
                z["bad"],
            ]
            for k, z in r["cost"].items()
        ],
    )
    detail(
        [
            "阈值规则",
            "阈值",
            "触发批",
            "误报批",
            "漏掉批",
            "至少一行首次分歧分差超过阈值的触发批",
        ],
        [
            [k, v["t"], v["triggers"], v["false"], v["miss"], v["late"]]
            for k, v in r["gates"].items()
        ],
    )
    detail(
        ["整段秩", "分差", "上界", "重试批", "误报批", "漏掉批", "偏离数", "回放 ms"],
        [
            [
                x["rank"],
                x["threshold"],
                x["bound"],
                x["calls"],
                x["false"],
                x["miss_batches"],
                len(x["bad"]),
                x["replay_ms"],
            ]
            for x in r["frontier"]
        ],
    )
    a = r["routing"]
    lines.extend(
        [
            f"校准成本路由回放。各长度策略 {a['arms']}，直接冷运行 {a['direct']} 批，合计 {a['ms']} ms，偏离 {len(a['bad'])} 条。门控相对 304 页热复用耗时变化及区间为 {r['paired']}%。",
            "",
        ]
    )


def proof():
    p.header(
        "选中 Smol 的低成本变体，再启动一次独立引擎",
        "同一批题目，按校准集整段最小分差取最大值。两轮各有自己的热复用基线。",
    )
    a = d["smol"]
    q = d["confirmation"]
    table(
        ["规则", "阈值", "重算批", "偏离", "热复用秒", "门控秒"],
        [
            [
                "首次分歧",
                a["budget"],
                a["retries"],
                num("smol", "gate"),
                round(a["cost"]["hot"]["ms"] / 1000, 3),
                round(a["cost"]["gate"]["ms"] / 1000, 3),
            ],
            [
                "整段秩一",
                q["t"],
                q["retries"],
                len(q["bad"]),
                round(q["hot_ms"] / 1000, 3),
                round(q["gate_ms"] / 1000, 3),
            ],
        ],
        [42, 231, 405, 531, 649, 837],
        137,
        67,
        18,
    )
    p.txt(
        41, 416, "重算减少 64.44%。新规则在复测时仍比同轮普通热运行慢 39.56%。", 19, p.M
    )


chapter(
    "confirm",
    proof,
    "少重算 29 批，为什么仍然更慢？",
    "在主实验结束后按回放中的现象选择复测。没有把同题复测计为另一份独立样本。",
    [],
    [
        (
            "收益取决于参照",
            "降低开销的参照是原始门控。新方案仍需监控，并在 16 批中重新预填充和解码。时间比较以同轮热复用为准，不能把跨轮机器负载变化计为算法收益。",
        ),
        (
            "如何判断研究价值",
            "上轮补行修复 4 条又新增 2 条，本轮修复 8 条又新增 10 条。更有支撑的研究发现是误差如何改变决策以及控制它需要付出多少代价。",
        ),
    ],
    "results/online/smol-rank.json",
)
finish("online_zh.pdf", "KV 复用的批次风险与回退成本", lines)
