"""Build the paper supplement with the same typography as the main report."""
import research_report as p

p.pages.clear()
p.ART = p.DOC / "stability"
p.TMP = p.TMP.parent / "stability_pages"
p.ART.mkdir(exist_ok=True)
p.TMP.mkdir(exist_ok=True)
p.REPO = "https://github.com/aitachi/kv-running/blob/main/"
d = p.read("stability/summary")
h = d["holdout"]
gate = h["all"]["gate"]
rng = gate["percentile95"]
g = h["gsm"]["gate"]
match = d["invariant"]
actions = d["actions"]
cases = d["cases"]
first, full = d["diagnostics"]["first"], d["diagnostics"]["min"]
randomized = d["random_control"]["gsm"]


def flow():
    p.header("在线决策  /  先判成本，后查数值风险", "门控只能使用当前请求、冻结的校准参数和草稿分数。独立冷请求只供离线评估。")
    p.node(22,140,245,"01  容量与净收益","单前缀上限 20 MiB",p.B)
    p.node(376,140,245,"02  前缀复用","生成最多 8 个 token",p.T)
    p.node(730,140,245,"03  最小间隔","检查每一步的前两名",p.B)
    p.arrow(268,183,374,183)
    p.arrow(624,183,728,183)
    p.txt(317,161,"准入",17,p.T,"center")
    p.node(22,357,245,"直接走冷路径",f'{actions.get("bypass",0)} 条不复用',p.N)
    p.node(376,357,245,"整条重新计算",f'{actions.get("retry",0)} 条低间隔回退',p.O)
    p.node(730,357,245,"提交草稿",f'{actions.get("accept",0)} 条通过检查',p.T)
    p.arrow(145,228,145,355)
    p.txt(159,291,"超预算或无净收益",17,p.M)
    p.arrow(854,228,854,355,p.T)
    p.txt(868,291,"大于阈值",17,p.T)
    p.line(781,226,781,282,p.O)
    p.line(781,282,498,282,p.O)
    p.arrow(498,282,498,355,p.O)
    p.txt(636,258,"不高于阈值",17,p.O,"center")
    p.txt(24,495,"统计口径为 324 条留出请求。整个回答先缓冲，未提交的草稿可以丢弃。",18,p.M)


def latency():
    p.header("服务实测  /  不同路径相对冷请求的均值变化", "负值表示更快。线段为配对、按簇重采样的 95% 百分位区间。每组 108 个请求。")
    groups = [("squad","SQuAD"),("gsm","GSM8K"),("stress","压力模板"),("all","合计")]
    for j,(arm,c,t) in enumerate([("warm",p.B,"直接热"),("probe",p.O,"热 + 候选"),("gate",p.T,"联合门控")]):
        p.dot(230+j*215,135,7,c)
        p.txt(248+j*215,135,t,17,c,bold=True)
    radius = max(abs(x) for k,_ in groups for arm in ("warm","probe","gate")
                 for x in h[k][arm]["percentile95"])
    limit = 10*(int(radius/10)+1)
    def pos(x):
        return 505 + x/limit*310
    for t in (-limit,-limit/2,0,limit/2,limit):
        p.line(pos(t),166,pos(t),485,p.M if not t else p.G,1.4)
        p.txt(pos(t),510,f"{t:.0f}%",17,p.M,"center")
    for i,(name,label) in enumerate(groups):
        y=202+80*i
        p.txt(24,y,label,19,p.N,bold=True)
        for j,(arm,c) in enumerate([("warm",p.B),("probe",p.O),("gate",p.T)]):
            a=h[name][arm]
            yy=y+22*(j-1)
            low,high=a["percentile95"]
            p.line(pos(low),yy,pos(high),yy,c,3)
            p.dot(pos(a["change_pct"]),yy,6,c)
            p.txt(955,yy,f"{a['change_pct']:+.2f}%",17,c,"right",True)


