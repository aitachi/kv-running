"""Extend the two studies using independently validated risk traces."""

from shape_common import chapter, p, table

d = p.read("risk/summary")
models = d["models"]
names = {"7b": "Qwen 7B", "q05": "Qwen 0.5B", "smol": "Smol 135M"}
z = d["revisit"]


def get(m, c, arm):
    return models[m][c]["trial"][arm]["all"]


def previous():
    p.header(
        "原始 120 条  /  在同一热草稿上切换重算清单",
        "7B · 本轮重新生成热输出，沿用归档冷参考。总时长含完整草稿和实际合并重算，不含前缀预热。",
    )
    rows = []
    for k, t in [
        ("warm", "普通热复用"),
        ("fixed", "固定 1/64"),
        ("tie", "仅并列"),
        ("adaptive", "两段阈值"),
    ]:
        a = z[k]
        rows.append(
            [
                t,
                a["tp"] if k != "warm" else "—",
                a["fp"] if k != "warm" else "—",
                a["fn"] if k != "warm" else "—",
                a["diff"],
                f"{a['ms'] / 1000:.2f}",
            ]
        )
    table(
        ["策略", "检出", "误触发", "漏检", "最终偏离", "总秒数"],
        rows,
        [42, 251, 394, 547, 685, 843],
        136,
        53,
        19,
    )
    p.txt(
        38,
        450,
        "分母分别为所有触发行与所有实际分歧行。漏检数和误触发数需要同时报告。",
        18,
        p.M,
    )


def same():
    p.header(
        "分开两种参考答案  /  A 组每模型 72 条",
        "左栏为普通热复用对默认冷输出，后两栏使用完全相同的批次不变模式热输出。",
    )
    rows = []
    for m, t in names.items():
        a = get(m, "A", "bi-hot")
        rows.append([t, get(m, "A", "normal-hot")["diff"], a["diff"], a["vs_default"]])
    table(
        ["模型", "普通热对默认冷", "不变热对自身冷", "不变热对默认冷"],
        rows,
        [42, 260, 510, 755],
        137,
        63,
        19,
    )
    p.txt(
        38,
        454,
        "同一模型、同一张卡、不同进程。每种执行模式都运行自己的零命中冷参考。",
        18,
        p.M,
    )


def ablation():
    p.header(
        "相同草稿上的检测消融  /  B 组",
        "每格给出误触发数 / 漏检数。四种方案读取同一组逐步分差，排除重算对后续缓存状态的影响。",
    )
    rows = []
    for m, t in names.items():
        r = models[m]["B"]["offline"]
        rows.append(
            [t]
            + [
                f"{r[k]['fp']} / {r[k]['fn']}"
                for k in ("fixed", "tie", "phase", "four")
            ]
        )
    table(
        ["模型", "固定 1/64", "仅并列", "两段估计", "四段搜索"],
        rows,
        [42, 250, 452, 626, 813],
        141,
        60,
        19,
    )
    p.txt(
        38,
        449,
        "关闭区间可以减少误触发，也会放过该区间独有的风险。表中不估算时延。",
        18,
        p.M,
    )


def evidence():
    a = z["adaptive"]
    chapter(
        "revisit",
        previous,
        "原来的 28 次误触发能消掉多少？",
        "复查固定阈值的 30 条触发。新阈值只用另一组 56 题校准，旧 120 题用于历史复查。",
        [
            r"\mathrm{Precision}=\frac{TP}{TP+FP},\qquad \mathrm{Recall}=\frac{TP}{TP+FN}"
        ],
        [
            (
                "复查结果",
                f"固定阈值误触发 {z['fixed']['fp']} 次。两段法误触发 {a['fp']} 次，漏检 {a['fn']} 次，最终偏离 {a['diff']} 条。与本轮普通热复用相比，总耗时变化 {100 * (a['ms'] / z['warm']['ms'] - 1):+.2f}%。",
            ),
            (
                "判断口径",
                f"本轮检测草稿与原草稿有 {a['changed']} 条不同。误触发是草稿本已与冷参考一致却被选中。历史的 28/30 是触发中的误报占比，分母不同于全部负例。",
            ),
        ],
        "examples/risk_revisit.py",
    )
    chapter(
        "references",
        same,
        "批次不变模式复现的是哪一份答案？",
        "vLLM 官方 VLLM_BATCH_INVARIANT=1   /   与默认路径用同卡、同输入、同宽度、同页数。",
        [
            r"D_{\rm own}=\mathbf{1}[H_m\ne C_m],\qquad D_{\rm cross}=\mathbf{1}[H_m\ne C_0]"
        ],
        [
            (
                "兼容性与可重复性",
                "三个模型在批次不变模式下均能复现自身冷输出。与默认冷参考对比，合计有 17 条不同。部署切换时应保留并标注基准版本。",
            ),
            (
                "证据范围",
                "A 组每模型 72 条，模型间可能共用题号。这里核验完整贪心 token ID，没有测逐层张量或 logits 的按位相等。未复现 Vosti 或 LLM-42 的完整系统。",
            ),
        ],
        "results/risk/summary.json",
    )
    chapter(
        "ablation",
        ablation,
        "少重算是否也保住了检出能力？",
        "B 组每模型 32 个题号、72 个位置。每个模型的所有阈值都来自 56 条独立校准记录。",
        [r"\mathrm{FPR}=\frac{FP}{FP+TN},\qquad \mathrm{FNR}=\frac{FN}{FN+TP}"],
        [
            (
                "反事实与实测的区别",
                "各方案实际执行时，一次重算会改变后续缓存命中，所以各自的热草稿可能不同。离线表固定草稿，仅检查检测器的选择。",
            ),
            (
                "稀缺事件",
                "Smol 的校准组没有分歧，四段搜索关闭全部检测。这样得到的低触发率不能证明安全。论文附表还列出全局阈值、两段搜索和每项实际测量。",
            ),
        ],
        "RISK_TABLES.md",
    )


