"""Render only audited results, with separate denominators by protocol."""

from shape_common import chapter, finish, p, prepare, table

prepare("01_evidence/kernel")
d = p.read("kernel/summary")
src = "results/kernel/summary.json"
models = ["7b", "q05", "smol"]
names = ["Qwen 7B", "Qwen 0.5B", "Smol 135M"]
core = [d[m] for m in models]
rank = [x["rank"] for x in core]
big = [d[m] for m in ["awq14", "awq32"]]
lane = d["lane"]
lines = [
    "# 分组实测",
    "",
    "原始记录见 [实验目录](../../results/kernel/)。区间为配对重抽样的描述性区间。",
    "",
    "",
]


def pct(x):
    return f"{x:+.2f}%"


def ci(x):
    return f"{pct(x[0])} [{x[1]:+.2f}, {x[2]:+.2f}]"


def page(key, title, subtitle, labels, rows, xs, formula, a, b):
    def draw():
        p.header(title, subtitle)
        table(labels, rows, xs, h=min(68, 376 // (len(rows) + 1)), fs=18)

    chapter(key, draw, title, subtitle, [formula], [a, b], src)
    lines.extend(
        [
            "## " + title,
            "",
            subtitle,
            "",
            "|" + "|".join(labels) + "|",
            "|" + "---|" * len(labels),
        ]
    )
    lines.extend("|" + "|".join(map(str, row)) + "|" for row in rows)
    lines.extend(["", a[0] + "。" + a[1], "", b[0] + "。" + b[1], ""])


def overview():
    p.header(
        "同一批输入，三种执行方式",
        "三域复测，每个模型 96 条。横轴为相对普通热复用的生成耗时变化，越低越好。",
    )
    p.line(480, 112, 480, 454)
    for j, (name, x) in enumerate(zip(names, core)):
        y = 157 + j * 119
        p.txt(33, y, name, 21, p.N, bold=True)
        p.txt(33, y + 33, f"偏离 {x['hot']['n']} → {x['bare']['n']}", 17, p.M)
        for i, k in enumerate(["pad", "bare"]):
            v = x[k]["delta"][0]
            w = v * 24
            t = y + i * 36
            p.box(min(480, 480 + w), t - 13, max(abs(w), 1), 26, p.O if i == 0 else p.T)
            p.txt(
                480 + w + (10 if w > 0 else -10),
                t,
                pct(v),
                18,
                p.N,
                "left" if w > 0 else "right",
                True,
            )
    for j, (c, label) in enumerate(
        [(p.O, "补齐投影行数"), (p.T, "实际行数选核"), (p.N, "竖线为普通热基准")]
    ):
        x = 150 + 260 * j
        p.box(x, 485, 17, 17, c)
        p.txt(x + 26, 493, label, 18, p.N)


chapter(
    "overview",
    overview,
    "KV 复用能否兼顾速度与冷路径一致性？",
    "研究一   /   内核选择、批级校准与量化迁移   /   同一模型内配对",
    [r"\Delta_T=100\left(\frac{\sum_b T_b^{\rm test}}{\sum_b T_b^{\rm hot}}-1\right)"],
    [
        (
            "主要结果",
            "三域复测中，实测偏离由 13 条降到 0 条。7B 比补行方案快 10.51%，比普通热仍慢 1.16%。同一组输入已用于上一阶段，本轮检验的是替换内核的效果。",
        ),
        (
            "结论边界",
            "监测生成 ID 和最终隐藏向量只能约束已测路径。量化 14B 需恢复行位置才能消除所测偏离，生成耗时达到普通热的 3.06 倍。三个目标尚未同时实现。",
        ),
    ],
    src,
)

page(
    "method",
    "为何要同时干预缓存写入与读取？",
    "同一层权重，分别比较冷形状的有效行与实际行数内核的输出。",
    ["阶段", "操作", "检查项目"],
    [
        ["定位", "复用上一轮投影形状表", "仅搜索曾需要补齐的形状"],
        ["候选", "实际形状和冷形状的 cuBLASLt 候选", "检查支持条件与工作区"],
        ["筛选", "首层、中层、末层的随机稠密输入", "所有有效行、所有通道数值相等"],
        ["运行", "写入前缀，再执行剩余后缀", "按形状替换投影，保留原解码"],
        ["复测", "独立重跑同批冷参考与复用路径", "隐藏向量、词表分数与 32 个 ID"],
    ],
    [38, 204, 618],
    r"A^*=\min\{j:\ \forall l\in S,\ F_j(X_{1:n},W_l)=F_0(X,W_l)_{1:n}\}",
    (
        "覆盖范围",
        "7B、0.5B、135M 分别找到 17、11、6 个形状与投影组合的候选。取首个通过的候选，无搜索最优耗时的保证。",
    ),
    (
        "失败处理",
        "随机输入只作筛选，未匹配的形状不可标为已验证。模型、驱动、库、批次或投影布局改变时应重新校准。",
    ),
)

page(
    "time",
    "生成提速取决于比较基线",
    "每模型 30 个配对批次。单位为秒，方括号内为百分比变化的 95% 配对重抽样区间。",
    ["模型", "策略", "生成", "建缓存", "相对普通热"],
    [
        [
            name,
            k2,
            f"{x[k]['ms'] / 1000:.3f}",
            f"{x[k]['prime'] / 1000:.3f}",
            ci(x[k]["delta"]),
        ]
        for name, x in zip(names, core)
        for k, k2 in [("pad", "补行"), ("bare", "选核")]
    ],
    [39, 217, 331, 480, 645],
    r"T_{\rm amortized}=T_{\rm gen}+T_{\rm prime}/r+T_{\rm search}/N",
    (
        "计时口径",
        "固定 8 MiB 工作区，同轮随机执行顺序。生成阶段包含 Python 挂钩和 GPU 同步。搜索、建缓存与排队另计。r 表示前缀复用次数，N 表示搜索结果的使用次数。",
    ),
    (
        "解释",
        "7B 相对补行的变化区间为 −12.65% 至 −8.50%。另两个模型的相同对比区间跨过零。每批重复不足，区间只反映所测批次构成。",
    ),
)

page(
    "memory",
    "按需分配工作区能省多少显存？",
    "生成峰值为 PyTorch allocated，单位 MiB。最后一列是独立复测的最大申请字节。",
    ["模型", "搜索 ms", "普通热", "补行", "选核", "按需字节"],
    [
        [
            name,
            round(x["search"]),
            *[round(x[k]["peak"], 2) for k in ("hot", "pad", "bare")],
            x["verify"]["scratch"],
        ]
        for name, x in zip(names, core)
    ],
    [40, 222, 365, 517, 675, 821],
    r"W_b=\max_{l,j\ \mathrm{active}}\ \mathrm{workspace}(A_{lj})",
    (
        "回收范围",
        "预热和搜索时仍分配 8 MiB。动态版本单流串行复用同一缓冲区，每次调用结束后释放引用。分配器可以保留显存。",
    ),
    (
        "实测限制",
        "7B 选核比补行少 60.75 MiB，与普通热相同。页池固定，按需字节不代表进程占用或可增加的 KV 容量。",
    ),
)

page(
    "rank",
    "独立目标的批级校准",
    "每模型 119 批校准、60 批留出，每批四题。三模型共享 716 个目标，不能当成独立的三份语料。",
    ["模型", "校准上限", "测试热偏离", "选核偏离", "超界批", "严格拒绝批"],
    [
        [
            name,
            r["limit"],
            r["test"]["hot"],
            r["test"]["bare"],
            r["exceed"],
            r["test"]["reject"],
        ]
        for name, r in zip(names, rank)
    ],
    [37, 212, 365, 538, 690, 805],
    r"S_b=\max_{i,t}\{\|\Delta h\|_\infty,\|\Delta z\|_\infty,\max_j\Delta z_j-\Delta z_a\}",
    (
        "分数定义",
        "差值取冷减复用，a 为复用胜者。只沿共同历史到首次分歧取最大值。固定策略下，若校准批与未来批可交换，下一批严格超过校准最大值的边际概率至多 1/120。",
    ),
    (
        "避免误读",
        "阈值为零时，全分数相同且并列规则一致即可保持决策。严格正间隔仍会拒绝并列。离线观测依赖冷参考，无法据此断言每个线上请求都安全。",
    ),
)

page(
    "service",
    "并发客户端的尾延迟",
    "84 个本机并发客户端按公开轨迹压缩到达。每种策略两轮，统计每轮 P95 的均值，单位 ms。",
    ["模型", "普通热", "补行", "选核", "P95 变化", "总耗时变化"],
    [
        [
            name,
            *[round(x["http"][k]["p95"]) for k in ("hot", "pad", "bare")],
            pct(x["http"]["relative"]["p95"]),
            pct(x["http"]["relative"]["ms"]),
        ]
        for name, x in zip(names, core)
    ],
    [37, 211, 349, 481, 612, 783],
    r"L_i=t_i^{\rm response}-t_i^{\rm send}",
    (
        "执行范围",
        "本机 HTTP 线程真实发送。每四条固定分组，按序等待，计入排队、写入、生成和回包。使用 Azure 到达时间，提示由三域测试构造。",
    ),
    (
        "外推限制",
        "时序缩短十倍，未运行动态连续批处理。两轮对温度和系统负载敏感。各模型另行追加平衡顺序复测。",
    ),
)

page(
    "repeat",
    "尾延迟能否重复改善？",
    "追加 12 对普通热与选核运行，每组先后各六次。配对区间以整轮为单位。",
    ["模型", "指标", "变化与区间（%）", "选核更快的轮数"],
    [
        [
            name,
            t,
            ci(x["pairs"][k + "_paired"]),
            str(x["pairs"][k + "_paired"][-1]) + " / 12",
        ]
        for name, x in zip(names, core)
        for k, t in [("ms", "完成时间"), ("p50", "P50"), ("p95", "P95")]
    ],
    [39, 222, 376, 755],
    r"\delta_q=100\left(\frac{\sum_{r}Q_q(L^{\rm test}_r)}{\sum_{r}Q_q(L^{\rm hot}_r)}-1\right)",
    (
        "方法",
        "由固定种子打乱成对顺序。每轮以同一批到达和请求执行。对 12 对运行重抽样一万次。重复请求不计为新证据样本。",
    ),
    (
        "解释",
        "主指标是 P95，另列中位数和总时长。区间跨零意味着本实验无法确定改善方向。复测与最初两轮分开报告。",
    ),
)

page(
    "awq",
    "量化模型的形状迁移检验",
    "RTX 3090，每个模型 96 条。auto_awq 只迁移补行策略，未使用 FP16 专用选核实现。",
    ["模型", "策略", "偏离", "相等隐藏位置 / 可比", "生成秒", "峰值 MiB"],
    [
        [
            name,
            title,
            x[k]["n"],
            str(x[di]["equal_hidden"]) + " / " + str(x[di]["steps"]),
            round(x[k]["ms"] / 1000, 2),
            round(x[k]["peak"]),
        ]
        for name, x in zip(["14B", "32B"], big)
        for k, title, di in [("hot", "普通热", "raw"), ("both", "双阶段", "aligned")]
    ],
    [40, 168, 306, 428, 703, 824],
    r"E_h=\max_j |h_j^{\rm cold}-h_j^{\rm reuse}|",
    (
        "比较口径",
        "同样的三域批次，在线记录末层状态与词表，生成耗时包含观测复制。只在历史仍相同的步骤比较。量化后端与普通 FP16 不能直接互换。",
    ),
    (
        "设备限制",
        "32B 使用 CPU 参数卸载，14B 全驻留。各自只作同配置配对。两种规模同时改变模型深度与权重，无法单独识别量化造成的因果效应。",
    ),
)

page(
    "cases",
    "五条量化反例的第一次分歧",
    "普通热和双阶段在相同目标的相同步骤生成了相同的偏离 ID。步数从 1 开始。",
    ["模型", "目标", "步骤", "冷 / 热 ID", "热间隔", "不利漂移"],
    [
        [
            n,
            f["key"].replace("examples/", ""),
            f["step"],
            str(f["cold_id"]) + " / " + str(f["other_id"]),
            round(f["gap"], 5),
            round(f["loss"], 5),
        ]
        for n, x in zip(["14B", "32B"], big)
        for f in x["failures"]
        if f["arm"] == "hot"
    ],
    [33, 132, 486, 557, 722, 836],
    r"D=\max_j(\Delta z_j-\Delta z_a)\geq\gamma",
    (
        "32B 数学题",
        "math-4677 在第 18 步出现热路径并列。最大不利漂移为 0.03125，默认冷选择 1191，复用选择 1156。两种策略都未修复。",
    ),
    (
        "门控风险",
        "另三条 14B 反例在热路径具有严格正间隔。仅检查并列会漏掉这些偏离。间隔本身不足以界定冷分数会移动多少。",
    ),
)

page(
    "lane",
    "14B 的四个反例能否靠行位置修复？",
    "目的抽样，四个失败批次加两个控制批次，合计 24 条。所有冷输出重新核对。",
    ["处理方式", "偏离", "修复", "新增", "相等隐藏位置 / 可比"],
    [
        [
            name,
            lane[k]["n"],
            len(lane[k]["fixed"]),
            len(lane[k]["added"]),
            f"{lane[k]['path']['equal_hidden']} / {lane[k]['path']['steps']}",
        ]
        for k, name in [
            ("hot", "历史普通热"),
            ("compact", "集中补到全行数"),
            ("lanes", "按请求恢复行位置"),
        ]
    ],
    [40, 316, 470, 586, 707],
    r"r(i,t)=iL+h+t",
    (
        "干预",
        "在写入与读取两阶段，对全部 48 层的四种投影恢复完整矩阵高度。比较尾部统一补零与逐请求按原偏移补零。i、t 从零计，h 为命中长度。",
    ),
    (
        "范围",
        "其余算子仍按复用路径执行。原始热结果来自前一次运行。此处只验证反例，不能将恢复比例外推到全部 96 条或其他硬件。",
    ),
)

page(
    "trace",
    "14B 两层内部的第一次可见差异",
    "每行对应一个批次，按请求顺序列出最早发生差异的边界。层编号从零开始。",
    ["批次", "长度", "前缀写入", "后缀读取"],
    [
        [
            x["idx"],
            x["length"],
            *[" / ".join(t or "同" for t in x[k]) for k in ("write", "read")],
        ]
        for x in d["trace14"]
    ],
    [34, 112, 206, 588],
    r"N_{l,j}=\sum_{u,v} 1[X^c_{l,j,u,v}\ne X^r_{l,j,u,v}]",
    (
        "观测",
        "写入阶段只比较实际前缀，剔除额外占位符。读取阶段比较完整后缀。采集归一化、QKV、注意力输出、输出投影与前馈分支。表中同表示已检查的边界全部相等。",
    ),
    (
        "推断",
        "每次只生成首个词元。第一个不同的张量标明需要继续分解的范围，无法单靠它证明偏离的唯一原因。完整 32 步结果来自上一页的单独干预。",
    ),
)

wide = d["wide"]
page(
    "wide",
    "保持行位置的收益能否覆盖全部 96 条？",
    "14B AWQ，30 批随机执行顺序。同轮重跑冷、热、集中补行和恢复行位置。",
    ["策略", "偏离", "相等位置 / 可比", "生成秒", "写入秒", "峰值 MiB"],
    [
        [
            n,
            wide[k]["n"],
            str(wide[k]["path"]["equal_hidden"])
            + " / "
            + str(wide[k]["path"]["steps"]),
            round(wide[k]["ms"] / 1000, 2),
            round(wide[k]["prime"] / 1000, 2),
            round(wide[k]["peak"], 1),
        ]
        for k, n in [
            ("hot", "普通热"),
            ("compact", "集中补行"),
            ("lanes", "恢复行位置"),
        ]
    ],
    [34, 225, 346, 588, 710, 839],
    r"\Delta_{\rm placement}=100(T_{\rm lanes}/T_{\rm compact}-1)",
    (
        "新增范围",
        f"排除定位用的六批，剩余 72 条中按行恢复偏离 {len(wide['lanes']['outside'])} 条。全部 96 条相对普通热的生成耗时变化为 {pct(wide['lanes']['delta'][0])}。峰值为生成时 PyTorch 分配量。",
    ),
    (
        "解释",
        f"两种补行都恢复完整高度，按行恢复相对集中补行的耗时变化为 {pct(wide['vs_compact'][0])}。比较可以检验数据放置的影响，仍不能确定内核采用的具体规约方式。",
    ),
)

src = "results/placement/summary.json"
placement = p.read("placement/summary")
m = placement["all"]
arms = ["hot", "lanes", "pack"]
arm_names = ["普通热", "完整行恢复", "压缩排布"]
page(
    "placement",
    "能否用更少的行恢复冷路径输出？",
    "另一张 RTX 3090，14B AWQ 同批三种复用方式。生成时间与缓存写入时间单列。",
    ["策略", "偏离", "隐藏相等位置", "生成秒", "写入秒", "峰值 MiB"],
    [
        [
            a,
            m[k]["n"],
            str(m[k]["path"]["equal_hidden"]) + " / " + str(m[k]["path"]["steps"]),
            round(m[k]["ms"] / 1000, 3),
            round(m[k]["prime"] / 1000, 3),
            round(m[k]["peak"], 1),
        ]
        for k, a in zip(arms, arm_names)
    ],
    [35, 213, 328, 541, 694, 829],
    r"\exists\ \pi\ \mathrm{injective}\Longleftrightarrow\forall c,\ N_{\rm required}(c)\leq N_{\rm available}(c)",
    (
        "方法",
        "重复一条探针向量，将各行的输出按摘要分组。逐组按出现顺序分配互异位置，再用随机稠密输入检查所有输出元素。条件只证明摘要匹配可行。",
    ),
    (
        "主要结果",
        "生成较完整恢复少 44.86%，分配峰值低 546 MiB。相比普通热，耗时仍多 66.51%，峰值多 204.09 MiB。首次筛选另需 5.46 秒。",
    ),
)

page(
    "rowlength",
    "压缩排布的收益集中在哪里？",
    "按长度汇总生成秒数，各长度的批量不同。表中耗时包含观测复制，未包含搜索和写入。",
    ["长度", "批量", "批次数", "普通热", "完整恢复", "压缩排布"],
    [
        [l, b, n, *[m[k]["length_seconds"][str(l)] for k in arms]]
        for l, b, n in [(512, 4, 12), (2048, 4, 9), (4096, 2, 3), (8192, 1, 6)]
    ],
    [35, 177, 306, 466, 638, 824],
    r"r(i,t)=iL+h+t,\qquad \pi(r)\in[0,M')",
    (
        "长序列",
        "8K 后缀只需 256 或 384 个真实行，每个投影可压到 1024 行，六批生成合计由 20.983 秒降到 5.566 秒。普通热只需 4.015 秒。",
    ),
    (
        "短序列",
        "512 组后缀的四个投影仍需完整 2048 行。覆盖全部通道并不必然带来压缩。需要寻找更低成本的等价执行方式。",
    ),
)

v = placement["pilot"]
page(
    "positions",
    "只移动一行，结果是否改变？",
    "14B 目的抽样六批。四个失败批和两个控制批，共 24 条。固定高度的处理使用相同输入。",
    ["策略", "偏离", "隐藏相等 / 可比", "生成秒", "峰值 MiB"],
    [
        [
            label,
            v[k]["n"],
            str(v[k]["path"]["equal_hidden"]) + " / " + str(v[k]["path"]["steps"]),
            round(v[k]["ms"] / 1000, 3),
            round(v[k]["peak"], 1),
        ]
        for k, label in [
            ("hot", "普通热"),
            ("compact", "集中补行"),
            ("shift", "原位置循环移一行"),
            ("lanes", "原位置"),
            ("pack", "仅前 512 通道筛选"),
        ]
    ],
    [38, 325, 431, 664, 816],
    r"\pi_{\rm shift}(r)=(r+1)\ \mathrm{mod}\ M",
    (
        "反例",
        "集中补零保留四个偏离，移动一行留下两个，恢复位置则全部匹配。同一粗网格，前 512 通道筛选无一压缩，全通道则有 8/16 个组合可压缩。",
    ),
    (
        "适用范围",
        "全组与本页数据重合，不累计独立样本。GPU 属于同一代。隐藏相等指末层隐藏向量在共同历史上的数值相等。",
    ),
)

z = placement["case"]
red = placement["reduce"]
page(
    "transfer",
    "32B 与规约开关的复核",
    "32B 只复核包含 math-4677 的四请求批。另做 14B 首层算子实验，两个协议独立。",
    ["32B 策略", "偏离", "隐藏相等 / 可比", "生成秒", "峰值 MiB"],
    [
        [
            label,
            z[k]["n"],
            str(z[k]["path"]["equal_hidden"]) + " / " + str(z[k]["path"]["steps"]),
            round(z[k]["ms"] / 1000, 3),
            round(z[k]["peak"], 1),
        ]
        for k, label in [
            ("hot", "普通热"),
            ("compact", "集中补行"),
            ("shift", "循环移一行"),
            ("lanes", "原位置"),
            ("pack", "压缩排布"),
        ]
    ],
    [39, 265, 399, 651, 805],
    r"\Delta_{\rm flag}=\max_j |y_j^{\rm on}-y_j^{\rm off}|",
    (
        "规约消融",
        f"三种形状、四种投影。切换 Marlin 的 FP32 规约开关，12 组中 {red['flag_changes']} 组冷输出发生变化。默认开关下压缩排布有 {red['True']['pack']} 组不同，关闭时有 {red['False']['pack']} 组不同。",
    ),
    (
        "不能外推",
        "开关更改了数值路径，未采集硬件指令级加法顺序。32B 采用 CPU 参数卸载，不能与 14B 比绝对速度，单批也不能证明跨规模稳定性。",
    ),
)
src = "results/kernel/summary.json"

src = "results/slots/summary.json"
slot = p.read("slots/summary")
fresh = slot["fresh"]
page(
    "heldout",
    "换一组题目后，行排布能否保留输出？",
    "第三张 RTX 3090，14B AWQ。104 道新数学题，35 批。每条生成 32 个 ID。",
    ["策略", "偏离", "隐藏相等 / 可比", "生成秒", "写入秒", "峰值 MiB"],
    [
        [
            a,
            fresh[k]["n"],
            str(fresh[k]["path"]["equal_hidden"])
            + " / "
            + str(fresh[k]["path"]["steps"]),
            round(fresh[k]["ms"] / 1000, 3),
            round(fresh[k]["prime"] / 1000, 3),
            round(fresh[k]["peak"], 1),
        ]
        for k, a in zip(arms, arm_names)
    ],
    [35, 205, 320, 545, 702, 833],
    r"T(r)=T_{\rm write}+r T_{\rm gen}",
    (
        "观察",
        "压缩排布比完整恢复少用 49.37% 生成时间，比普通热多用 68.76%。普通热偏离 5 条，两项干预均为零。两项干预的末层隐藏向量和词表分数均有 3328 个位置相等。",
    ),
    (
        "成本口径",
        "一次写入加一次生成，压缩排布耗时 138.383 秒，直接冷执行为 109.216 秒。监测含张量复制，搜索另计。r 是假设的复用次数，本轮未测多轮摊销。",
    ),
)

page(
    "capacitygrid",
    "为什么 512 长度下拆分仍省不了行？",
    "4 条请求，每条 512 个输入，复用 256 个。首、末层分别扫描全部 1 至 2048 行。",
    ["投影", "瓶颈需求", "最大占比", "单次最少行", "多次合计最少行"],
    [
        [label, 128, c["rate"], c["single"], c["minimum"]]
        for label, key in [
            ("QKV", "qkv"),
            ("输出", "o"),
            ("前馈上投影", "up"),
            ("前馈下投影", "down"),
        ]
        for c in [slot["sweep"]["0/" + key]]
    ],
    [40, 228, 402, 565, 756],
    r"d_c\leq\sum_i s_c(m_i)\leq \rho_c\sum_i m_i,\quad \rho_c=\max_m s_c(m)/m",
    (
        "下界",
        "每个投影都有一种行响应需要 128 行，其占比至多 1/16。总高度至少 2048。原布局可行，容量动态规划也给出两次 1024 行的分配。末层结论相同。",
    ),
    (
        "边界",
        "约束只针对现有 Marlin 后端、固定权重和已测探针响应的无重复放置。没有测量两次调用的运行时间。更改规约、内核或运算分解后须重新验证。",
    ),
)

page(
    "bypass",
    "如果无法压缩，直接冷执行是否更快？",
    "84 个 HTTP 请求，按序等齐每四条。每策略两轮，展示轮内统计量的均值，单位为秒。",
    ["阶段", "策略", "每轮偏离", "P50", "P95", "完成时间"],
    [
        [
            a,
            n,
            " / ".join(str(t["errors"]) for t in v["runs"]),
            *[round(v[k] / 1000, 3) for k in ("p50", "p95", "makespan")],
        ]
        for a, part, pairs in [
            (
                "对照",
                "clients",
                [("hot", "普通热"), ("lanes", "完整恢复"), ("pack", "压缩排布")],
            ),
            (
                "分流",
                "route",
                [("cold", "全部冷执行"), ("pack", "压缩排布"), ("route", "按形状分流")],
            ),
        ]
        for key, n in pairs
        for v in [slot[part][key]]
    ],
    [35, 157, 362, 524, 670, 816],
    r"\mathrm{cold}\quad\mathrm{if}\quad \min_{j}m_j=M",
    (
        "执行规则",
        "后缀四个投影均需全高时直接冷执行，否则压缩排布。512 组走冷路径，2048 组保留复用。回放计入排队、写入、生成及返回。每组只消费一次写入。",
    ),
    (
        "结论",
        "分流 P95 较同阶段压缩排布低 9.55%，仍比全冷高 28.23%。每轮输入相同，仅有两个顺序重复。该结果不支持在一次性请求上默认建立缓存。",
    ),
)
src = "results/kernel/summary.json"

src = "results/turns/summary.json"
turns = p.read("turns/summary")
engine = turns["engine"]
svc = turns["service"]
paths = [("cold", "全冷"), ("first_hot", "首冷后普通热"), ("first_pack", "首冷后压缩")]
page(
    "turns",
    "同一前缀有四条真实后缀时，结论如何变化？",
    "14B AWQ，46 个前缀各接四道不同题，共 184 条。第一次真实请求同时写入缓存。",
    ["策略", "偏离", "合计秒", "相对全冷", "峰值 MiB"],
    [
        [
            a,
            engine[k]["n"],
            round(engine[k]["ms"] / 1000, 3),
            ci(engine[k]["delta"]),
            engine[k]["peak"],
        ]
        for k, a in paths
    ],
    [36, 259, 376, 520, 825],
    r"T(q)=T_1^{\mathrm{cold}}+\sum_{i=2}^q T_i^{\mathrm{reuse}}",
    (
        "计数",
        "46 条首次请求、138 条实际复用。首冷后压缩的复用阶段有 4416 个生成位置，末层隐藏向量和全词表分数均与对应冷参考相等。普通热有四条偏离。",
    ),
    (
        "限制",
        "相对全冷减少 38.92% 耗时，比首冷后普通热多用 34.85%。三种策略都经历完整冷执行，因此峰值相同。计时含张量监测，搜索另需 4.67 秒。",
    ),
)
page(
    "lengthturn",
    "收益何时出现？",
    "表内为同一组前缀累计执行至第 q 条请求的监测总耗时。单位秒，包含首次冷执行。",
    ["请求数 q", "全冷", "首冷后普通热", "首冷后压缩", "压缩相对全冷"],
    [
        [
            j + 1,
            *[round(engine[k]["cumulative"][j]["ms"] / 1000, 3) for k, _ in paths],
            pct(
                100
                * (
                    engine["first_pack"]["cumulative"][j]["ms"]
                    / engine["cold"]["cumulative"][j]["ms"]
                    - 1
                )
            ),
        ]
        for j in range(4)
    ],
    [35, 206, 356, 573, 761],
    r"S_q=1-T_{\rm packed}(q)/T_{\rm cold}(q)",
    (
        "长度差异",
        "512 组累计 19.765 秒，全冷 20.009 秒，差距很小。8K 组为 14.024 秒与 34.571 秒。长度和批量同时变化，不能孤立解释长度效应。",
    ),
    (
        "实验单位",
        "每个请求位置只共享自己的前缀。逐条核对缓存命中量，后缀首块互不相同。每个前缀接四个不同题目，未模拟聊天记录逐轮增长。",
    ),
)
arms09 = [
    ("cold", "全冷"),
    ("hot", "预写普通热"),
    ("pack", "预写压缩"),
    ("first_hot", "首冷后普通热"),
    ("first_pack", "首冷后压缩"),
    ("route", "短组全冷分流"),
]
page(
    "clientturn",
    "并发请求是否也受益？",
    "两组各 80 条请求，每种方法每组两轮，表内为四轮均值。偏离按同一方法的题号去重。",
    ["策略", "偏离 / 160", "P50 秒", "P95 秒", "完成秒", "峰值 MiB"],
    [
        [
            label,
            len(svc[k]["errors"]),
            *[round(svc[k][t] / 1000, 3) for t in ("p50", "p95", "ms")],
            round(svc[k]["peak"], 1),
        ]
        for k, label in arms09
    ],
    [34, 255, 422, 552, 681, 821],
    r"L_i=t_i^{\rm received}-t_i^{\rm sent}",
    (
        "对照",
        "预写使用额外的前缀请求。首冷用首条真实请求写入。短组全冷分流对 512 长度全部执行冷路径，对 2048 长度采用首冷后压缩。",
    ),
    (
        "外推限制",
        "本机 HTTP 真实线程和固定四人批，沿用公开到达间隔，未模拟生产连续批处理。1920 次调用复用 160 个题目。四轮均值无法说明长期服务稳定性。",
    ),
)
src = "results/kernel/summary.json"

src = "results/probes/summary.json"
pr = p.read("probes/summary")
f = pr["cross"]
page(
    "writecross",
    "只改读取端能消除偏离吗？",
    "从已知反例抽取六批 21 条。每批交叉改变写入与读取。相同历史截至首次分歧，含该步。",
    ["写入", "读取", "序列偏离", "隐藏相同 / 已测", "分数相同 / 已测"],
    [
        [
            {"short": "短预写", "aligned": "短预写校正", "real": "真实首请求"}[
                k.split("_")[0]
            ],
            "压缩" if k.endswith("pack") else "普通",
            sum(r["arm"] == k for r in f["failures"]),
            str(v["equal_hidden"]) + "/" + str(v["steps"]),
            str(v["equal_scores"]) + "/" + str(v["steps"]),
        ]
        for k, v in f["paths"].items()
    ],
    [34, 240, 386, 563, 800],
    r"\Delta z = z_{\mathrm{read}(\mathrm{write}(P),S)} - z_{\mathrm{cold}(P,S)}",
    (
        "反例",
        "短预写后即使校正读取，math-3611 仍偏离。校正预写却保持普通读取时，math-277 新增偏离。单看偏离总数会掩盖两者互换。",
    ),
    (
        "证据范围",
        "校正短预写与真实首请求在两种读法下的 ID 与记录的误差统计逐项相同。这是历史定向复查，不能用来估计总体发生率。",
    ),
)


def swap_cell(s, key, i):
    tok, diff, _ = pr[s]["pairs"][key][i]
    return f"{tok} ({diff:+.4f})"


page(
    "swaps",
    "前缀中的 K 和 V 如何改变首词元？",
    "每格为首词元 ID 与冷候选减偏离候选的分差。列名为受体，供体取另一种写入。层号从零起。",
    ["替换", "277 真实", "277 短", "3611 真实", "3611 短"],
    [
        [label, *[swap_cell(s, key, i) for s in ("swap", "swap2") for i in range(2)]]
        for key, label in [
            ("self-0-48", "自身"),
            ("k-0-48", "K"),
            ("v-0-48", "V"),
            ("kv-0-48", "K+V"),
            ("kv-0-24", "层 0–23"),
            ("kv-24-48", "层 24–47"),
        ]
    ],
    [28, 156, 381, 592, 805],
    r"I = m_{RR} - m_{RS} - m_{SR} + m_{SS}",
    (
        "干预",
        "同一批次的单条请求，冻结 48 层旋转前的前缀 K、V。仅将指定部分改用供体张量。双向整体交换都恢复供体隐藏状态与全词表分数。",
    ),
    (
        "读法",
        "277 的冷词元是 10061，3611 是 5512。m 为两候选分差，两个下标分别表示 K、V 来源。R 为真实，S 为短预写。固定其余层的实验不能推导自然传播下的最小修复层数。",
    ),
)

arm12 = [
    ("cold", "全冷"),
    ("native", "普通"),
    ("pack", "压缩"),
    ("tie", "并列重试"),
    ("margin", "小间隔重试"),
]
eng = pr["engine"]
http = pr["http"]
page(
    "screen",
    "小间隔能定位需要重试的批次吗？",
    "新题 184 条，42 个复用批次含 138 条请求。检测任意位置间隔，命中后整批冷重试。",
    ["策略", "偏离条数", "真报 / 误报 / 漏报", "生成秒", "相对普通", "峰值 MiB"],
    [
        [
            label,
            len(eng[k]["errors"]),
            " / ".join(str(eng[k]["confusion"][v]) for v in ("tp", "fp", "fn"))
            if eng[k]["confusion"]
            else "—",
            round(eng[k]["ms"] / 1000, 2),
            pct(eng[k]["vs_native"][0]),
            round(eng[k]["peak"], 1),
        ]
        for k, label in arm12
    ],
    [28, 208, 355, 595, 720, 873],
    r"G = \min_{i,t}(z_{i,t,(1)}-z_{i,t,(2)})\,;\quad G\leq\tau,\quad \tau\in\{0,1/32\}",
    (
        "口径",
        "真报按草稿中至少一条偏离且触发重试计算。误报是整个草稿已与冷参考一致却重试。计时包含检测和重试生成，排除搜索和调用间的调度。",
    ),
    (
        "边界",
        "检测在生成 32 个词元后决策，不具备提前终止保证。历史样本用于提出规则，新题独立核验。峰值按 PyTorch 分配统计，不等同于整卡占用。",
    ),
)
page(
    "probehttp",
    "排队后，重试代价有多大？",
    "160 题子集，固定四人批。每策略四轮各 80 个客户端，P95 先按轮计算再平均。",
    ["策略", "偏离 / 160", "P50 秒", "P95 秒", "完成秒", "峰值 MiB"],
    [
        [
            label,
            len(http[k]["errors"]),
            *[round(http[k][t] / 1000, 3) for t in ("p50", "p95", "ms")],
            round(http[k]["peak"], 1),
        ]
        for k, label in arm12
    ],
    [28, 216, 408, 560, 701, 846],
    r"\overline{Q}_{.95}=\frac{1}{4}\sum_{r=1}^4 L^{(r)}_{(76:80)}",
    (
        "计时",
        "客户端从发出到收到响应，包括回环通信、排队和重试。两组不同题目，组内策略顺序随机后逆序重复。实测 1600 次调用，未新增独立样本。",
    ),
    (
        "局限",
        "同一 RTX 3090、同一量化模型。固定排序的回放限制了调度自由度。4096 和 8192 长度仅在引擎实验中测量。",
    ),
)
src = "results/kernel/summary.json"

src = "results/guard/summary.json"
g15 = p.read("guard/summary")
s15 = g15["screen"]
labels15 = {
    "native": "普通复用",
    "late": "生成后重试",
    "early": "提前冷重试",
    "reuse": "提前压缩重试",
    "lane": "按位置筛选",
    "pack": "始终压缩",
    "cold": "全冷",
    "select": "校准后压缩",
    "adaptive": "校准后冷重试",
}
for name, title, desc, note in [
    (
        "old",
        "提前停止与复用前缀各节省多少？",
        "历史 184 题，42 个复用批次，参与过规则设计。",
        "短输入仅监控第二行。3 个偏离均恢复，误报仍有 5 批。该结果需要新题验证。",
    ),
    (
        "new",
        "提前停止能否迁移到新题？",
        "首套新题 368 道，实际复用 276 条，长度从 512 到 8192。",
        "7 条偏离中 5 条首次分歧间隔大于零，按并列触发全部漏掉。只改善恢复算子无法解决漏检。",
    ),
    (
        "hold14",
        "位置与分差联合筛选表现如何？",
        "第二套前 184 题，阈值与检测位置由首套前半部分校准。",
        "位置掩码根据历史匹配跳过部分行。没有逐请求安全保证。阈值与位置一致时比较冷重试和只重算后缀。",
    ),
]:
    a = s15[name]
    page(
        "stop" + name,
        title,
        desc,
        ["策略", "偏离", "真报 / 误报 / 漏报", "生成秒", "相对普通", "峰值 MiB"],
        [
            [
                labels15[k],
                len(v["errors"]),
                " / ".join(str(v["confusion"][key]) for key in ("tp", "fp", "fn"))
                if v["confusion"]
                else "—",
                round(v["ms"] / 1000, 2),
                pct(v["vs_native"][0]),
                round(v["peak"], 1),
            ]
            for k in labels15
            if k in a
            for v in [a[k]]
        ],
        [26, 213, 306, 575, 711, 871],
        r"s=\min\{t:\exists i,\ \gamma_{it}\leq\tau_i\}",
        (
            "方法",
            "首请求建缓存。后续按批停止，整段暂存。压缩重试限制缓存命中上限，只复用原前缀，重新执行全部后缀。",
        ),
        ("解读", note),
    )
models15 = [("small", "Smol 135M"), ("wide", "Qwen 0.5B"), ("new", "14B AWQ")]
page(
    "radius",
    "隐藏状态联合界是否足够紧？",
    "首套前 14 组校准，后 14 组测试。每模型 42 个复用批。越界按组统计。",
    ["模型", "联合半径", "越界组", "联合重试", "决策阈值", "决策重试", "偏离"],
    [
        [
            label,
            round(x["limits"]["joint"], 4),
            len(x["groups_outside"]),
            x["runtime"]["joint"]["retries"],
            round(x["limits"]["decision"], 6),
            x["runtime"]["decision"]["retries"],
            len(x["runtime"]["decision"]["errors"]),
        ]
        for m, label in models15
        for x in [g15["bounds"][m]]
    ],
    [27, 210, 357, 478, 616, 762, 914],
    r"R=\max_{g,i,t}\max(\|\Delta h\|_\infty,2\|\Delta z\|_\infty)",
    (
        "理论",
        "策略事先固定且组可交换时，新组成为 15 组中唯一严格最大者的概率不超过 1/15。固定长度试验不自动满足可交换性。",
    ),
    (
        "代价",
        "联合半径取隐藏状态和分数误差的共同数值上限。末列为决策阈值策略的偏离数。该策略改用首次分歧间隔，不提供隐藏状态上界。",
    ),
)
page(
    "bifresh",
    "模式内部稳定能否保持默认输出？",
    "原生 vLLM 批次不变模式。每个模型 368 个目标，比较模式内冷执行和默认冷执行。",
    ["模型", "自身冷偏离", "默认冷偏离", "普通复用秒", "不变复用秒", "变化"],
    [
        [
            label,
            len(x["errors"]),
            len(x["original_errors"]),
            round(s15[m]["native"]["ms"] / 1000, 2),
            round(x["ms"] / 1000, 2),
            pct(x["vs_default"]),
        ]
        for m, label in models15[:2]
        for x in [g15["bi"][m]["native"]]
    ],
    [28, 208, 380, 544, 710, 878],
    r"y^h_B=y^c_B,\quad y^h_B\ne y^c_A",
    (
        "基线",
        "两种模式分别重启进程。各模型内硬件、四次复用顺序、题目与生成长度相同。模式切换本身会改变数值参考。",
    ),
    (
        "范围",
        "以上是本机 vLLM 0.30.0 实测。研究论文提出的各系统并未逐一部署，不以不同硬件的论文数值作直接排名。",
    ),
)
page(
    "transfer15",
    "按位置跳过检测能否泛化？",
    "第二套新题，每模型 368 个目标。检测位置与阈值在生成该题集之前冻结。",
    ["模型", "策略", "偏离", "触发", "误报", "漏检", "相对普通"],
    [
        [
            label,
            labels15[k],
            len(z["errors"]),
            len(z["triggered"]),
            z["confusion"]["fp"],
            z["confusion"]["fn"],
            pct(z["vs_native"][0]),
        ]
        for m, label in models15[:2]
        for k in ["early", "adaptive"]
        for z in [s15["test-" + m][k]]
    ],
    [28, 220, 455, 559, 674, 777, 878],
    r"A_{\ell,i}=\mathbf{1}\{\max_{\rm cal}(\|\Delta h\|_\infty+\|\Delta z\|_\infty)>0\}",
    (
        "分母",
        "84 个复用批次。SmolLM2 仅 8128 词元保留检测。Qwen 全部位置均保留检测，阈值为 1/64。",
    ),
    (
        "限制",
        "SmolLM2 本轮普通复用没有错误，无法估计召回。Qwen 触发次数增加，检测覆盖与成本必须同时报告。",
    ),
)
page(
    "mix15",
    "只替换后缀投影的 K 或 V 是否有效？",
    "首套新题，分别核对主动触发和事后定位的漏检。两组互斥。",
    ["干预", "触发偏离", "修复 / 新增", "漏检组偏离", "修复 / 新增"],
    [
        [
            label,
            *[
                v
                for grp in ("layer2", "miss")
                for r in [g15["layers"][grp]["results"][k]]
                for v in (
                    len(r["errors"]),
                    f"{len(r['fixed'])} / {len(r['introduced'])}",
                )
            ],
        ]
        for k, label in [
            ("native", "普通"),
            ("k", "仅 K"),
            ("v", "仅 V"),
            ("kv", "K 与 V"),
            ("front", "前 24 层"),
            ("back", "末 12 层"),
            ("adaptive", "按漂移选择"),
            ("pack", "全投影压缩"),
        ]
    ],
    [27, 260, 456, 657, 850],
    r"c_{l,t}=\arg\max_{c\in\{K,V\}}\|c^{\rm pack}_{l,t}-c^{\rm hot}_{l,t}\|_\infty",
    (
        "机制",
        "每层每个后缀位置比较 K 与 V 的最大坐标差，选择较大的一侧替换，并列选 V。后续层自由传播。不使用冷激活。",
    ),
    (
        "区别",
        "此前的冻结替换研究前缀写入。这里研究后缀重试，漏检组依赖冷标签筛选，不能当作在线可恢复的数量。",
    ),
)
src = "results/kernel/summary.json"
src = "results/frontier/summary.json"
fr = p.read("frontier/summary")["frontier"]
page(
    "gapfloor",
    "只看最小分差，误报最多能降到哪里？",
    "表内均为覆盖所有阳性时至少需要的误报批数。仅复用既有记录，未新增题目。",
    ["题组与模型", "阳性", "阴性", "单阈值", "任意规则", "分长度阈值", "长度与分差"],
    [
        [
            label,
            x["positive"],
            x["negative"],
            x["fp"],
            x["collision"],
            x["shape_fp"],
            x["shape_collision"],
        ]
        for k, label in [
            ("small", "A  Smol 135M"),
            ("wide", "A  Qwen 0.5B"),
            ("new", "A  14B AWQ"),
            ("test-wide", "B  Qwen 0.5B"),
            ("hold14", "B  14B AWQ"),
        ]
        for x in [fr[k]]
    ],
    [24, 232, 328, 431, 552, 681, 836],
    r"F_{\min}=\sum_{i:Y_i=0}\mathbf{1}\{G_i\in\{G_j:Y_j=1\}\}",
    (
        "证明",
        "只读整批最小分差的确定性规则必须对相同输入作相同决定。命中所有阳性时，每个阳性所占的分差值对应的阴性都将报警。按长度分组同理。",
    ),
    (
        "迁移",
        "14B 从 A 转到 B，按长度分别取阈值时误报 20 批，检出 3 批。只对校准中出现过的阳性分差报警则误报 11 批，但漏掉 1 批。表中最优值依赖事后标签。",
    ),
)
src = "results/kernel/summary.json"

src = "results/rowtest/summary.json"
ma = p.read("rowtest/summary")["matched"]
page(
    "matched",
    "控制分差后，隐藏误差越大越容易偏离吗？",
    "每个首次偏离等权。对照来自其他前缀组，模型、输入长度和热路径分差相同。",
    ["模型", "匹配 / 偏离", "正间隔", "状态二范数", "状态最大值", "分数最大值"],
    [
        [
            label,
            f"{v['pooled']['matched']} / {v['flips']}",
            v["positive_margin"],
            *v["pooled"]["concordance"],
        ]
        for key, label in [
            ("diag-small", "Smol 135M"),
            ("diag-wide", "Qwen 0.5B"),
            ("diag", "14B AWQ"),
        ]
        for v in [ma[key]]
    ],
    [23, 201, 356, 482, 654, 820],
    r"R=\mathbb{E}_i[\Pr(s_i>s_j\mid i)+0.5\Pr(s_i=s_j\mid i)]",
    (
        "解读",
        "各列比较冷热路径差值。0.5 表示与同分差对照打平。0.5B 在 26 个偏离点上的二范数得分 0.556，进一步匹配解码步后只有 9 例，得分 0.472。",
    ),
    (
        "限制",
        "同一对照可重复使用。14B 只有 4 个偏离能配对，Smol 只有 2 个。依赖冷状态的离线指标不能用作在线认证。",
    ),
)
src = "results/kernel/summary.json"
src = "results/dispatch/summary.json"
dispatch = p.read("dispatch/summary")
direction = dispatch["direction"]
page(
    "direction",
    "方向性检测能否减少冷重算？",
    "每个模型有 42 个复用批次、138 个复用请求。校准组与测试组按前缀拆分。",
    ["模型", "决策规则", "报警行", "重算批", "冗余批", "偏离", "生成秒"],
    [
        [
            model,
            label,
            v["rejected_rows"],
            v["triggers"],
            v["false"],
            len(v["errors"]),
            v["total_s"],
        ]
        for m, model in [("q", "Qwen"), ("s", "Smol")]
        for k, label in [
            ("native", "普通复用"),
            ("gap", "原始分差"),
            ("direction", "方向与尾部"),
            ("envelope", "条件误差界"),
        ]
        for v in [direction[m]["arms"][k]]
    ],
    [27, 165, 360, 485, 620, 744, 847],
    r"g>\|W_a-W_b\|_2 R+E,\qquad z_a-z_c>T",
    (
        "条件",
        "R 为隐藏状态差的二范数上限，E 限制候选对的投影残差，T 限制其余竞争项的分差扰动。每个共同历史步均满足前提和两个严格不等式时，贪心输出相同。",
    ),
    (
        "实测",
        "历史最大值不能保证覆盖未来。两个模型的条件界都触发了全部 42 批。方向策略在 Qwen 上恢复 4 条偏离，全部是并列案例。Smol 没有偏离，无法估算检出率。",
    ),
)
transfer = dispatch["transfer"]
page(
    "transfer18",
    "冻结校准后，分位置设限能否减少重试？",
    "Qwen 0.5B 的另一组 184 题。14 组前缀，每组首批建缓存，其余 3 批复用。",
    ["策略", "重试批", "误报批", "最终偏离", "生成秒", "峰值 MiB"],
    [
        [
            label,
            transfer["stats"].get(k, {}).get("triggers", 0),
            transfer["stats"].get(k, {}).get("false", 0),
            len(v["errors"]),
            v["total_s"],
            round(v["peak"], 2),
        ]
        for k, label in [
            ("native", "普通复用"),
            ("direction", "全局方向阈值"),
            ("local", "按前缀长度和行号"),
        ]
        for v in [transfer["perf"][k]]
    ],
    [27, 278, 406, 544, 699, 840],
    r"s=\min\{g/\max(d,10^{-12}),\,u/(2B)\}",
    (
        "方法",
        "分别在首套校准组按前缀命中长度、批内行号学习首次偏离的最大方向分数。没有偏离的组合仍检测并列。该规则需要实测，不能沿用全局阈值的交换性结论。",
    ),
    (
        "边界",
        "复用旧题号，逐项核对存档的热草稿与冷输出。14B 只读取了 7 个旧反例的模型权重，赢家间距离为 0.460 至 1.576。没有用冷赢家作为在线特征。",
    ),
)
src = "results/kernel/summary.json"


src = "results/dispatch/summary.json"
trial = dispatch["trial"]["arms"]
page(
    "trial18",
    "在新数学题上复查分位置阈值",
    "184 道题与 A、B 目标题号不重叠。Qwen 0.5B，138 个复用请求，42 个复用批次。",
    ["决策", "重算批", "冗余批", "偏离", "生成秒", "峰值 MiB"],
    [
        [
            label,
            v["triggers"],
            v["redundant"],
            len(v["errors"]),
            v["total_s"],
            round(v["peak"], 2),
        ]
        for k, label in [
            ("cold", "全部冷算"),
            ("native", "普通复用"),
            ("gap", "原始分差"),
            ("direction", "全局方向"),
            ("local", "位置方向"),
            ("pooled", "混合方向"),
        ]
        for v in [trial[k]]
    ],
    [27, 240, 382, 529, 663, 823],
    r"\tau_{\rm mix}=(\tau_{\rm local}+2\tau_{\rm global})/3",
    (
        "缘由",
        "B 的后半组中，位置阈值漏掉第 11 步分差为 1/64 的 math-5749。保留该失败后才设计混合阈值，系数在 C 组执行前固定。",
    ),
    (
        "口径",
        "每组首次建缓存及后续重试均计入生成时间。冷算没有额外重试。每种方法每组仅一次执行。没有将 C 组当作连续服务负载。",
    ),
)
src = "results/kernel/summary.json"
src = "results/dispatch/scale.json"
large = p.read("dispatch/scale")
largearms = large["direction"]["arms"]
page(
    "projection19",
    "7B 上的单侧投影界能否减少重算？",
    "Qwen2.5-7B AWQ，512 至 8192 词元。测试 128 题，含 32 条建缓存请求，42 批复用。",
    ["策略", "重试批", "冗余批", "偏离", "生成秒", "峰值 MiB"],
    [
        [
            label,
            v["triggers"],
            v["false"],
            len(v["errors"]),
            v["total_s"],
            round(v["peak"], 2),
        ]
        for k, label in [
            ("native", "普通复用"),
            ("gap", "原始分差"),
            ("direction", "经验方向分数"),
            ("envelope", "范数条件界"),
            ("projection", "单侧投影条件界"),
        ]
        for v in [largearms[k]]
    ],
    [28, 285, 421, 554, 674, 831],
    r"g>dP+E,\quad u>L,\quad (W_b-W_a)^\top\Delta h\leq dP",
    (
        "判据",
        "用单侧投影限制第二名追赶第一名的幅度。E 覆盖两者的线性投影残差，L 限制第三名及以后相对第一名的最大增量。校准最大值不能保证在新样本上成立。",
    ),
    (
        "条件",
        "首轮全宽测试因显存紧张停滞，未计入结果。改用 4、2、1、1 行，单次调度上限 4096。计时包含建缓存、检测和重算，不含离线标签。",
    ),
)
pr = large["projection"]
page(
    "oracle19",
    "已知每一步真实误差，仍会误报多少？",
    "仅对普通复用与冷路径一致的 7B 请求计数。前四行使用冷路径诊断，最后一行使用冻结估计。",
    ["候选对", "其他候选", "误报行", "误报批"],
    [
        [a, b, pr["rows"].get(k, 0), pr["batches"].get(k, 0)]
        for k, a, b in [
            ("norm", "实际范数", "两倍最大扰动"),
            ("signed_only", "有符号投影", "两倍最大扰动"),
            ("tail_only", "实际范数", "相对赢家增量"),
            ("both", "有符号投影", "相对赢家增量"),
            ("estimated", "校准投影上限", "校准增量上限"),
        ]
    ],
    [27, 294, 630, 818],
    r"l=\max_{j\notin\{a,b\}}(\Delta z_j-\Delta z_a)",
    (
        "消融",
        f"分母为 {large['oracle']['dir7']['rows']['compatible']} 条一致请求和 {large['oracle']['dir7']['batches']['compatible']} 个全批一致的批次。测试中有 {pr['rows']['beyond']} 条请求超出至少一项校准值。离线使用真实误差不能算作在线收益。",
    ),
    (
        "历史复算",
        "小模型旧记录仅保留最大值和末步。即使精确给出每步误差，范数判据也至少误报 Qwen 的 16/38 和 Smol 的 17/42 个一致批次。该下限不适用于其他判据。",
    ),
)

src = "results/dispatch/frontier20.json"
follow = p.read("dispatch/frontier20")
stop = follow["stop"]
page(
    "stop20",
    "出现首个报警就停止，能节省多少？",
    "7B AWQ 复测原 B 组，按组打乱执行顺序。计入建缓存、生成、检测和实际重试。复用 42 批。",
    ["策略", "草稿步数", "重算批", "冗余批", "偏离", "生成秒", "峰值 MiB"],
    [
        [
            label,
            v["steps"],
            v["calls"],
            v["redundant"],
            v["errors"],
            v["total_s"],
            round(v["peak"], 2),
        ]
        for k, label in [
            ("native", "普通复用"),
            ("full", "完整草稿"),
            ("early", "首警停止"),
        ]
        for v in [stop[k]]
    ],
    [27, 192, 346, 475, 602, 712, 858],
    r"\tau=\min(\{t:\min_i g_{i,t}\leq 1/64\}\cup\{32\})",
    (
        "干预",
        "同一模型使用相同阈值。首警停止丢弃终止标记并重新执行整批。将实际输出前缀、首次报警步和冷参考逐一核对。步数按批内同步解码步计，包含触发步。",
    ),
    (
        "解读",
        f"首警停止相对完整草稿耗时变化 {stop['early']['vs_full'][0]:+.2f}%，相对普通复用 {stop['early']['vs_native'][0]:+.2f}%。同一进程内只有 14 个前缀组，不能推断跨设备收益。",
    ),
)
page(
    "mono20",
    "方向信息能把重算压到多少批？",
    "每行均为相同草稿的离线审计。数字依次为只用分差、再加方向归一化分差、再加第三名间隔。",
    ["测试集", "首次偏离", "校准后报警批", "三维漏批", "事后下限"],
    [
        [
            label,
            v["calibrated1"]["flips"],
            " / ".join(str(v[f"calibrated{i}"]["triggered"]) for i in (1, 2, 3)),
            v["calibrated3"]["missed_batches"],
            " / ".join(str(v[f"retrospective{i}"]["triggered"]) for i in (1, 2, 3)),
        ]
        for k, label in [
            ("dir-q", "Qwen 0.5B B"),
            ("trial", "Qwen 0.5B C"),
            ("dir7", "Qwen 7B B"),
        ]
        for v in [follow["frontier"][k]]
    ],
    [27, 234, 417, 650, 817],
    r"D(F)=\bigcup_{f\in F}\{x:x_i\leq f_i,\ \forall i\}",
    (
        "条件",
        "只考虑逐步无记忆、间隔变小不会取消报警、要求在首次分歧点报警的规则。所有可行集合都包含各首次分歧点向下延伸的区域，取并集可达下限。",
    ),
    (
        "边界",
        "下限使用测试标签，不能作为部署结果。冻结三维规则在 7B 和 0.5B C 组各漏一批。Smol 无正例，无法验证检出率。",
    ),
)

src = "results/dispatch/ablation21.json"
ablation = p.read("dispatch/ablation21")
for code, key, title, legend, labels in [
    (
        "kv21",
        "component",
        "恢复 K 或 V 能修复首个偏离吗？",
        "同一数学题 C 组，138 条复用请求，42 次后缀调用。时长不含预先建立缓存、冷标签与调度。",
        [
            ("native", "普通复用"),
            ("k", "只换 K"),
            ("v", "只换 V"),
            ("kv", "K 与 V"),
            ("front", "前十二层 KV"),
            ("back", "后十二层 KV"),
            ("adaptive", "逐位置择一"),
            ("lanes", "全部投影"),
        ],
    ),
    (
        "op21",
        "operators",
        "哪些线性投影改变了最终输出？",
        "Qwen2.5-0.5B，原有 9 条偏离。列出全部单项、模块和逐项去除。峰值为框架分配量。",
        [
            (k, k)
            for k in [
                "native",
                "qkv",
                "o",
                "up",
                "down",
                "qkv+o",
                "up+down",
                "qkv+up+down",
                "o+up+down",
                "qkv+o+up",
                "qkv+o+down",
                "lanes",
            ]
        ],
    ),
]:
    page(
        code,
        title,
        legend,
        ["干预", "恢复", "新增", "剩余偏离", "后缀秒", "峰值 MiB"],
        [
            [
                label,
                len(x["fixed"]),
                len(x["introduced"]),
                len(x["errors"]),
                x["suffix_s"],
                round(x["peak"], 2),
            ]
            for k, label in labels
            for x in [ablation[key][k]]
        ],
        [26, 286, 405, 521, 709, 848],
        r"E_{\rm final}=9-N_{\rm fixed}+N_{\rm new}",
        (
            "方法",
            "按原行号将后缀投影输入放回原矩阵，前缀缓存保持普通路径。逐位置规则选择最大绝对变化更大的 K 或 V。完整投影另含查询、注意力输出及前馈层。",
        ),
        (
            "范围",
            "两轮使用相同题号。逐次核对钩子实际执行数、前缀命中和冷、热基线。仅报告输出序列，不能从输出一致推断内部张量相同。",
        ),
    )

page(
    "pairs21",
    "两类投影能否替代全投影恢复？",
    "Qwen2.5-0.5B 两组历史数学题，每组 138 条复用。后缀耗时不包含建缓存和请求排队。",
    ["组别", "恢复内容", "修复", "新增", "偏离", "后缀秒", "峰值 MiB"],
    [
        [
            g,
            label,
            len(x["fixed"]),
            len(x["introduced"]),
            len(x["errors"]),
            x["suffix_s"],
            round(x["peak"], 2),
        ]
        for g, key in [("C", "pairs"), ("B", "verify")]
        for k, label in [
            ("native", "普通复用"),
            ("down", "前馈下投影"),
            ("o+down", "注意力输出与下投影"),
            ("lanes", "全投影"),
        ]
        for x in [ablation[key][k]]
    ],
    [25, 121, 395, 512, 620, 743, 862],
    r"S=\{W_O,W_{\rm down}\}",
    (
        "组合",
        "C 组枚举四类投影的 16 种子集。全部无偏离的四种组合都同时含注意力输出和前馈下投影。仅恢复下投影会新增 math-6865 偏离。",
    ),
    (
        "限制",
        "只在当前批宽、GPU、后端与模型上干预。两组均为历史题，不具备新题盲测的独立性。后缀时间下降只相对全投影成立。",
    ),
)

src = "results/dispatch/transfer22.json"
od7 = p.read("dispatch/transfer22")["awq"]
page(
    "od22",
    "两类投影能否迁移到 7B AWQ？",
    "B 组历史数学题。42 个复用批次，96 条请求，512 至 8192 词元。仅计后缀生成。",
    ["方法", "修复", "新增", "偏离", "生成秒", "峰值 MiB"],
    [
        [
            name,
            len(v["fixed"]),
            len(v["introduced"]),
            len(v["errors"]),
            v["seconds"],
            round(v["peak"], 2),
        ]
        for k, name in [
            ("native", "普通复用"),
            ("o", "注意力输出"),
            ("down", "前馈下投影"),
            ("o+down", "两类投影"),
            ("pad64", "两类投影补 64"),
            ("lanes", "全部投影"),
        ]
        for v in [od7[k]]
    ],
    [25, 256, 400, 540, 685, 844],
    r"E_{O+D}=2-0+2=4",
    (
        "迁移失败",
        "两类投影保留原有两条偏离并新增 math-4559 与 math-405。补 64 行开销仅 3.23%，但仍偏离三条。全部投影恢复两条，成本上升 138.19%。",
    ),
    (
        "范围",
        "核对归档冷参考与热草稿，按实际调用次数检查钩子。8192 输入恢复最后一个 4096 词元块的行布局。量化、宽度和模型共同变化，不能认定单一根因。",
    ),
)
page(
    "ledger",
    "哪些成果值得合并为论文？",
    "保留负例与重叠范围。详细历史、版本和证据清单见仓库总账。",
    ["证据", "归属", "判断"],
    [
        ["局部误差下降仍新增偏离", "研究一", "支持局部误差不足以保证序列一致"],
        ["八次首次分歧的候选验证", "研究一", "解释局部复核的边界"],
        ["双阶段干预和实际行数选核", "研究一", "主结果，限定已测形状和后端"],
        ["重算批次、误报与队列", "研究二", "需独立部署负载和成本对照"],
        ["命中率、量化与缓存工程", "共享附录", "同一目标去重，避免重复发表"],
    ],
    [36, 380, 553],
    r"\text{ID agreement}\ \ne\ \text{task accuracy}",
    (
        "投稿判断",
        "第一项有机制反例、干预和配对复现，可准备系统测量方向的外审稿。第二项仍需独立材料。实验质量不能直接换算为期刊分区。",
    ),
    (
        "优先补证",
        "量化算子逐层干预、独立 GPU 代际、直接论文基线及生产负载尾延迟。当前证据不足以承诺普遍无损或速度与显存同时改善。",
    ),
)
finish("kernel_zh.pdf", "KV 缓存复用的实际行数选核与量化迁移", lines)