def evidence():
    p.header("决策证据  /  只检查第一个 token 会错过什么？","热探针相对独立冷请求的差异，位置从 1 开始。以下列出前四例，完整记录见统计摘要。")
    rows=[("请求","位置","首步间隔","最小间隔","动作","最终一致")]
    for case in cases[:4]:
        rows.append((case["group"]+" · "+case["key"][:6],str(case["position"]),
                     f'{case["first_gap"]:.5f}', f'{case["min_gap"]:.5f}',
                     case["action"],"是" if case["restored"] else "否"))
    table(rows,[34,250,361,530,710,860],128,54)
    p.txt(26,435,f'仅首步触发命中 {first["tp"]} 例，误报 {first["fp"]} 例。逐步最小间隔命中 {full["tp"]} 例，误报 {full["fp"]} 例。',20,p.T,bold=True)
    p.txt(26,493,"探针识别与真实重算分开统计。被前置规则绕过的请求，不计入实际触发回退的收益。",17,p.M)


def table(rows,xs,top,step):
    for i,row in enumerate(rows):
        p.box(20,top+step*i,960,step-2,p.N if i==0 else p.L if i%2 else p.S)
        for x,value in zip(xs,row):
            p.txt(x,top+step*(i+.5),value,18,p.W if i==0 else p.N,bold=i==0)


def comparators():
    p.header("独立控制  /  108 条同输入请求", "每类选 36 个独立簇，每簇一条。各行差异只同本后端的冷请求比较。")
    rows=[("实例与策略","均值 ms","p95 ms","ID 差异","样本数")]
    for label,r in [("默认 · 冷",match["matched_default"]["cold"]),("默认 · 热",match["matched_default"]["warm"]),
                    ("默认 · 联合",match["matched_default"]["gate"]),("不变模式 · 冷",match["cold"]),("不变模式 · 热",match["warm"])]:
        rows.append((label,f'{r["mean_ms"]:.2f}',f'{r["p95_ms"]:.2f}',str(r["changed"]),str(r["n"])))
    table(rows,[40,350,530,690,864],125,53)
    p.txt(25,487,f'更换计算模式后，两个冷基线彼此有 {match["changed_cold_backend"]} 条输出不同。跨实例的时钟与系统负载未锁定。',18,p.O)


def limits():
    p.header("相关工作  /  方法定位与证据缺口","CCF A 指正式会议类别。预印本另列，未把摘要中的性能数字当成这里的对照结果。")
    table([("方向","已有工作","本项目还需验证"),
           ("选择性重算","ProphetKV · ICML 2026","层级、token 级修复对照"),
           ("分层缓存","Strata · OSDI 2026","真实页池、传输、并发"),
           ("间隔门控","arXiv:2609.26621","选择性 FP32 输出头"),
           ("严格一致性","VeriCache / Vosti 预印本","全量验证或形式化保证"),
           ("跨引擎分歧","arXiv:2609.04748","多模型、跨卡与长序列")],
          [40,285,634],131,56)
    p.txt(26,508,"研究建议  /  先检验稀有事件风险，再验证跨硬件的收益。",18,p.T,bold=True)


p.chapter("flow",flow,"数值稳定性感知的 KV 自适应复用",
          "研究增补  /  Qwen2.5-0.5B-Instruct  ·  vLLM 0.30.0  ·  FP16  ·  RTX 3070 Laptop",
          [r"g(x)=\min_{1\leq t\leq m}\left(\log p_{t,(1)}-\log p_{t,(2)}\right),\qquad \tau=0.015625",
           r"U_c=\frac{1}{|C_c|}\sum_{i\in C_c}\frac{T_{c,i}-T_{p,i}-\mathbf{1}[g_i\leq\tau]T_{c,i}}{B_i}"],
          [("如何决定是否复用","对每类校准数据计算每字节的平均净节省。冷路径耗时减去热探针与可能的重算成本。仅当净收益为正且字节数未超限时准入。未见分组默认绕过。"),
           ("阈值从何而来","108 条校准样本没有出现 ID 分歧，沿用原先探针给出的阈值下限。它是经验策略，不能当成误差上界。若间隔不大于阈值，使用新盐值发起零命中重算。")],
          "实现  /  examples/stability_policy.py","examples/stability_policy.py")

