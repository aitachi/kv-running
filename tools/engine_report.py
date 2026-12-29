"""Generate the engine report, SVG panels, Markdown tables and README section."""
import research_report as p

p.pages.clear()
p.ART = p.DOC/"engine"
p.TMP = p.TMP.parent/"engine_pages"
p.ART.mkdir(exist_ok=True)
p.TMP.mkdir(exist_ok=True)
p.REPO = "https://github.com/aitachi/kv-running/blob/main/"
data = p.read("engine/summary")
models = list(zip(("Qwen2.5", "SmolLM2"), data.values()))
d0, d1 = data.values()


def table(headers, lines, cols, top=125, height=44):
    p.box(24,top,952,height,p.N)
    for j,row in enumerate([headers]+lines):
        y = top+j*height
        if j:
            p.box(24,y,952,height,p.L if j%2 else p.S)
        for x, value in zip(cols,row):
            p.txt(x, y+height/2, str(value), 17, p.N if j else p.W, bold=not j)


def mechanism():
    p.header("引擎内决策  /  比较同一历史上的前两名", "每块保留两名候选。全局第二名来自胜出块的第二名，或其他块的第一名。")
    p.node(24,147,260,"01   命中前缀","记录命中的页与租期",p.B)
    p.node(370,147,260,"02   归约 logits","1024 项一块，保留前二",p.T)
    p.node(716,147,260,"03   检查间隔","取校准值与尺度下限较大者",p.B)
    p.arrow(287,190,366,190)
    p.arrow(634,190,712,190)
    p.line(844,233,844,276,p.T)
    p.line(844,276,500,276,p.O)
    p.arrow(500,276,500,356,p.O)
    p.arrow(844,276,844,356,p.T)
    p.txt(517,310,"低间隔",18,p.O)
    p.txt(858,310,"通过",18,p.T)
    p.arrow(155,233,155,356,p.B)
    p.txt(169,299,"下次分配前",18,p.B)
    p.node(24,360,260,"空闲页延后淘汰","任一块仍可被重新分配",p.B)
    p.node(370,360,260,"立即结束草稿","新盐值重算，验证零命中",p.O)
    p.node(716,360,260,"返回赢家 ID","继续生成，整段缓冲",p.T)
    p.txt(24,495,"只在隔离实验进程中启用。标记碰撞会触发保守重算，未开启生产流式输出。",17,p.M)


def forest():
    p.header("相对普通复用的延迟变化  /  同配置配对", "点为均时变化，横线为 95% 区间。负值更快。橙色虚线位置对应历史开销 +8.35%。")
    series = []
    for label, d in models:
        for arm, x in [("完整复查",d["serial"]["arms"]["late"]),("提前停止",d["serial"]["arms"]["early"]),
                       ("八路整批",d["batch"]["early"]),("快速联合",d["fast"]["joint"])]:
            series.append((label,arm,x))
    limit = max(10, int(max(abs(k) for _,_,x in series for k in x["ci"])/5+1)*5)
    pos = lambda t: 530+240*t/limit
    for t in [-limit,-limit/2,0,limit/2,limit]:
        p.line(pos(t),134,pos(t),460,p.M if not t else p.G,1.2)
        p.txt(pos(t),490,f"{t:g}%",16,p.M,"center")
    for j in range(16):
        p.line(pos(8.349),135+j*20,pos(8.349),145+j*20,p.O,2)
    for j,(label,arm,x) in enumerate(series):
        y = 153+j*40
        col = p.T if j<4 else p.B
        if j%4==0:
            p.txt(24,y,label,18,col,bold=True)
        p.txt(145,y,arm,17,p.N)
        p.line(pos(x["ci"][0]),y,pos(x["ci"][1]),y,col,3)
        p.dot(pos(x["pct"]),y,6,col)
        p.txt(965,y,f'{x["pct"]:+.2f}%',18,col,"right",True)


