"""Render cross-layer drift, cost and limits from the audited summary."""

from shape_common import chapter, finish, p, prepare, table

prepare("01_evidence/state")
d = p.read("state/summary")
names = ["Qwen 7B", "Qwen 0.5B", "Smol 135M"]
src = "results/state/summary.json"
L = list(d.values())


def page(key, draw, title, subtitle, eq, a, b):
    chapter(key, draw, title, subtitle, eq, [a, b], src)


def total(k):
    return sum(x[k]["n"] for x in L)


def num(x, k):
    return len(x["diagnostic"]["targeted"][k])


def pct(v):
    return f"{v:+.2f}%"


def overview():
    p.header(
        "两组各 288 条生成，同一默认冷参考",
        "按请求计数，任一位置 ID 不同计一次。新增门控与批不变模式使用各自真实执行记录。",
    )
    for j, (t, vals) in enumerate(
        [
            ("复现组 · 普通热", [num(x, "hot") for x in L]),
            ("复现组 · 双阶段", [num(x, "both") for x in L]),
            ("新题组 · 普通热", [x["hot"]["n"] for x in L]),
            ("新题组 · 双阶段", [x["both"]["n"] for x in L]),
            ("新题组 · 再加门控", [x["buffer"]["n"] for x in L]),
            ("新题组 · 批不变热", [x["bi"]["n"] for x in L]),
        ]
    ):
        y = 149 + 57 * j
        p.txt(40, y, t, 19, p.N)
        pos = 264
        for c, n in zip((p.B, p.T, p.O), vals):
            if n:
                w = 600 * n / max(13, total("bi"))
                p.box(pos, y - 16, w, 32, c)
                p.txt(pos + w / 2, y, n, 16, p.W, "center", True)
                pos += w
        p.txt(pos + 12, y, sum(vals), 20, p.N, bold=True)
    for j, (t, c) in enumerate(zip(names, [p.B, p.T, p.O])):
        p.box(268 + j * 201, 489, 16, 16, c)
        p.txt(294 + j * 201, 497, t, 18, p.M)


page(
    "overview",
    overview,
    "跨层恢复能否保留原始冷输出？",
    "第一篇研究   /   隐藏状态与缓存复用   /   2026 年 12 月",
    [r"D_i=\mathbf{1}\{\exists t\leq 32:\ y_{it}^{\rm reuse}\ne y_{it}^{\rm cold}\}"],
    (
        "主要结果",
        "上一轮局部验证无法修复的 8 条偏离全部恢复。另取 96 个新目标，三个模型中普通热复用偏离 13 条，双阶段恢复后为零。未用新题的冷答案选择补行方案。",
    ),
    (
        "代价",
        "7B 相对普通热复用慢 13.19%，峰值分配增加 61.50 MiB。相对冷计算的收益与相对普通热复用的代价必须分别陈述。未证明三目标同时成立。",
    ),
)


def scheme():
    p.header(
        "对缓存写入和命中后的读取分别选形状",
        "每层探测四种线性投影。只在预填充执行补行，解码保留原始批形。",
    )
    for i, (tag, what, how) in enumerate(
        [
            (
                "01   离线",
                "完整行数 M = B × L",
                "每个算子取 32 行高斯输入，记录参考输出",
            ),
            (
                "02   搜索",
                "从实际行数 n 递增",
                "取探测输出逐元素相等的最短候选，最迟取 M",
            ),
            ("03   写入", "B × (P + 1) 行", "补齐选中的投影，裁去额外输出，再写入 KV"),
            ("04   读取", "B × (L − P) 行", "复用前 P 个位置，独立匹配后缀投影"),
            ("05   解码", "固定 32 步", "直接发布组与观测最小分差的缓冲门控组分开运行"),
        ]
    ):
        y = 131 + i * 76
        p.box(28, y, 157, 57, p.T if i in [2, 3] else p.N)
        p.txt(45, y + 28, tag, 18, p.W, bold=True)
        p.box(194, y, 778, 57, p.S)
        p.txt(211, y + 28, what, 18, p.N, width=255)
        p.txt(488, y + 28, how, 17, p.M, width=470)


