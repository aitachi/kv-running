"""Render the local verification measurements. Run decision_audit first."""

from shape_common import chapter, finish, p, prepare, table

prepare("01_evidence/local")
d = p.read("decision/summary")
models = {"7b": "Qwen 7B", "q05": "Qwen 0.5B", "smol": "Smol 135M"}
arms = {
    "hot": "普通热",
    "watch": "只监控",
    "early": "前两层",
    "late": "末两层",
    "local": "直接改写",
    "combined": "末层＋改写",
    "react": "末页复核",
    "guard": "整批冷回退",
    "bi": "批不变热",
    "cold": "默认冷",
}
src = "results/decision/summary.json"


def total(k, key="n"):
    return sum(v[k][key] for v in d.values())


def lsum(key):
    return total("legacy", key)


def label(a, b):
    return f"{a}/{b}"


def grid():
    p.header(
        "同一冷参考下，多少条生成发生变化？",
        "三模型各 96 条，固定生成 32 步。任一位置 ID 不同算一条偏离。条形长度表示偏离条数。",
    )
    x0 = 228
    for j, k in enumerate(
        ("hot", "early", "late", "local", "combined", "react", "guard", "bi")
    ):
        y = 142 + j * 49
        p.txt(38, y, arms[k], 19, p.N)
        x = x0
        for m, c in zip(models, [p.B, p.T, p.O]):
            n = d[m][k]["n"]
            if n:
                w = 620 * n / max(total(a) for a in arms)
                p.box(x, y - 14, w, 28, c)
                p.txt(x + w / 2, y, n, 16, p.W, "center", True)
                x += w
        p.txt(x + 14, y, total(k), 19, p.N, bold=True)
    for i, (name, c) in enumerate(zip(models.values(), [p.B, p.T, p.O])):
        p.box(540 + i * 148, 505, 14, 14, c)
        p.txt(560 + i * 148, 512, name, 16, p.M)


chapter(
    "overview",
    grid,
    "候选分数算准了，能否还原冷输出？",
    "研究一   /   数值验证与修复   /   三个模型 · 三类输入 · 90 个批次",
    [r"D_i=\mathbf{1}\{\exists\,t\leq 32:\ y_{i,t}\ne y^{\rm cold}_{i,t}\}"],
    [
        (
            "参照决定结论",
            f"普通热复用偏离 {total('hot')} 条。直接按高精度分数改写后偏离 {total('local')} 条。追加末页复核后偏离 {total('react')} 条。批不变模式切换到自身的冷参考后偏离 {sum(x['bi_within'] for x in d.values())} 条。",
        ),
        (
            "适用范围",
            "7B 运行在 RTX 3090，两个小模型运行在 RTX 3070 Laptop。每个模型内锁定硬件。输入为数学、阅读和代码片段，统计生成一致性，不评判答案质量。",
        ),
    ],
    src,
)


def legacy():
    p.header(
        "重访历史 213 批，区分复核与实际改写",
        "分子是原热输出整批正确的批数，分母是该阶段发生的批数。最右列是最终偏离的请求数。",
    )
    fields = [
        ("old_false", "old_actions"),
        ("false_scans", "scans"),
        ("false", "actions"),
    ]
    rows = []
    for m, name in models.items():
        z = d[m]["legacy"]
        rows.append(
            [name]
            + [label(z[a], z[b]) for a, b in fields]
            + [len(z["base"]), len(z["local"])]
        )
    rows.append(
        ["合计"]
        + [label(lsum(a), lsum(b)) for a, b in fields]
        + [sum(row[-2] for row in rows), sum(row[-1] for row in rows)]
    )
    table(
        ["模型", "旧报警", "候选复核", "改写", "原偏离", "现偏离"],
        rows,
        [42, 240, 392, 572, 703, 840],
        135,
        58,
        19,
    )
    p.txt(
        40,
        471,
        "原门控重跑了 144 批。复核和改写都没有冷重算，仍需支付监控与候选打分开销。",
        18,
        p.M,
    )