p.chapter("latency",latency,"把探针和重算计入用户等待时间",
          "三类输入各 144 条，先用 36 条校准，再测 108 条。各路径在同一请求内部随机排序。",
          [r"\Delta=100\left(\frac{\sum_i T_{\mathrm{gate},i}}{\sum_i T_{\mathrm{cold},i}}-1\right)"],
          [("端到端口径",f'联合路径均值 {gate["mean_ms"]:.2f} ms，较冷路径变化 {gate["change_pct"]:+.2f}%，区间 [{rng[0]:.2f}%, {rng[1]:.2f}%]。冷路径定义为同实例零命中。计时排除前缀预热与旁路测量。'),
           ("不要把一次请求当作一个独立会话","按数据集分层，SQuAD 按文章、GSM8K 按问题、压力测试按编号抽样。重采样 4000 次。共享模板、同一服务器与时间相关性仍限制外推。")],
          "数据  /  results/stability/summary.json","results/stability/summary.json")

p.chapter("events",evidence,"分歧可能发生在生成的后半段",
          "首步与最小间隔均取自同一份热探针。线上联合策略还有成本准入，不能与纯阈值回放混算。",
          [r"P(X\geq k)=\sum_{j=k}^{\min(F,R)}\frac{\binom{F}{j}\binom{N-F}{R-j}}{\binom{N}{R}}"],
          [("相同重算预算下的随机对照",f'准入的 {randomized["n"]} 条中有 {randomized["flips"]} 条草稿分歧。重算 {randomized["retries"]} 条，命中 {randomized["targeted_caught"]} 条。等预算均匀抽取时达到该命中数的概率为 {randomized["probability_at_least_observed"]:.4f}。仅作描述性参照。'),
           ("一致性与任务质量",f'普通热路径相对冷路径有 {h["all"]["warm"]["changed"]} 条 ID 差异；实际联合策略为 {gate["changed"]} 条。恢复冷答案不保证答对。SQuAD 只评首行，GSM8K 只取首个数字，均为短输出代理。')],
          "数据  /  results/stability/adaptive.json","results/stability/adaptive.json")

p.chapter("controls",comparators,"比较机制时要先匹配计算模式",
          "批次不变配置设置 VLLM_BATCH_INVARIANT=1。两个实例分别启动，禁止把绝对差值当成因果效应。",
          [r"B=2\times24\times2\times64\times2\times n=12288n\ \mathrm{bytes}"],
          [("逻辑载荷",f'每请求拟复用前缀的平均逻辑载荷从 {d["logical_mib"]["warm"]:.2f} MiB 变为 {d["logical_mib"]["gate"]:.2f} MiB。该量没有去重。实际池固定为 64 块，每块 64 token，未证明物理显存下降。'),
           ("服务边界","请求串行，预热开销独立记录。最多生成 8 个 token，覆盖短答案与模板压力。全序列判定需要缓冲草稿，不能直接用于已经向用户流式发出的内容。")],
          "数据  /  results/stability/adaptive_inv.json","results/stability/adaptive_inv.json")

p.chapter("related",limits,"目前的贡献是有条件的实证结果",
          "投稿准备评估  /  单个模型与少数翻转样本不足以支撑面向所有引擎的一致性声明。",
          [r"p_{\mathrm{upper}}=1-0.05^{1/n}\qquad (0\ \mathrm{events,\ independent\ Bernoulli\ trials})"],
          [("零事件也需要报告不确定性","若独立同分布的 108 个样本无事件，单侧 95% 二项上界仍约为 2.74%。这里只演示样本量约束，不能把重复模板机械视为独立试验。"),
           ("下一轮应优先检验什么","冻结策略后扩大自然分歧样本，比较任务得分、风险与代价的前沿。在不同显卡、引擎与模型上复验，将 CPU 预热及失败恢复纳入在线压力测试。")],
          "文献矩阵与来源  /  docs/stability_literature.md","docs/stability_literature.md")
p.make_report("stability_study_zh.pdf", "数值稳定性感知的 KV 自适应复用")