page(
    "scheme",
    scheme,
    "为什么写入和读取需要分开处理？",
    "B 是请求数，L 是输入长度，P 是命中位置数。额外行仅进入投影计算。",
    [
        r"m^{*}_{\ell,j}=\min\{m\in\mathcal{M}_n:\ \Pi_{32} F_{\ell,j,m}(X)=\Pi_{32} F_{\ell,j,M}(X)\}"
    ],
    (
        "假设",
        "前缀 token 相同，写入时的投影行数仍可能与完整预填充不同。已写入的 KV 若有差异，仅改变后缀无法保证恢复。反过来，只改前缀也不能消除读取阶段误差。",
    ),
    (
        "证据边界",
        "匹配结果按层、投影及形状查表，未根据在线隐藏向量回滚某一层。有限探测只在样本上检验算子，不能推断对任意输入都等价。",
    ),
)


def ablate():
    p.header(
        "原有失败所在的 6 个批次，合计 24 行",
        "包括没有偏离的同伴，以免遗漏干预新增的错误。每个数字均为与原冷输出不一致的行数。",
    )
    table(
        ["模型", "请求", "普通热", "只修写入", "只修读取", "双阶段"],
        [
            [name, x["diagnostic"]["targeted"]["requests"]]
            + [num(x, k) for k in ("hot", "write", "read", "both")]
            for name, x in zip(names, L)
        ]
        + [
            ["合计", 24]
            + [sum(num(x, k) for x in L) for k in ("hot", "write", "read", "both")]
        ],
        [39, 253, 374, 516, 690, 853],
        128,
        61,
        19,
    )
    p.txt(
        41,
        471,
        "0.5B 只修写入会引入新的 math-6907 偏离。单看净变化会遗漏该回归。",
        19,
        p.M,
    )


page(
    "ablate",
    ablate,
    "八个反例逐一回到原批次",
    "复现组首先核对普通热、冷输出与历史存档。消融只覆盖发生问题的原批次。",
    [],
    (
        "跨架构差异",
        "7B 的单个历史反例仅修读取即可恢复。Smol 的两例只修读取都失败，只修写入都恢复。0.5B 的两个阶段单独运行各剩两条偏离。",
    ),
    (
        "适用限制",
        "这里选择了已知出错批次。双阶段策略在复现组其余 264 条也未产生新偏离。单阶段策略未在其余批次完整执行，不能推广其误报率。",
    ),
)


def cases():
    p.header(
        "在首次分歧处对照相同生成历史",
        "隐藏差为无穷范数。损失指竞争者相对热首选获得的最大分差增量。末列为恢复后的隐藏差。",
    )
    rows = []
    for name, x in zip(names, L):
        for f in x["diagnostic"]["cases"]:
            h = f["metrics"]
            rows.append(
                [
                    name,
                    f["id"][:12],
                    f["step"],
                    f"{h[1]:.5f}",
                    f"{h[2]:.5f}",
                    f"{h[3]:.5f}",
                    f["after"][1],
                ]
            )
    table(
        ["模型", "题号或前缀", "步", "隐藏差", "热间隔", "最大损失", "修复后"],
        rows,
        [36, 204, 412, 480, 612, 741, 896],
        128,
        42,
        16,
    )


page(
    "cases",
    cases,
    "从两个候选扩展到整个词表",
    "令 a 为热路径的首选，δ 为冷分数减热分数。比较持续到第一次不一致的位置。",
    [
        r"D_t=\max_j(\delta_{tj}-\delta_{ta}),\qquad g_t>D_t\ \Longrightarrow\ a_t^{c}=a_t^{h}"
    ],
    (
        "充分条件",
        "冷路径中首选对任一竞争者的分差至少为热间隔减去最大损失。严格为正就能证明当步选择相同。在共享历史上逐步归纳得到整段一致。并列时保守拒绝。",
    ),
    (
        "什么量能在线取得",
        "热间隔可在采样器读取。真实最大损失需要冷参考，仅用于诊断和校准。直接将观测到的零损失当成未来的确定上界会错误地放行未知输入。",
    ),
)