chapter(
    "legacy",
    legacy,
    "误触发率要用同一分母",
    "同题复测保留原先的冷参考。按批衡量误报，按请求核对新增和修复。",
    [
        r"\mathrm{FDP}=\frac{124}{144}=86.11\%,\qquad \mathrm{FPR}=\frac{124}{193}=64.25\%"
    ],
    [
        (
            "同题重跑",
            f"本轮热输出与存档相差 {lsum('drift')} 条。候选检查的误报占比为 {100 * lsum('false_scans') / lsum('scans'):.2f}%。改写仅触及 {lsum('actions')} 批，漏过 {lsum('miss')} 个含错批次。",
        ),
        (
            "代价与收益",
            f"在 822 个模型与题号组合中，直接改写修复 {sum(len(x['legacy']['fixed']) for x in d.values())} 条，新增 {sum(len(x['legacy']['added']) for x in d.values())} 条。减少介入不能单独证明判别能力提升。",
        ),
    ],
    src,
)


def flow():
    p.header(
        "每个生成步怎样处理候选？",
        "仅在单卡、无偏置 FP16 输出头上测试。门限沿用历史校准值，新域无覆盖率承诺。",
    )
    for j, (left, right) in enumerate(
        [
            ("① 读取前三名分数", "分差过大或第二、三名并列时保留原选择"),
            ("② 取两行输出权重与当前隐藏向量", "先在 FP32 对两组逐元乘积做差并归约"),
            (
                "③ 绝对分差是否超过误差界？",
                "超过即返回符号，否则升至 FP64，再不确定则精确求和",
            ),
            ("④ 发现排序反转", "直接改写组替换候选，复核组保留草稿并停止后续检查"),
            (
                "⑤ 复核组重跑末页与生成段",
                "同一行、相同历史且同一步支持替代项才接受该行",
            ),
        ]
    ):
        y = 127 + j * 78
        p.box(27, y, 353, 60, p.N if j != 2 else p.T)
        p.txt(43, y + 30, left, 17, p.W, width=324)
        p.box(389, y, 581, 60, p.S)
        p.txt(408, y + 30, right, 18, p.N, width=555)


chapter(
    "flow",
    flow,
    "提前终止的证明只覆盖一对候选",
    "设 A 为两组乘积绝对值之和，d 为隐藏维度，u 为单位舍入误差。",
    [
        r"\Delta=\sum_{i=1}^d(h_i w_{ai}-h_i w_{bi}),\quad \gamma_k=ku/(1-ku)",
        r"|\widehat\Delta-\Delta|\leq\gamma_d A\leq\frac{\gamma_d\widehat A}{1-\gamma_{2d}}<4du\widehat A\quad(A>0)",
    ],
    [
        (
            "推导条件",
            "有限 FP16 乘积可由 FP32 精确表示。差与求和的路径最多经历 d 次舍入，正质量的路径不超过 2d 次。d 不超过 8192。零质量进入整数分支。",
        ),
        (
            "终止对象",
            f"共 {total('local', 'calls')} 次局部验证，其中 {sum(v['local']['levels']['32'] for v in d.values())} 次止于 FP32。CPU 的 640 个构造样例通过整数对照。提前停止的是精度升级，仍需生成后续词。",
        ),
    ],
    "examples/decision_math.py",
)


def cases():
    p.header(
        "同一道数学输入，两次不同的排序冲突",
        "math-84 首次偏离时两个候选包含冷参考。Δ 为热首选减去冷选择的精确目标分差。",
    )
    table(
        ["模型", "步", "热 ID", "冷 ID", "计算分差", "误差上界"],
        [
            ["Qwen 7B", 31, 12026, 220, "+0.011986", "3.19e-10"],
            ["Qwen 0.5B", 17, 17, 16, "+0.003138", "5.17e-11"],
        ],
        [40, 238, 325, 470, 596, 789],
        146,
        72,
        19,
    )
    p.txt(
        41,
        413,
        "两次误差上界都远小于正分差。继续提高热输出头的计算精度不会翻转这两对候选。",
        18,
        p.M,
    )
    p.txt(
        41,
        465,
        "参考路径还可能改变隐藏状态与最终舍入，当前数据无法分离这两项贡献。",
        18,
        p.M,
    )