def audit():
    p.header("短回答  /  从草稿分歧到最终输出", "每个模型 324 条留出请求。以普通复用为速度基准，以同一引擎的独立冷序列为一致性参照。")
    lines = []
    for label,d in models:
        for a,t in zip(("cold","warm","late","early"),("零命中","普通复用","完整复查","提前停止")):
            x = d["serial"]["arms"][a]
            lines.append((label if a=="cold" else "", t,f'{x["mean"]:.2f}',f'{x["p95"]:.2f}',x["retries"],x["diff"]))
    table(["模型","路径","均值 ms","P95 ms","重算","分歧"], lines, (42,220,410,565,755,895),120,42)


def risk():
    p.header("阈值消融  /  同一草稿轨迹回放", "图中仅变化拒绝阈值。漏检计数不包含重新计算后仍与原冷输出不同的情况。")
    for col, (label,d) in enumerate(models):
        x0 = 28+col*484
        p.txt(x0,142,label,21,p.N,bold=True)
        p.txt(x0+157,142,"重算次数",17,p.B)
        p.txt(x0+367,142,"漏检",17,p.O)
        replay = d["serial"]["replay"]
        for j,v in enumerate(replay):
            y = 197+j*42
            p.txt(x0,y,f'{v["tau"]:.6g}',16,p.N)
            w = v["retries"]/max(1,replay[-1]["retries"])*145
            if w:
                p.box(x0+133,y-8,w,16,p.B)
            p.txt(x0+147+w,y,str(v["retries"]),17,p.B)
            p.txt(x0+380,y,str(v["missed"]),18,p.O,bold=True)
    p.txt(24,504,"蓝条在各模型内按最大重算数缩放。阈值越大，更多已一致的请求也可能被重复执行。",17,p.M)


def batch():
    p.header("每批 8 条  /  共 75 批额外数学题", "每个模型 600 条。吞吐按批完成时间之和计算，分歧按单条请求的全部生成 token 判定。")
    lines = []
    for label,d in models:
        for k,t in [("cold","零命中"),("warm","普通复用"),("early","提前停止")]:
            a = d["batch"][k]
            lines.append([label if k=="cold" else "",t,f'{a["batch_ms"]:.2f}',f'{a["qps"]:.2f}',a["retries"],a["diff"]])
    table(["模型","路径","整批 ms","请求 / 秒","重算","分歧"],lines,(42,210,397,565,762,888),126,46)
    p.txt(25,495,"被拒绝行在原批结束后合批重算。重算时批形状可能改变，零命中不保证复现原冷序列。",17,p.M)


def quick():
    p.header("两级 Triton 归约  /  匹配短回答", "每模型 108 条，40 块池。固定、校准和联合均启用相同的空闲块调度，关闭组为普通复用。")
    lines = []
    for label,d in models:
        for a,t in [("lru","普通复用"),("fixed","固定 1/64"),("calibrated","仅校准"),("joint","校准与尺度")]:
            v = d["fast"][a]
            lines.append([label if a=="lru" else "",t,f'{v["mean"]:.2f}',f'{v["pct"]:+.2f}%',v["retries"],v["diff"]])
    table(["模型","路径","均值 ms","相对普通","重算","分歧"],lines,(42,213,395,560,751,895),120,42)


def residency():
    p.header("一词输出压力测试  /  在同池内比较淘汰策略", "每档 8 段。展示联合路径相对同一池原生复用的均时变化。最后两列为累计命中 token 数。")
    lines = []
    for label,d in models:
        for key,b in [("large",64),("small",40)]:
            for group,t in [("quiet","低"),("busy","高")]:
                a = d[key][group]
                lines.append([label if group=="quiet" and b==64 else "",b,t,f'{a["joint"]["pct"]:+.2f}%',
                              a["lru"]["hits"],a["joint"]["hits"]])
    table(["模型","块数","压力","均时变化","普通命中","联合命中"],lines,(42,210,340,461,650,825),120,42)