def bounds():
    p.header(
        "区分三个层次的界",
        "d 是隐藏维度，C 是输出头权重绝对值上界。H 为冷热隐藏差半径，R 为单个分数舍入界。",
    )
    table(
        ["模型", "d", "C", "算术最坏界", "最大校准损失", "最坏界通过步"],
        [
            [
                name,
                v["head"]["d"],
                v["head"]["cap"],
                f"{v['budget']:.3e}",
                x["radius"],
                v["contract_accept"],
            ]
            for x, name in zip(L, names)
            for v in [x["verification"]]
        ],
        [42, 228, 365, 468, 654, 833],
        142,
        65,
        17,
    )
    p.txt(
        40,
        439,
        "有限 FP32 分数还有通用上界 4 × FP32 最大值。它只作兜底，没有筛选能力。",
        18,
        p.M,
    )


page(
    "bounds",
    bounds,
    "可计算的上界有多紧？",
    "以下算术界假设半精度乘积精确、至多 2d 次单精度舍入和可选一次半精度转换。",
    [
        r"D_t\leq 2dCH+4R,\quad H\leq 2F,\quad F=65504",
        r"R=[\gamma_{2d}+(1+\gamma_{2d})2^{-11}]dCF+2^{-25}",
    ],
    (
        "确定性界",
        "将冷、热分数写为实数投影加舍入误差。两行权重差的一范数至多 2dC，两个分数在两条路径共付出四项残差。取最坏 H 后，没有任何一步可安全放行。",
    ),
    (
        "经验半径",
        "每模型按批取 30 个最大损失的最大值。若校准批与下一批可交换，超过它的边际概率至多 1/31。固定分层与共享背景不能保证这一前提。",
    ),
)


def verify():
    p.header(
        "新题独立重跑，逐层读取预填充最后一个位置",
        "每层核对主分支和残差。生成中核对送入输出头的向量与全部词表分数。",
    )
    table(
        ["模型", "层数", "层末不等行次", "隐藏相等步", "分数相等步", "半径越界批"],
        [
            [
                name,
                v["layers"],
                sum(v["exact_block_errors"]),
                v["hidden_equal"],
                v["scores_equal"],
                v["exceed"][1],
            ]
            for name, x in zip(names, L)
            for v in [x["verification"]]
        ],
        [42, 225, 334, 515, 681, 847],
        138,
        68,
        18,
    )
    p.txt(
        41,
        445,
        "比较数值相等，不区分有符号零。未保存完整隐藏张量，归档逐步范数与各层最大差。",
        18,
        p.M,
    )


page(
    "verify",
    verify,
    "相同答案是否仍掩盖了隐藏误差？",
    "带钩子复测与计时分开，各自验证相同的批次、命中位置和冷、热输出。",
    [],
    (
        "采样范围",
        "预填充时只取每行最后位置，不逐元素认证所有 KV 页。之后按生成位置读取最终隐藏向量，词表差和隐藏差为零才计入相等。",
    ),
    (
        "统计解释",
        "三个模型共用 96 个目标。多次执行同一输入只用于验证一致性，不能增加独立样本数。未观察到偏离不意味着任意请求均会通过。",
    ),
)


arms = {
    "hot": "普通热",
    "both": "双阶段",
    "gate": "加监控",
    "buffer": "再加回退",
    "cold": "默认冷",
    "bi": "批不变热",
}


def speed():
    p.header(
        "缓存已驻留时的生成总耗时",
        "每个策略、模型各 30 批，单位秒。监控组仅收集分差。回退列加上实际触发的重算。",
    )
    table(
        ["策略", *names, "偏离总数"],
        [
            [name] + [f"{x[k]['ms'] / 1000:.3f}" for x in L] + [total(k)]
            for k, name in arms.items()
        ],
        [39, 261, 483, 684, 857],
        128,
        50,
        18,
    )
    p.txt(
        42,
        503,
        "同模型同卡，计时含同步和投影封装，不含建缓存、引擎启动、探测、排队与网络。",
        18,
        p.M,
    )


page(
    "speed",
    speed,
    "相对冷计算更快，相对普通热复用更慢",
    "主实验按批随机策略顺序。批不变模式单独启动，跨进程计时可能受负载影响。",
    [r"T_{\rm amortized}(N)=T_{\rm reuse}+(T_{\rm setup}+T_{\rm prime})/N"],
    (
        "对照选择",
        "批不变模式用自身冷结果比较时零偏离，改用默认冷参考出现 12 条。与该模式的差距部分来自执行规范不同。没有直接运行论文系统的官方实现。",
    ),
    (
        "门控成本",
        "三个模型的校准最大损失均为零。严格判据仍拒绝并列首选的 15 批。它们在回退前已经与默认冷输出相同。不能把门控的零偏离算作额外修复。",
    ),
)