chapter(
    "cases",
    cases,
    "一个反例如何限定理论结论",
    "FP64 的数值界向上取整展示。相同步之前的生成历史完全相同。",
    [r"|\Delta_c-\widehat\Delta_h|\leq B_h+\|w_a-w_b\|_2\,H+R_c"],
    [
        (
            "何时可以证明冷排序",
            "若 H 覆盖冷、热隐藏向量的距离，R 覆盖冷输出头两个分数的总舍入残差，利用三角不等式与柯西不等式即可得到上式。还需排除所有未检查的候选。",
        ),
        (
            "缺失量",
            "在线只测得热路径的局部界 B。对 H 或 R 代入历史最大值无法提供确定性保证。按层补行改变部分投影的矩阵行数，并不能恢复原有隐藏向量。",
        ),
    ],
    src,
)


def speed():
    p.header(
        "相对于各自同轮普通热复用的总耗时变化",
        "单位为百分比。负值代表更快。启动、形状探测与预热不计入已驻留请求，触发的重跑计入。",
    )
    table(
        ["策略"] + list(models.values()),
        [
            [name] + [f"{d[m][k]['delta'][0]:+.2f}%" for m in models]
            for k, name in arms.items()
            if k != "hot"
        ],
        [42, 356, 563, 780],
        124,
        39,
        17,
    )


chapter(
    "time",
    speed,
    "少做预填充能节约多少时间？",
    "每模型 30 批，批内随机策略顺序。批不变模式单独启动，末页复核另设同轮热基准。",
    [r"T_{\rm retry}=T_{\rm monitored}+\mathbf{1}_{\rm trigger}T_{\rm replay}"],
    [
        (
            "算量口径",
            f"整批冷回退重算 {total('guard', 'extra_prefill'):,} 个输入位置。末页复核重算 {total('react', 'extra_prefill'):,} 个位置。两种方法触发条件不同，后者还需额外解码 32 步，不能把位置数之比当作加速倍数。",
        ),
        (
            "可复核范围",
            "计时覆盖同步的引擎生成调用和监控，排除客户端、排队及最终列表拼接。跨进程受背景负载影响。明细给出按批配对自助区间，单次时间不能代表部署吞吐。",
        ),
    ],
    src,
)


def verify():
    p.header(
        "只有另一条执行路径支持改写，才发布新行",
        "每次只重新预填充最后 64 个位置，仍经过全部层。末两层按探测计划选择是否补行。",
    )
    table(
        ["模型", "重跑批", "误触批", "漏批", "补行批", "采纳行", "偏离"],
        [
            [name]
            + [
                d[m]["react"][k]
                for k in ("actions", "false", "miss", "padded", "accepted", "n")
            ]
            for m, name in models.items()
        ],
        [41, 242, 365, 491, 601, 733, 865],
        137,
        62,
        19,
    )
    p.txt(
        42,
        447,
        "误触批原先完全匹配冷参考。漏批指原先含有偏离且没有发起复核的批次。",
        18,
        p.M,
    )


chapter(
    "replay",
    verify,
    "末页复核能否避免引入新错误？",
    "观测到小模型直接改写带来的新错误后设计的探索性复测。所有模型沿用同一批输入。",
    [],
    [
        (
            "复核的后果",
            f"复核路径热基线与主实验相差 {total('react', 'drift')} 条。复核修复 {sum(len(x['react']['fixed']) for x in d.values())} 条，新增 {sum(len(x['react']['added']) for x in d.values())} 条。复核使用已经写入的前缀，无法视作独立冷参考。",
        ),
        (
            "方法比较",
            "思路参考 LLM-42 的验证回退和 CoRun 的形状控制。两者均未在本机直接复现。同硬件对照使用 vLLM 批不变模式、默认冷与热、监控、整批回退和分层消融。",
        ),
    ],
    src,
)