def memory():
    p.header("实际分配  /  KV 存储与进程峰值分开测量", "单位 MiB。对底层存储地址去重。峰值从预热后开始记录，包含整段压力实验的所有对照。")
    for j,(label,d) in enumerate(models):
        y = 151+j*170
        p.txt(30,y,label,21,p.N,bold=True)
        for k,(name,t,c) in enumerate([("large","64 块",p.B),("small","40 块",p.T)]):
            x=d[name]
            yy=y+47+k*50
            p.txt(30,yy,t,18,p.M)
            w=x["kv_MiB"]*4.6
            p.box(135,yy-13,w,26,c)
            p.txt(147+w,yy,f'{x["kv_MiB"]:.2f}',18,c,bold=True)
            p.txt(950,yy,f'分配峰值  {x["peak_MiB"]:.2f}',18,p.N,"right")
    p.txt(25,504,"柱长只反映 KV。缩小物理池与动态改变空闲块的淘汰优先级是两个独立操作。",17,p.M)

def pair(fn):
    return "、".join(fn(d) for _,d in models)


def chapter(slug, fn, title, deck, eq, notes, src="results/engine/summary.json"):
    p.chapter(slug,fn,title,deck,eq,notes,src,src)


chapter("comparison",forest,"引擎内复查能追回多少延迟？",
        "数值稳定性感知 KV 复用   /   Qwen2.5-0.5B 与 SmolLM2-135M   /   RTX 3070 Laptop · vLLM 0.30.0",
        [r"\Delta=100\left(\frac{\sum_i T_{\mathrm{policy},i}}{\sum_i T_{\mathrm{reuse},i}}-1\right)"],
        [("如何读图","各行都使用本配置内的普通复用作基准。按簇配对抽样 4000 次。区间若跨零，无法区分真实加速与计时波动。串行、整批、快速联合分别有 324、75 批和 108 条配对观测。"),
         ("历史数字的边界","此前客户端联合路径慢 8.35%。本次改为引擎内采样，执行器、接口和调度条件均有变化。历史点估计只作定位，不能将所有差值归因于内核。")])

chapter("mechanism",mechanism,"低间隔时，停止尚未提交的草稿",
        "单进程 vLLM V1   /   直接处理候选分数   /   新盐值发起独立重算",
        [r"\gamma_t=z_{t,(1)}-z_{t,(2)},\qquad \mathrm{stop}\Longleftrightarrow\gamma_t\leq T_t"],
        [("算法实现","审计版本保留每步分差用于核查。快速版本将前两名归约、阈值比较与返回 ID 放入两个 Triton 内核。单路 GPU 测试通过 576 个对照，含并列、边界和非整块词表。"),
         ("为何仍需缓冲","风险可能在最后一步才出现。提前停止可以少算后续草稿，但需要重算整个回答。已经发布的流式内容无法撤回。")],"examples/engine_margin.py")

chapter("audit_rows",audit,"少算草稿不一定缩短总耗时",
        "每模型先校准 108 条，再按文章、题号与压力编号留出 324 条。贪心解码最多 8 步。",
        [r"T_{\mathrm{early}}=T_{\mathrm{draft}}(1{:}k)+\mathbf{1}_{\mathrm{reject}}T_{\mathrm{fresh}}+T_{\mathrm{control}}"],
        [("提前停止与完整复查的对照","按 Qwen、Smol 顺序，草稿净减少 "+pair(lambda d:str(d["serial"]["saved_steps"]))+" 步，平均耗时相对完整复查变化 "+pair(lambda d:f'{d["serial"]["early_vs_late"]["pct"]:+.2f}%')+"。计时包含重算，前缀预热单列在外。"),
         ("分歧与质量","比较的是整个输出 ID 序列。若参考输出本身错误，复现它也无法提高任务质量。模型规模、上下文长度和单机测试限制了结论。")])