def memory():
    p.header(
        "峰值分配与离线探测成本",
        "前四个数字列为 PyTorch 单次生成最大已分配显存，单位 MiB。最后一列单位秒。",
    )
    table(
        ["模型", "普通热", "双阶段", "默认冷", "批不变热", "探测耗时"],
        [
            [name]
            + [f"{x[k]['peak']:.1f}" for k in ["hot", "both", "cold", "bi"]]
            + [f"{x['setup'] / 1000:.2f}"]
            for name, x in zip(names, L)
        ],
        [36, 240, 381, 510, 651, 823],
        140,
        61,
        18,
    )
    p.txt(
        39,
        441,
        "Qwen 两个配置增加了临时工作区。Smol 峰值持平。主实验固定分配 144 页。",
        18,
        p.M,
    )


page(
    "memory",
    memory,
    "显存收益取决于对照路径",
    "页长固定为 64，改变矩阵行数也会改变临时张量与工作区。",
    [],
    (
        "逐层是否真的需要不同方案",
        "按层和投影独立搜索。三个模型中，同一形状同一种投影的选择在各层均相同。可压缩成一份查表，实际计时仍包含逐层安装。不能主张层间异质性已经得到证明。",
    ),
    (
        "不要忽略启动成本",
        "每模型一次探测，默认冷不需要写入预热前缀。只有前缀反复被复用，初建成本才会摊薄。没有报告从客户端请求到首词的线上延迟。",
    ),
)


def sharing():
    p.header(
        "缩小到 134 页，同一前缀只写入一次",
        "同时改变写入和命中条件的补充实验，单独对比本轮普通热。百分比为耗时变化，MiB 为峰值。",
    )
    table(
        ["模型", "共享耗时", "加恢复耗时", "含写入变化", "热峰值", "恢复峰值", "偏离"],
        [
            [
                name,
                pct(s["common"]["delta"][0]),
                pct(s["common_fix"]["delta"][0]),
                pct(s["common_fix"]["total_change"]),
                round(s["hot"]["peak"], 1),
                round(s["common_fix"]["peak"], 1),
                s["common_fix"]["n"],
            ]
            for name, x in zip(names, L)
            for s in [x["share"]]
        ],
        [36, 211, 350, 496, 653, 778, 910],
        135,
        67,
        17,
    )
    p.txt(
        40,
        446,
        "批量为 1 时没有同批共享收益。峰值仅计生成，写入期间峰值另列于测量附表。",
        18,
        p.M,
    )


page(
    "sharing",
    sharing,
    "共享前缀能否抵消补行成本？",
    "同一批内使用共同的缓存隔离标识，只在核对前缀 token 完全相同后启用。",
    [],
    (
        "额外命中",
        f"引擎可以复用同批先前行的更多页。按运行时真实行数重新选择投影计划。共享加恢复共有 {sum(x['share']['extra'] for x in L):,} 个额外命中位置。不能将收益全归因于投影。",
    ),
    (
        "边界",
        "缩小页池不代表动态释放显存。该组处于独立进程，冷参考来自同题主实验。共享限于已授权的同一隔离域，不能直接推广到跨租户工作负载。",
    ),
)


def scale():
    p.header(
        "普通热路径偏离如何分布？",
        "数学、阅读、代码每个模型各 32 条。长度档各模型分别为 48、36、6、6 条。",
    )
    table(
        ["模型", "数学", "阅读", "代码", "512", "2048", "4096", "约 8K"],
        [
            [n] + list(x["hot"]["domain"].values()) + list(x["hot"]["length"].values())
            for n, x in zip(names, L)
        ],
        [36, 230, 333, 438, 543, 650, 755, 860],
        143,
        63,
        18,
    )
    p.txt(
        41,
        431,
        "双阶段复用在上述各格均未观察到偏离。约 8K 只覆盖 18 个模型与题目组合。",
        18,
        p.M,
    )