def domain():
    p.header(
        "同一批输入上的偏离分布",
        "每域 96 个模型与请求组合。最长一档仅 18 个组合。模型共用题目，不能视为独立抽样。",
    )
    table(
        ["策略", "数学", "阅读", "代码", "512", "2048", "4096", "约 8K"],
        [
            [arms[k]]
            + [
                sum(x[k]["domain"][j] for x in d.values())
                for j in ("math", "reading", "python")
            ]
            + [
                sum(list(x[k]["length"].values())[i] for x in d.values())
                for i in range(4)
            ]
            for k in ["hot", "early", "late", "local", "combined", "guard", "bi"]
        ],
        [36, 232, 336, 443, 550, 653, 755, 864],
        129,
        47,
        18,
    )


chapter(
    "domains",
    domain,
    "长输入和跨领域结果能推广吗？",
    "数学源自 GSM8K，阅读源自 SQuAD，代码来自旧版仓库。域内拼接背景，目标片段保留在末尾。",
    [],
    [
        (
            "测试边界",
            "512、2048、4096 和约 8K 的样本数分别为 144、108、18 和 18。Qwen 最长 8192，Smol 最长 8128。批大小随长度改变，不能据此识别长度的因果效应。",
        ),
        (
            "统计限制",
            "只有一个 7B 模型。代码续写不运行单元测试。相同主题背景和固定生成长度不代表线上流量。没有估计分布外最坏风险或罕见失败概率。",
        ),
    ],
    src,
)


def sweep():
    p.header(
        "保留报警的数量与漏掉的请求",
        "在原门限内，候选不明确、建议改写或局部分差下界不超过半径时保留报警。",
    )
    rows = []
    for i, j in enumerate([256, 128, 64, 32, None]):
        row = ["1/" + str(j) if j else "3/64"]
        for old in [True, False]:
            row.extend(
                sum(
                    (v["legacy"] if old else v)["trace"]["interval"][i][k]
                    for v in d.values()
                )
                for k in ["flags", "false", "missed"]
            )
        rows.append(row)
    table(
        ["半径", "历史报警", "误报批", "漏请求", "三域报警", "误报批", "漏请求"],
        rows,
        [41, 160, 311, 442, 573, 733, 864],
        128,
        51,
        18,
    )
    p.txt(
        40,
        478,
        "两组原始门控分别报警 144 批和 60 批，误报 124 批和 54 批。数值越小筛除越多。",
        18,
        p.M,
    )


chapter(
    "radius",
    sweep,
    "筛掉误报的同时会漏掉多少偏离？",
    "离线敏感性分析   /   保留原热路径的可观察历史，出现改写建议时立即保留报警。",
    [r"L=\widehat\Delta_h-B_h,\qquad L\leq r"],
    [
        (
            "可继续检验的工作点",
            "半径 1/32 时历史误报降到 109 批，误报占报警的 84.50%。半径 1/64 在三域数据上少报 18 批且未观察到遗漏，但在历史数据中漏掉两条。",
        ),
        (
            "解释限制",
            "半径在见到结果后扫描。这里没有重跑筛选后的完整服务，也没有针对跨域数据重新校准。不能把未观察到漏检解读为零风险。",
        ),
    ],
    src,
)


def mem():
    p.header(
        "生成阶段的峰值分配与额外检查",
        "PyTorch 峰值已分配显存，单位 MiB。末页复核的基准是该轮热运行，其他策略对照主实验热运行。",
    )
    table(
        ["模型", "热", "改写", "冷回退", "复核轮热", "复核", "批不变热"],
        [
            [name]
            + [
                f"{n:.1f}"
                for n in (
                    x["hot"]["peak"],
                    x["local"]["peak"],
                    x["guard"]["peak"],
                    x["react"]["peak"]["hot"],
                    x["react"]["peak"]["local"],
                    x["bi"]["peak"],
                )
            ]
            for m, name in models.items()
            for x in [d[m]]
        ],
        [39, 213, 327, 447, 577, 719, 839],
        132,
        60,
        17,
    )
    p.txt(
        39,
        420,
        "所有实验固定分配 144 页，每页 64 个位置。重算量下降不会自动缩小已经预分配的页池。",
        18,
        p.M,
    )
    p.txt(
        39,
        471,
        "峰值不包括其他进程和非 PyTorch 分配。独立进程的显存差异不能归因于单个算子。",
        18,
        p.M,
    )