chapter("risk",risk,"阈值随校准失败样本而变化",
        "在校准阶段记录错误草稿的最小间隔，正确草稿记零。取样本最大值作为冻结阈值。",
        [r"S_i=\mathbf{1}_{Y^w_i\ne Y^c_i}\min_t\gamma_{i,t},\qquad\tau_n=\max_{i\leq n} S_i",
         r"\Pr(\mathrm{accept},Y^w\ne Y^c)\leq\Pr(S_{n+1}>\tau_n)\leq 1/(n+1)"],
        [("秩界的证明与适用条件","若分数可交换，新分数成为唯一严格最大值的概率至多为 1/(n+1)。该界不包含冷重算再次偏离的概率，也不保证给定校准集时的条件风险。"),
         ("当前数据不能直接套用","两模型阈值分别为 "+pair(lambda d:str(d["serial"]["tau"]))+"。同篇多问、固定任务配比和不同批形状限制可交换性。图中按已测轨迹回放，不代表实际服务计时。")],"docs/engine_study.md")

chapter("batch",batch,"换批重算能否恢复原输出？",
        "GSM8K 额外样本   /   共 1200 个模型与题目组合   /   预先构建 1536 token 前缀",
        [r"Q_{\mathrm{batch}}=\frac{600}{\sum_{j=1}^{75}T_j\ (\mathrm{s})}"],
        [("批次时间","与本批普通复用相比，提前停止加重算的整批均时分别变化 "+pair(lambda d:f'{d["batch"]["early"]["pct"]:+.2f}%')+"。本实验按批计量，不能解释成单请求在线吞吐或尾延迟。"),
         ("执行路径","按行检测与停止由 PyTorch topk 完成，触发后合批重算。不同批次可能更换规约路径，不能将单路阈值的风险结论自动外推到多路。")],"examples/engine_batch.py")


def retry_page():
    p.header("重算反例  /  重新提交原批次或只提交触发行", "对所有触发批次重新启动独立引擎复验。以首次整批零命中输出为参照，比较相同触发行。")
    lines = []
    for label,d in models:
        r=d["retry"]
        v=d["batch"]["early"]
        lines.append([label,v["corrected"],v["introduced"],r["n"],r["prior_retry_diff"],r["subset_diff"],r["full_diff"]])
    table(["模型","修复","新增","重算行","原偏离","缩批偏离","全批偏离"],lines,(42,210,316,429,558,694,844),134,52)
    p.txt(32,330,"所有被拒绝批次的重算总时间（秒）",20,p.N,bold=True)
    for j,(label,d) in enumerate(models):
        v=d["retry"]
        p.txt(34,395+j*63,label,18,p.N)
        p.txt(212,395+j*63,f'{v["batches"]} 个批次',18,p.M)
        p.txt(424,395+j*63,f'缩批  {v["cost_ms"]["subset"]/1000:.2f} s',19,p.B,bold=True)
        p.txt(713,395+j*63,f'全批  {v["cost_ms"]["full"]/1000:.2f} s',19,p.T,bold=True)


chapter("retry_shape",retry_page,"缩小重算批次会改变哪些答案？",
        "事后诊断   /   逐条对齐触发行，再对比两种重算形状。计时只含重算部分。",
        [r"D_{\mathrm{after}}=D_{\mathrm{before}}-N_{\mathrm{corrected}}+N_{\mathrm{introduced}}"],
        [("先看逐条迁移","Qwen 的八路策略修复 3 条但新增 3 条。Smol 的普通复用原本全同，重算后新增 3 条。缩小批次会同时改变批大小、内容和矩阵形状，不能据此锁定具体内核。"),
         ("工程选择","在要求严格复现的业务中，不应默认启用缩批重算。原批复算需要重复处理已经完成的请求。建议用独立状态位和受控批形状进一步复验。")],"examples/engine_retry.py")