page(
    "scope",
    scale,
    "这项结果能支持多强的结论？",
    "Qwen2.5-7B 在 RTX 3090 运行。两种小模型在同一 RTX 3070 Laptop 运行。",
    [],
    (
        "支持的结论",
        "普通热的 13 条偏离分布在 13 个不同目标、11 个批次编号。全部恢复且未新增错误，支持进一步研究执行形状如何影响前缀复用。三种模型共享目标，不能把重跑当成独立样本。",
    ),
    (
        "仍缺少的证据",
        "单个 7B 模型、两种同代 GPU、人工拼接前缀、固定生成长度。尚需跨 GPU 世代、更多大模型、真实请求分布、并发服务和独立论文实现的直接验证。当前不足以宣称一区性能突破。",
    ),
)

lines = [
    "# 逐模型统计与反例索引",
    "",
    "每批每策略一次。按模型内的批次配对重抽 2000 次，取总时间之比减一的百分位区间。相同背景和设备负载限制了可推广性。",
]
for name, x in zip(names, L):
    v = x["verification"]
    lines += [
        "",
        f"## {name}",
        "",
        f"{x['gpu']} · vLLM {x['version']} · {v['layers']} 层 · 输出头宽度 {v['head']['d']} · 权重最大绝对值 {v['head']['max']}。主实验探测 {x['setup']:.1f} ms。",
        "",
        "|策略|偏离|相对热 % [区间]|耗时 ms|建缓存 ms|峰值 MiB|",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for k, t in arms.items():
        z = x[k]
        a, b, c = z["delta"]
        lines.append(
            f"|{t}|{z['n']}|{a:+.2f} [{b:+.2f}, {c:+.2f}]|{z['ms']}|{z['prime']}|{z['peak']}|"
        )
    lines += [
        "",
        f"门控实际回退 {x['actions']} 批，误触 {x['false']} 批，漏过 {x['miss']} 批。批不变模式内偏离 {x['within']} 条。相对默认冷偏离题号为 {x['bi']['errors']}。",
        "",
        f"双阶段策略修复新题 {x['both']['fixed']}，新增 {x['both']['added']}。",
        "",
        "|复现组反例|首分歧步|热→冷 ID|隐藏差 L∞|热间隔|最大不利漂移|恢复组合|",
        "|---|---:|---|---:|---:|---:|---|",
    ]
    for f in x["diagnostic"]["cases"]:
        t = f["metrics"]
        lines.append(
            f"|{f['id']}|{f['step']}|{f['hot']} → {f['cold']}|{t[1]}|{t[2]}|{t[3]}|{', '.join(f['fixed_by'])}|"
        )
    s = x["share"]
    lines += [
        "",
        "read 表示只干预读取，write 表示只干预写入，both 表示双阶段。",
        "",
        f"新题复测比较 {v['checked']} 步，隐藏向量相同 {v['hidden_equal']} 步，全词表分数相同 {v['scores_equal']} 步。按层汇总的预填充末位不同行次数为 {v['exact_block_errors']}。隐藏无穷范数、最大不利漂移、分数无穷范数的批次越界数分别为 {v['exceed']}。",
        "",
        f"共享实验另行探测 {s['setup']:.2f} ms，共享加恢复额外命中 {s['extra']} 个位置。",
        "",
        "|134 页|偏离|生成 ms|写入 ms|相对热 % [区间]|含写入变化 %|生成峰值 MiB|含写入峰值 MiB|",
        "|---|---:|---:|---:|---|---:|---:|---:|",
    ]
    for k, label in [
        ("hot", "分开写入"),
        ("common", "共享"),
        ("common_fix", "共享加恢复"),
    ]:
        z = s[k]
        lines.append(
            f"|{label}|{z['n']}|{z['ms']}|{z['prime']}|{z['delta']}|{z['total_change']}|{z['peak']}|{z['peak_all']}|"
        )
z = d["q05"]["repeat"]
lines += [
    "",
    "## Qwen 0.5B 事后同题复跑",
    "",
    f"单独重新启动同配置，沿用策略顺序。普通热 {z['hot']['ms']} ms，共享加恢复 {z['common_fix']['ms']} ms。相对变化及配对区间 {z['common_fix']['delta']}%，含写入变化 {z['common_fix']['total_change']}%，最终偏离 {z['common_fix']['n']} 条。此次为同题复测，不增加新题样本量。",
]
finish("state_zh.pdf", "跨层恢复、全词表误差与验证成本", lines)