def bars():
    p.header(
        "7B  /  A 组并发回放，按完整响应计时",
        "横条为客户端平均时长，右侧为 P95 与相对默认冷参考的偏离。四窗共 72 个请求，均使用同一张卡。",
    )
    p.txt(760, 137, "P95 秒", 17, p.M)
    p.txt(876, 137, "偏离数", 17, p.M)
    for i, (k, t) in enumerate(
        [
            ("normal-hot", "普通热"),
            ("normal-fixed", "固定阈值"),
            ("normal-adaptive", "两段阈值"),
            ("fit-adaptive", "两段缩池"),
            ("bi-hot", "批次不变热"),
            ("normal-cold", "默认冷"),
        ]
    ):
        v = get("7b", "A", k)
        y = 178 + 56 * i
        c = p.T if i in (2, 3) else p.B
        w = v["mean"] * 0.036
        p.txt(32, y, t, 19, p.N)
        p.box(196, y - 11, w, 22, c)
        p.txt(207 + w, y, f"{v['mean'] / 1000:.2f} s", 17, c, bold=True)
        p.txt(774, y, f"{v['p95'] / 1000:.2f}", 18, p.N)
        p.txt(912, y, v["vs_default"], 18, p.N)


def held():
    p.header(
        "四段检测的第二组测试  /  261 页",
        "每个模型使用相同的新题分别实跑普通热、固定阈值与四段检测。时间为客户端平均完成时长，单位秒。",
    )
    rows = []
    for m, t in names.items():
        a, b, c = [get(m, "B", "sparse-" + k) for k in ("hot", "fixed", "adaptive")]
        rows.append(
            [t]
            + [f"{x['mean'] / 1000:.3f}" for x in (a, b, c)]
            + [f"{b['fp']} / {c['fp']}", f"{b['diff']} / {c['diff']}"]
        )
    table(
        ["模型", "普通热", "固定", "四段", "误触发", "最终偏离"],
        rows,
        [42, 235, 374, 503, 645, 808],
        135,
        62,
        19,
    )
    p.txt(
        38,
        450,
        "后两列为固定 / 四段。每行比较同一硬件上的三条路径。题目在模型间可能重复。",
        18,
        p.M,
    )


def capacity():
    p.header(
        "同一两段检测器  /  缩小物理页池",
        "A 组同一批题目。每格左为 304 页，右为 261 页。显存单位 MiB，末列分别统计相对默认冷输出的偏离。",
    )
    rows = []
    for m, t in names.items():
        a, b = [get(m, "A", k + "-adaptive") for k in ("normal", "fit")]
        mem = models[m]["pools"]
        rows.append(
            [
                t,
                f"{mem['normal']:.1f} / {mem['fit']:.1f}",
                f"{a['peak']:.1f} / {b['peak']:.1f}",
                f"{a['zero_hits']} / {b['zero_hits']}",
                f"{a['diff']} / {b['diff']}",
            ]
        )
    table(
        ["模型", "KV 实存", "框架峰值", "零命中行", "偏离"],
        rows,
        [36, 209, 456, 715, 873],
        138,
        62,
        18,
    )
    p.txt(
        38,
        450,
        "每个窗口先预热一次。后续遇到完整冷重算时，可能挤出其他批次可复用的前缀。",
        18,
        p.M,
    )