chapter(
    "memory",
    mem,
    "联合目标仍未达到",
    "验证门槛包括保留默认冷参考、相对普通热复用更快和更低峰值显存。",
    [],
    [
        (
            "证据最强的结果",
            "热路径候选对的符号可以获得可计算的误差上界。两次同题反例表明，即使符号得到证明，默认冷生成仍可能不同。旧风险界不能沿用到改变后的策略。",
        ),
        (
            "下一步实验",
            "在固定冷参考下分别量化隐藏状态误差和输出舍入，给词表尾部提供可核验的上界。冻结策略后再做新流量、不同 GPU 架构、不同页池与更大模型的盲测。当前结果不支持一区性能突破。",
        ),
    ],
    src,
)

lines = [
    "# 测量与消融明细",
    "",
    "计时为生成调用总和，预热建缓存单列。区间由 2000 次按批配对重抽样获得，固定随机种子 640。每次取两个总时间之比减一。跨进程比较无法扣除环境漂移。",
]
for m, name in models.items():
    a = d[m]
    r = a["react"]
    z = a["legacy"]
    lines += [
        "",
        f"## {name}",
        "",
        f"探测主实验 {a['setup']:.1f} ms，末页复核 {r['setup']:.1f} ms。批不变模式内偏离 {a['bi_within']} 条。",
        "",
        "|策略|偏离|修复|新增|生成 ms|相对热 % [95% 区间]|峰值 MiB|建缓存 ms|补行批|",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for k, t in arms.items():
        x = a[k]
        diff, low, high = x["delta"]
        ms, peak, prime, touch = (
            (
                r["times"]["local"],
                r["peak"]["local"],
                round(
                    sum(
                        row["local"]["prime"]
                        for row in p.read(f"decision/{m}-react")["rows"]
                    ),
                    2,
                ),
                r["padded"],
            )
            if k == "react"
            else (x["ts"], x["peak"], x["prime"], x["touched"])
        )
        lines.append(
            f"|{t}|{x['n']}|{len(x['fixed'])}|{len(x['added'])}|{ms}|{diff:+.2f} [{low:+.2f}, {high:+.2f}]|{peak}|{prime}|{touch}|"
        )
    lines += [
        "",
        f"末页复核同轮热耗时 {r['times']['hot']} ms，峰值 {r['peak']['hot']} MiB。直接改写的 FP32、FP64、整数终止次数分别为 {a['local']['levels']}，跳过多候选歧义 {a['local']['multi']} 次。冷参考自身的修复数按定义得到。",
        "",
        f"同题复测中热运行 {z['times']['hot']} ms，直接改写 {z['times']['local']} ms，变化及区间为 {z['delta']}%。修复题号 {z['fixed']}，新增偏离 {z['added']}。",
        "",
        "|数据|门限|报警批|误报批|漏掉请求|",
        "|---|---:|---:|---:|---:|",
    ]
    for title, v in [("历史", z), ("三域", a)]:
        for f in v["trace"]["frontier"]:
            lines.append(f"|{title}|{f['t']}|{f['flags']}|{f['false']}|{f['missed']}|")
    lines += [
        "",
        "|三域原偏离|第一分歧步|热 ID|冷 ID|当步判定|",
        "|---|---:|---:|---:|---|",
    ]
    for f in a["trace"]["failures"]:
        lines.append(f"|{f['key']}|{f['step']}|{f['hot']}|{f['cold']}|{f['reason']}|")
finish("local_zh.pdf", "局部候选验证与 KV 复用的决策误差", lines)