chapter("quick",quick,"让阈值随当前候选分数变化",
        "同一引擎比较固定阈值、校准最大值及带尺度保护的校准阈值。只对真实前缀命中启动检测。",
        [r"T_t=\max\left(\tau_n,\frac{|z_{(1)}|+|z_{(2)}|}{2046}+2^{-24}\right)",
         r"|z^c_j-z_j|\leq |z_j|/2047+2^{-25}"],
        [("条件性结论","若所有候选均满足第二式，且间隔严格大于第一式，赢家下界高于其他候选上界。沿相同历史归纳，可得相同贪心序列。"),
         ("不能声称无损","该上界是外加假设。FP16 末次舍入无法约束上游注意力误差。快速路径使用 FP32 计算阈值，未做有向舍入认证。")],"docs/engine_study.md")

chapter("residency",residency,"热点前缀能否抵抗短时竞争？",
        "先重复访问同一示例前缀，再交替插入一次性文档和热点请求。计时包含建缓存和淘汰。",
        [r"\mathrm{protect}(b,t)=\mathbf{1}\{0<t-t_{\mathrm{hit}}\leq5,\ \mathrm{ref}(b)=0,\ h_b=h_{\mathrm{hit}}\}"],
        [("空闲页调度","已命中的块获得五个后续请求的短租期。只将仍匹配、无人引用的块移到空闲队尾。未硬锁页面，没有减少可供分配的块数。"),
         ("压力与适用性","低压每轮插入一篇 768 token 文档，高压插入五篇。租期与到达模式匹配，适合验证机制，仍需测超过租期的访问间隔、热点迁移和真实长会话。")],"examples/engine_residency.py")

chapter("memory",memory,"缩小 KV 池后，还要看进程峰值",
        "同一模型以 64 块与 40 块分别启动引擎。每块 64 token。物理池大小在启动时固定。",
        [r"M_{\mathrm{KV}}=2L\,H_{\mathrm{KV}}\,d_h\,b\,N_{\mathrm{blocks}}\times64"],
        [("物理容量与驻留顺序","两模型的 KV 张量存储均减少 37.5%。权重和临时激活不按这个比例缩小。峰值来自 PyTorch，不覆盖所有驱动与非框架工作空间。"),
         ("投稿判断","不能把一组的延迟、另一组的显存与第三组的分歧组合成同时改善。优先补充独立机器复验、大模型长生成、引擎原生状态位、全量验证及选择性高精度基线。")],"docs/engine_results.md")


def decision():
    p.header("三项目标  /  同一轨迹内能否同时改善？","一词压力实验，40 块联合相对 64 块原生。跨实例均时不控制系统负载，区间仅反映轨迹差异。")
    lines = []
    for label,d in models:
        c=d["cross"]["all"]
        lines.append((label, f'{c["pct"]:+.2f}%',f'[{c["ci"][0]:+.1f}, {c["ci"][1]:+.1f}]',
                      f'{d["large"]["kv_MiB"]:g} → {d["small"]["kv_MiB"]:g}',
                      f'{c["large_diff"]} → {c["small_diff"]}'))
    table(["模型","均时变化","区间 %","KV MiB","分歧条数"],lines,(42,231,403,631,849),132,52)
    p.txt(28,341,"短回答 · 同一 40 块池 · 每模型 108 条",20,p.N,bold=True)
    for j,(label,d) in enumerate(models):
        x=d["fast"]["joint"]
        p.txt(32,400+j*63,label,19,p.N)
        p.txt(218,400+j*63,f'开销 {x["pct"]:+.2f}%',19,p.O,bold=True)
        p.txt(490,400+j*63,f'分歧 {d["fast"]["lru"]["diff"]} → {x["diff"]}',19,p.T,bold=True)
        p.txt(764,400+j*63,f'重算 {x["retries"]} 条',18,p.M)


chapter("decision",decision,"尚无三项同时改善的证据",
        "双模型主实验共 2064 个模型与输入组合。快速归约和压力测试另作配对，存在重用。",
        [r"(\Delta T,\ \Delta M,\ \Delta D)<(0,0,0)\quad\mathrm{componentwise}"],
        [("可用的结论","短回答的联合开销点估计低于历史 8.35%，但两组区间都覆盖该数值。压力组可以减少 KV 分配，分歧没有进一步下降。普通复用继续作为默认对照。"),
         ("质量与泛化","八路数学题的首个数字匹配率在各路径均相同。Qwen 为 47/600，Smol 为 18/600。输出截断限制了解释，下一步需测完整答案、长解码与多设备。")],"docs/engine_results.md")