def confirm():
    p.header(
        "补充验证  /  C 组每模型 72 个不同题号",
        "同一 261 页预算，采用新测试题。每格依次为普通热、固定阈值、扩充校准的四段搜索。",
    )
    rows = []
    for m, t in names.items():
        v = [get(m, "C", "fresh-" + k) for k in ("hot", "fixed", "adaptive")]
        rows.append(
            [
                t,
                " / ".join(f"{x['mean'] / 1000:.2f}" for x in v),
                " / ".join(f"{x['peak']:.0f}" for x in v),
                " / ".join(str(x["diff"]) for x in v),
            ]
        )
    table(
        ["模型", "HTTP 均值（秒）", "分配峰值（MiB）", "偏离数"],
        rows,
        [38, 219, 513, 812],
        135,
        62,
        17,
    )
    p.txt(
        38, 451, "C 组使用校准集与 A 组固定门控记录学习阈值，不在 C 组上调参。", 17, p.M
    )


def selective():
    chapter(
        "http",
        bars,
        "重算节省能否转化为并发请求加速？",
        "Azure 真实到达间隔驱动本机 HTTP 请求。输入为公开题目，真实线程并发，单引擎按固定批次服务。",
        [
            r"L_i=t_i^{\rm response}-t_i^{\rm send},\qquad T=\sum_w\max_{i\in w}t_{wi}^{\rm response}"
        ],
        [
            (
                "可见收益",
                "7B 的两段法相对固定阈值减少 12 个误触发，但漏掉两条。普通热复用的平均时长仍最低。批次不变模式自身冷、热输出一致，图中按默认冷参考记分。",
            ),
            (
                "解释限制",
                "每种配置只跑一条轨迹。窗口时钟从计划起点开始，前缀预热时间另列。客户端等待包含 HTTP、排队和整段生成，不报告流式首字时间。",
            ),
        ],
        "examples/risk_live.py",
    )
    chapter(
        "sparse",
        held,
        "用校准集选择哪些生成区间值得检测",
        "四段各有四个候选阈值，穷举 256 种组合。关闭区间跳过 top-k 操作。B、C 组不参与训练。",
        [
            r"\min_{\theta}^{\rm lex}\left(FN,\ FP,\ N_{\rm retry},\ N_{\rm active},\ \sum_j\theta_j,\ \theta\right)"
        ],
        [
            (
                "优化范围",
                "先比较漏检，再比较误触发、重算批数和开启区间数。全开固定阈值也在集合内，因此校准集可以保证不增加漏检。留出组没有这样的保证。",
            ),
            (
                "上线判断",
                "若关闭全部区间，系统没有获得检测能力。固定草稿消融和真实执行分别统计。一次并发轨迹无法消除主机负载波动，未把新方案设为默认。",
            ),
        ],
        "examples/risk_gate.py",
    )
    chapter(
        "pool",
        capacity,
        "容量节省与延迟收益要分别验证",
        "页池实存来自底层张量的去重存储，峰值采用各窗 PyTorch 最大已分配量。每种配置独立启动。",
        [r"M_{\rm KV}=N_{\rm pages}\cdot64\cdot2LH_{kv}d_h b"],
        [
            (
                "内存结果",
                "页池缩小 14.14%。7B 的两段检测峰值减少 150.5 MiB，仍有两条偏离。测试对比静态预算，没有在运行时改变预留池。",
            ),
            (
                "结论",
                "单独减少误触发会隐藏漏检风险。现有测试没有证明跨模型同时满足加速、减小显存和完整输出一致。仍须多日、混合长度、更多模型与不同负载的独立复验。",
            ),
        ],
        "REPRODUCE_RISK.md",
    )
    x = get("7b", "C", "fresh-adaptive")
    y = get("7b", "C", "fresh-hot")
    f = get("7b", "C", "fresh-fixed")
    chapter(
        "confirmation",
        confirm,
        "换成不重复的新题，优势还在吗？",
        "A、B 各复用了 32 个题号。C 修正窗口索引，依次使用 72 个全新问题及相应到达时刻。",
        [
            r"\Delta_L=100\left(\frac{\bar L_{\mathrm{gate}}}{\bar L_{\mathrm{hot}}}-1\right)"
        ],
        [
            (
                "7B 复核",
                f"固定门控误触发 {f['fp']} 次，扩充校准后误触发 {x['fp']} 次，漏检 {x['fn']} 次。相对普通热路径，四段法平均完成时长变化 {100 * (x['mean'] / y['mean'] - 1):+.2f}%。",
            ),
            (
                "检验边界",
                "冷、热、固定和四段法分别实跑。扩充校准与测试题都改变，不能把 B、C 组之间的差别归因于单个因素。每条轨迹仅测一次，结论限于这些输入。",
            ),
        ],
        "results/risk/summary.json",
    )