p.make_report("engine_study_zh.pdf","数值稳定性感知 KV 复用 · 引擎与双模型实证")

def change(v):
    if "ci" not in v:
        return "基准"
    l,h = v["ci"]
    return f'{v["pct"]:+.2f}% [{l:+.2f}%, {h:+.2f}%]'


def mdrow(label, a):
    return (f'|{label}|{a["mean"]:.2f}|{a["p95"]:.2f}|{change(a)}|'
            f'{a["retries"]}|{a["diff"]}|{a["post_retry_diff"]}|')


lines = ["# 两模型实测与消融明细", "",
         "[研究设计与证明](engine_study.md) · [PDF](engine_study_zh.pdf) · [机器可读摘要](../results/engine/summary.json)",
         "", "默认比较同一配置下的普通复用。负值表示均时较低。区间为配对簇 bootstrap 95% 百分位区间。分歧为与本配置零命中输出不一致的请求数。末列只统计实际重算后仍不同的请求。时间单位 ms。"]
head = ["", "|路径|均值|P95|均值相对变化 [95% 区间]|重算|分歧|重算后仍异|",
        "|---|---:|---:|---:|---:|---:|---:|"]
for name,d in data.items():
    s=d["serial"]
    lines += ["", f"## {name}", "", "### 串行留出 · 324 条", "",
              f'校准分歧 {s["cal_errors"]}/108，阈值 {s["tau"]}。普通复用与完整复查草稿差异 {s["draft_mismatch"]} 条。提前停止相对完整复查的草稿步数净减少 {s["saved_steps"]}，均时变化 {change(s["early_vs_late"])}。']+head
    for a,label in zip(("cold","warm","late","early"),("零命中","普通","完整复查","提前停止")):
        lines.append(mdrow(label,s["arms"][a]))
    lines += ["","#### 时序敏感性", "",
              "每 12 条相邻记录组成一块，按 27 块抽样。提前停止对普通复用的变化区间为 "
              +str(s["time_blocks"]["early"])+"%，完整复查为 "+str(s["time_blocks"]["late"])+"%。",
              "","|连续 108 条|零命中|普通|完整复查|提前停止|","|---|---:|---:|---:|---:|"]
    for i,v in enumerate(s["thirds"]):
        lines.append(f'|第 {i+1} 段|{v["cold"]:.2f}|{v["warm"]:.2f}|{v["late"]:.2f}|{v["early"]:.2f}|')
    lines += ["","#### 普通复用分歧案例","","|任务|题号|完整草稿最小间隔|提前重算|最终恢复|",
              "|---|---|---:|---|---|"]
    for c in s["cases"]:
        lines.append(f'|{c["group"]}|{c["key"]}|{c["gap"]}|{"是" if c["retry"] else "否"}|{"是" if c["restored"] else "否"}|')
    lines += ["","#### 阈值回放，不代表服务实测","","|阈值|拒绝|漏检|","|---:|---:|---:|"]
    for r in s["replay"]:
        lines.append(f'|{r["tau"]}|{r["retries"]}|{r["missed"]}|')
    lines += ["","### 八路批处理 · 75 批，共 600 题","",
              "|路径|整批均时|请求/秒|均时相对变化 [95% 区间]|重算|分歧|重算后仍异|","|---|---:|---:|---:|---:|---:|---:|"]
    for a,label in zip(("cold","warm","early"),("零命中","普通","提前停止")):
        v=d["batch"][a]
        lines.append(f'|{label}|{v["batch_ms"]:.2f}|{v["qps"]:.2f}|{change(v)}|{v["retries"]}|{v["diff"]}|{v["post_retry_diff"]}|')
    transitions=d["batch"]["early"]
    lines += ["",f'与普通复用逐条配对，提前停止修复 {transitions["corrected"]} 条分歧，引入 {transitions["introduced"]} 条新分歧。']
    rv=d["retry"]
    cost=rv["cost_ms"]
    lines += ["","#### 重算诊断 · 所有触发批次","",
              f'复验 {rv["batches"]} 批的 {rv["n"]} 个触发行。与原冷批次相比，首次重算偏离 {rv["prior_retry_diff"]} 条，再次缩批偏离 {rv["subset_diff"]} 条，保留原八路偏离 {rv["full_diff"]} 条。两种重算彼此相差 {rv["between"]} 条，缩批两次结果相差 {rv["subset_vs_first"]} 条。全批所有行与原冷输出共差 {rv["full_all_rows_diff"]} 条。缩批重算总耗时 {cost["subset"]:.2f} ms，原批重算 {cost["full"]:.2f} ms。']
    lines += ["","### 快速路径 · 108 条匹配输入，40 块"]+head
    for a,label in zip(("cold","lru","fixed","calibrated","joint"),("零命中","普通","固定 1/64","仅校准阈值","校准与尺度下限")):
        lines.append(mdrow(label,d["fast"][a]))
    for k,n in (("large",64),("small",40)):
        t=d[k]
        lines += ["",f"### 驻留 · {n} 块","",
                  f'实际 KV 存储 {t["kv_MiB"]:.2f} MiB，PyTorch 已分配峰值 {t["peak_MiB"]:.2f} MiB，保留峰值 {t["reserved_MiB"]:.2f} MiB。峰值为整个池实验统计，不能归属于单条策略。']
        for key,label in (("quiet","低压力 48 条"),("busy","高压力 112 条"),("all","合计 160 条"),("setup","高压首两条 · 事后分析"),("returns","高压热点回访 · 事后分析"),("competing","高压竞争文档 · 事后分析")):
            lines += ["",f"#### {label}","",head[1]+"累计命中 token|",head[2]+"---:|"]
            for a,desc in zip(("cold","lru","lease","guard","joint"),("零命中","原生复用","只调度","只检测","联合")):
                v=t[key][a]
                lines.append(mdrow(desc,v)+str(v["hits"])+"|")
    lines += ["","### 跨进程比较 · 40 块联合相对 64 块普通", "",
              "两者均与 64 块冷输出比较。单独列出两进程冷基线差异。区间只覆盖段间变化，无法消除启动次序、温度和时段偏差。",
              "", "|压力|均时变化 [95% 区间]|普通分歧|联合分歧|冷基线差异|","|---|---:|---:|---:|---:|"]
    for key,label in [("quiet","低"),("busy","高"),("all","合计")]:
        v=d["cross"][key]
        lines.append(f'|{label}|{change(v)}|{v["large_diff"]}|{v["small_diff"]}|{v["cold_changed"]}|')

quality = p.read("engine/quality")
qrows = ["", "## 短回答代理得分","",
         "SQuAD 首行规范化匹配，GSM8K 首个数字匹配。按正确题数列示。完整答案受最多 8 个 token 限制，不能当作标准榜单得分。",
         "","|模型|实验|题数|冷|普通|策略|","|---|---|---:|---:|---:|---:|"]
for label,d in zip(("Qwen2.5","SmolLM2"),quality.values()):
    for group,l in [("squad","SQuAD"),("gsm","GSM8K")]:
        for a,k,b,policy,num in [("serial","审计提前停止","warm","early",108),("fast","快速联合","lru","joint",36)]:
            z=d[a][group]
            qrows.append(f'|{label}|{l} · {k}|{num}|{z["cold"]}|{z[b]}|{z[policy]}|')
    z=d["batch"]
    qrows.append(f'|{label}|GSM8K · 八路|600|{z["cold"]}|{z["warm"]}|{z["early"]}|')
(p.DOC/"engine_results.md").write_text("\n".join(lines+qrows)+"\n",encoding="utf8")
