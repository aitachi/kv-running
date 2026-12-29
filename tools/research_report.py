"""Rebuild the illustrated report and GitHub section from the archived experiments."""
import json
import os
from pathlib import Path
from statistics import mean, median
import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.font_manager import FontProperties
from matplotlib.patches import FancyArrowPatch, Polygon, Rectangle, FancyBboxPatch
import pymupdf

BASE = Path(__file__).resolve().parents[1]
DOC = BASE / "docs"
ART = DOC / "figures"
ART.mkdir(exist_ok=True)
TMP = BASE / "build" / "report"
TMP.mkdir(parents=True, exist_ok=True)
FONT = os.getenv("KV_FONT", "C:/Windows/Fonts/msyh.ttc")
BOLD = os.getenv("KV_BOLD", "C:/Windows/Fonts/msyhbd.ttc")
mpl.rcParams.update({"pdf.fonttype": 42, "svg.fonttype": "path", "svg.hashsalt": "kv-running",
                     "mathtext.fontset": "stix", "axes.unicode_minus": False})
N, T, O, M, W = "#112D46", "#00796D", "#BB4928", "#476078", "#FFFFFF"
B, L, S, G = "#2964AA", "#E9F0F6", "#F3F7FA", "#D7E5EA"
PALE, PEACH = "#D7F1EA", "#FAE9E0"
modes = ["off", "small", "large", "chunked", "invariant", "invariant_off"]
labels = ["关闭复用", "36 块", "64 块", "关复用 · 分段", "不变模式 · 开", "不变模式 · 关"]


def read(name):
    return json.loads((BASE / "results" / (name + ".json")).read_text(encoding="utf8"))


a = read("ablation/summary")
ref = read("ablation/reference")["rows"]
kv = read("kv_cache_results")
qrows = read("kv_int8")["rows"]
pol = read("prefix_policy")
assert len(qrows) == 24 and len(pol) == 180
assert all(len(a[m]["rounds"]) == 12 for m in modes)
assert a["invariant_check"]["different_from_matched_off"] == 0


def val(key, factor=1, mode="channel", length=8192):
    return median(r[key] for r in qrows if (r["factor"], r["mode"], r["length"]) ==
                  (factor, mode, length))


def box(x, y, w, h, c, radius=0):
    obj = (FancyBboxPatch((x, y), w, h, boxstyle=f"round,pad=0,rounding_size={radius}")
           if radius else Rectangle((x, y), w, h))
    ax.add_patch(obj)
    obj.set(facecolor=c, edgecolor="none", zorder=1)


def txt(x, y, text, size=20, color=N, align="left", bold=False, width=None, url=None):
    font = FontProperties(fname=BOLD if bold else FONT, size=size * SCALE)
    obj = ax.text(x, y, str(text), fontproperties=font, color=color, va="center", ha=align,
                  zorder=5, url=url)
    if width:
        ext = obj.get_window_extent(renderer=fig.canvas.get_renderer())
        if ext.width > width * SCALE * fig.dpi / 72 + 1:
            raise ValueError((text, ext.width * 72 / fig.dpi / SCALE, width))


def line(x, y, u, v, color=G, lw=2, style="-"):
    ax.plot([x, u], [y, v], color=color, lw=lw*SCALE, ls=style, zorder=2)


def dot(x, y, r, c, marker="o"):
    ax.scatter(x, y, s=(2*r*SCALE)**2, marker=marker, color=c, linewidth=0, zorder=4)


def arrow(x, y, u, v, c=M):
    ax.add_patch(FancyArrowPatch((x, y), (u, v), arrowstyle="-|>", mutation_scale=16*SCALE,
                                 linewidth=2*SCALE, color=c, zorder=3))


def node(x, y, w, title, sub, c=T):
    box(x, y, w, 86, {T: PALE, B: L, O: PEACH, N: N}[c], 9)
    txt(x+w/2, y+27, title, 22, W if c == N else c, "center", True, w-10)
    txt(x+w/2, y+60, sub, 17, W if c == N else N, "center", False, w-8)


def header(title, note):
    txt(26, 36, title, 26, N, bold=True, width=948)
    txt(26, 78, note, 18, M, width=948)
    line(26, 105, 974, 105)


def stack(x, y, depth, colors):
    # Isometric physical pages. Each face is vector geometry.
    for i in range(depth):
        yy = y - 20*i
        def face(points, c):
            ax.add_patch(Polygon([(x+u, yy+v) for u, v in points], closed=True,
                                 facecolor=c, edgecolor=N, linewidth=.8*SCALE))
        face([(0,0),(117,39),(117,55),(0,16)], colors[0])
        face([(117,39),(204,-5),(204,11),(117,55)], colors[1])
        face([(0,0),(87,-44),(204,-5),(117,39)], colors[2])
    for i in range(1,4):
        line(x+117*i/4, yy+39*i/4, x+87+117*i/4, yy-44+39*i/4, N, 1)
        line(x+87*i/4, yy-44*i/4, x+117+87*i/4, yy+39-44*i/4, N, 1)


def cover():
    box(0, 0, 1000, 540, N)
    txt(40, 45, "KV-RUNNING     /     INFERENCE LAB                                     RESEARCH REPORT    01", 18, "#9BDDD4", bold=True)
    txt(40, 128, "KV 缓存与推理优化", 52, W, bold=True)
    txt(42, 205, "命中率、等待时间与输出一致性", 27, "#BBDAED")
    for i in range(4):
        stack(634+i*34, 135+i*79, 2, [("#3269A4","#15446C","#89B9EA"),
              ("#257C88","#165765","#71C8CF"),("#008879","#0B574F","#74DEB9"),
              ("#BD592F","#843D2A","#FFB57C")][i])
    for j, (v, label) in enumerate([("2,592", "服务计时请求"), ("36", "冷热配对"), ("24", "INT8 算例")]):
        x=42+195*j
        txt(x, 340, v, 37, W, bold=True)
        txt(x, 391, label, 19, "#B8D7E1")
    line(42, 453, 957, 453, "#3C5F78")
    txt(42, 493, "Qwen2.5-0.5B-Instruct     /     RTX 3070 Laptop     /     vLLM 0.30.0", 19, W)


def graph():
    header("知识图谱   /   哪些因素共同决定缓存收益？", "箭头标明关系。容量、时间与输出各自需要独立证据。")
    rows = [("模型结构", "层数、KV 头、精度", "决定", "每块字节数", "容量与内部碎片", "约束", "可驻留前缀", "物理块预算", B),
            ("访问轨迹", "顺序、长度、重复率", "影响", "可复用块", "完整页与淘汰策略", "减少", "预填充工作量", "仍需测量 TTFT", T),
            ("执行方式", "输入分段、浮点精度", "影响", "候选分数差", "近似并列时更敏感", "影响", "生成序列", "逐位比较 token ID", O)]
    for i,(l,u,e,m,v,f,r,w,c) in enumerate(rows):
        y=132+i*154
        node(24,y,235,l,u,c)
        node(382,y,235,m,v,c)
        node(740,y,235,r,w,c)
        for x,s in [(262,e),(620,f)]:
            arrow(x,y+45,x+117,y+45,c)
            txt(x+57,y+22,s,17,c,"center",True)
    line(857,218,857,252,B)
    line(857,252,500,252,B)
    arrow(500,252,500,286,B)
    txt(675,235,"限制命中",16,B,"center")
    arrow(500,374,500,436,T)
    txt(511,403,"改变计算分段",16,T)


def procedure():
    header("对照流程   /   先控制输入，再改变计算路径", "A 按问题交错，B 按文档分组。每次只在同一模式内配对，跨模式另比输出。")
    for i,(t,u) in enumerate([("01  固定输入","12 份文档 × 3 问"),("02  独立启动","6 种服务配置"),("03  探针预热","5 种长度 × 3 次"),("04  次序配对","ABBA 重复 3 次")]):
        x=20+249*i
        node(x,138,210,t,u,N if not i else B)
        if i: arrow(x-39,181,x,181)
    arrow(872,224,872,290)
    node(765,293,210,"05  校验样本","计数、冷启动、ID",B)
    for i,(x,t,u) in enumerate([(516,"06  对齐基线","同一请求、同一位置"),(267,"07  比较性能","配对变化与 p95"),(18,"08  决定是否启用","质量与延迟共同达标")]):
        node(x,293,210,t,u,T)
        arrow(x+249,336,x+210,336)
    arrow(621,380,621,451,O)
    txt(638,416,"输出有分歧",17,O)
    box(28,453,944,64,PEACH,8)
    txt(500,484,"保留差异 → 强制分段且关闭复用 → 比较首词候选 → 用 FP32 和批次不变模式复核",19,O,"center",True)


def service():
    header("服务实测   /   耗时、命中率与输出差异", "A 交错、B 分组。柱长为每轮平均秒数，差异数以关闭复用的首轮为基线，每组 216 条。")
    txt(22,137,"服务配置",18,M)
    txt(208,137,"A  交错",18,B,bold=True)
    txt(357,137,"B  分组",18,T,bold=True)
    txt(758,137,"命中率 A / B",17,M,"center")
    txt(927,137,"差异 A / B",17,M,"center")
    for i,mode in enumerate(modes):
        y=183+i*59
        st=a[mode]["stats"]
        if i==1:box(10,y-28,980,58,PEACH,5)
        txt(23,y,labels[i],18,bold=True)
        for j,(key,c) in enumerate([("A",B),("B",T)]):
            v=st[key]["total_ms"]/1000
            box(205,y-20+j*23,77*v,16,c)
            txt(213+77*v,y-12+j*23,f"{v:.3f}",16,c,bold=True)
        hits=[st[k]["hit_pct"] for k in "AB"]
        txt(758,y," / ".join(f"{v:.2f}%" if v else "0%" for v in hits),16,N,"center")
        txt(927,y," / ".join(str(st[k]["control_changes"]) for k in "AB"),20,O if i else N,"center",True)
    txt(24,519,"不变模式的开 / 关指前缀复用。跨模式分开启动，耗时不宜直接解释为单项优化效果。",16,M)


def forest(lengths=False):
    if lengths:
        header("已驻留前缀   /   热请求相对冷请求的耗时变化","6 对 × 6 种长度。左侧更快，菱形为配对中位数，最右列为输出 ID 改变的对数。")
        data=[(n+" token",v["deltas_pct"],v["paired_median_pct"],len(v["differences"])) for n,v in a["lengths"].items()]
        lo,hi=-60,30
    else:
        header("六轮配对   /   分组相对交错的耗时变化","每个圆点对应相邻的 A、B 两轮，菱形为六对中位数。横线仅表示观察范围，不是置信区间。")
        data=[(l,a[m]["pair_delta_pct"],a[m]["median_pair_delta_pct"],sum(x<0 for x in a[m]["pair_delta_pct"])) for l,m in zip(labels,modes)]
        lo,hi=-30,30
    def pos(v):
        return 202+(v-lo)/(hi-lo)*518
    for t in range(lo,hi+1,10):
        x=pos(t)
        line(x,160,x,505,M if t==0 else G,2 if t==0 else 1)
        txt(x,135,f"{t}%",15,M,"center")
    txt(815,135,"中位变化",17,M,"center")
    txt(936,135,"ID 差异" if lengths else "分组更快",17,M,"center")
    for i,(label,d,med,num) in enumerate(data):
        y=188+57*i
        txt(23,y,label,18,bold=True)
        line(pos(min(d)),y,pos(max(d)),y,"#AAC0CF",3)
        for j,v in enumerate(sorted(d)):
            dot(pos(v),y+(-6 if j%2 else 6),5,B)
        c=T if med<0 else O
        dot(pos(med),y,8,c,"D")
        txt(815,y,f"{med:+.2f}%",19,c,"center",True)
        txt(936,y,f"{num}/6",19,O if lengths and num else N,"center",True)
    txt(204,519,"更快",16,T)
    txt(718,519,"更慢",16,O,"right")


def divergence():
    header("首个生成位置   /   Define 相对 What 的分数差","正值倾向 Define，零表示返回值并列。每格为三次重复的相同结果，列为指定预热长度。")
    for j,n in enumerate([0,64,128,192,256]):
        txt(270+j*155,139,f"{n} token",17,M,"center")
    for i,m in enumerate(modes):
        y=180+i*55
        txt(22,y,labels[i],18,bold=True)
        for j,rows in enumerate(a[m]["probes"].values()):
            assert rows[0]==rows[1]==rows[2]
            v=rows[0][1]
            color=PEACH if not v else PALE if v<.01 else T
            box(195+j*155,y-25,150,49,color,5)
            txt(270+j*155,y,str(v) if v else "0",19,W if color==T else N,"center",True)
    txt(22,511,"关复用的各组实际命中均为零。并列时，本次默认冷路径生成 What。",17,M)


def precision():
    header("独立精度对照   /   同一输入，五个切分位置","Transformers eager 直接读取 logits。正值表示 Define 领先，负值表示 What 领先。")
    def py(v):
        return 318-v*12400
    for v in [.012,.006,0,-.006,-.012]:
        line(112,py(v),965,py(v),M if not v else G)
        txt(95,py(v),f"{v:+.3f}",16,M,"right")
    for dtype,c,direction in [("torch.float32",B,-1),("torch.float16",O,1)]:
        pts=[(168+i*185,py(r["margin"]),r["margin"]) for i,r in enumerate([r for r in ref if r["dtype"]==dtype])]
        for (x,y,v),(u,w,_) in zip(pts,pts[1:]):line(x,y,u,w,c,3)
        for x,y,v in pts:
            dot(x,y,7,c,"D" if direction>0 else "o")
            txt(x,y+(direction*25 if v else -26),f"{v:.7f}" if direction>0 else f"{v:.6f}",17,c,"center",True)
    for i,n in enumerate(["整段","64","128","192","256"]):
        txt(168+i*185,496,n,18,N,"center")
    txt(25,129,"FP32",18,B,bold=True)
    txt(25,419,"FP16",18,O,bold=True)


def capacity():
    header("结构示意   /   相同上下文下的 KV 载荷","示例 7B 结构，32 层、头维 128、8192 token。每片图块代表 512 MiB，未计页表与工作区。")
    for i,(label,heads,v,colors) in enumerate(zip(["MHA · FP16","GQA · FP16","GQA · FP8"],[32,8,8],
            kv["models"].values(),[(B,"#15446C","#8BAFE6"),(T,"#07524B","#75D4B8"),(O,"#883E21","#FFBC8F")])):
        x=65+333*i
        size=int(v["mib_per_8192_tokens"])
        stack(x,340,size//512,colors)
        txt(x+102,340-size//512*20-54,f"{size:,} MiB",25,colors[0],"center",True)
        txt(x+102,447,label,23,N,"center",True)
        txt(x+102,490,f"{heads} 个 KV 头  /  {v['bytes_per_token']//1024} KiB 每 token",17,M,"center")


def policy():
    header("模拟回放   /   哪种前缀策略能保住热点？","格内为输入 token 命中率，按 5 个种子平均。每次 480 个请求，每块 16 token。")
    for i,label in enumerate(["扫描","切换热点","八文档轮转","成对重复"]):
        txt(171+202*i+96,134,label,19,N,"center",True)
        for j,c in enumerate([24,40,64]):
            txt(205+202*i+j*65,168,str(c),16,M,"center")
    txt(25,168,"容量 / 块",16,M)
    for k,(p,label) in enumerate(zip(["lru","protected","aging"],["LRU","保护","保护加老化"])):
        y=224+k*88
        txt(25,y,label,18,N,"left",True)
        for i,kind in enumerate(["scan","shift","cycle","pairs"]):
            for j,cap in enumerate([24,40,64]):
                v=mean(r["hit_rate"] for r in pol if (r["policy"],r["capacity"],r["workload"])==(p,cap,kind))
                x=205+202*i+j*65
                box(x-31,y-37,62,74,mpl.colors.LinearSegmentedColormap.from_list("p",[S,"#A8DDCD","#006254"])(v),4)
                txt(x,y,f"{100*v:.1f}",16,W if v>.72 else N,"center",True)
    txt(26,480,"同为 40 块，保护策略相对 LRU 在扫描中提升 10.65 个百分点，在切换热点时下降 12.78 个百分点。",17,N)
    txt(26,516,"单位为 %。轮转与成对重复是固定轨迹，不产生五份独立样本。",16,M)


def kernel():
    header("两阶段直读   /   从压缩页得到单步注意力","64 token 一页。每页独立计算，再按局部最大值校正权重，避免写回完整 FP16 缓存。")
    node(24,129,260,"量化 K 与 V","INT8 码 + FP32 缩放",B)
    node(366,129,265,"阶段一 · 页内归约","局部最大值、分母与分子",T)
    node(711,129,265,"阶段二 · 跨页合并","重标定与归一化",T)
    arrow(285,172,365,172)
    arrow(632,172,710,172)
    txt(25,263,"8192 token  /  普通输入  /  中位耗时（微秒）",19,N,bold=True)
    for i,(key,label,c) in enumerate([("restore_sdpa_ms","还原后 SDPA",M),("fp16_ms","FP16 SDPA",B),("fused_ms","INT8 直读",T)]):
        y=320+64*i
        txt(25,y,label,20,c,bold=True)
        v=val(key)*1000
        box(223,y-16,v*1.45,32,c)
        txt(236+v*1.45,y,f"{v:.2f}",21,c,bold=True)
    txt(25,510,"同一张 RTX 3070 Laptop。计时不含编码、缓存写入或网络开销。",17,M)


def error_chart():
    header("异常通道压力测试   /   缩放轴如何影响输出误差","8192 token，V 始终逐 token 缩放。相对 L2 以原始 FP16 SDPA 输出为参考，越小越好。")
    for i,(factor,label) in enumerate([(1,"普通随机输入"),(16,"K 首通道 ×16")]):
        y=196+170*i
        txt(22,y,label,20,N,bold=True)
        for j,(mode,c,t) in enumerate([("token",B,"K 逐 token"),("channel",T,"K 页内逐通道")]):
            v=100*val("fused_relative_l2",factor,mode)
            yy=y-24+58*j
            txt(201,yy,t,18,c,bold=True)
            box(350,yy-16,v*57,32,c)
            txt(362+v*57,yy,f"{v:.2f}%",19,c,bold=True)
    line(22,281,978,281)
    txt(23,493,"同一载荷预算下，按通道缩放减轻了人造异常值的影响。该指标不衡量语言任务正确率。",17,M)


def methods():
    header("研究定位   /   从已知机制到可检验的贡献","每行区分已有思路、仓库实作和还需补足的对照。")
    for i,t in enumerate(["已有机制","项目实作","关键缺口"]):
        txt(165+i*334,143,t,20,[B,T,O][i],"center",True)
    rows=[(("KIVI / Flash-Decoding","分轴量化、分段归约"),("INT8 压缩页直读","合成张量与数值校验"),("端到端部署","写入成本、任务质量")),
          (("前缀缓存与 LRU","完整块、叶子淘汰"),("保护与老化回放","三策略、四类负载"),("真实访问轨迹","在线调度与跨租户公平")),
          (("缓存分歧研究","已有跨引擎实证"),("强制分段对照","零命中也复现首词变化"),("因果定位与泛化","内核追踪、独立样本"))]
    for j,row in enumerate(rows):
        for i,(t,s) in enumerate(row):
            x=22+i*334
            y=175+j*119
            node(x,y,286,t,s,[B,T,O][i])
            if i:arrow(x-47,y+43,x-1,y+43)


# Each chapter shares the same chart and TeX source with the README.
pages = []


def chapter(slug, draw, title, deck, equations, notes, source, link):
    pages.append((slug,draw,title,deck,equations,notes,source,link))


chapter("overview",cover,"KV 缓存与推理优化实验报告",
        "从前缀复用到数值一致性  /  实验基线 2e480a5  /  2026.12.29",[],
        [("先看请求是否等价，再判断是否值得复用",
          "36 块缓存下，按文档分组把命中率从 0 提到 55.74%，平均每轮却从 3.391 秒增至 3.572 秒。分组的六轮都在同一请求上改变了首个生成 token。建议保留默认顺序。"),
         ("把长前缀单独评估",
          "1920-token 前缀已驻留时，六对都更快，配对耗时中位降幅为 37.80%，四个输出 ID 均一致。256-token 组同样更快，但六对都改变了输出。"),
         ("研究判断",
          "单模型、单 GPU 的结果有工程复现价值。最值得推进的是分段与近似并列候选的受控实证研究。现有证据不足以宣称新算法、普遍加速或期刊录用水平。")],
        "阅读路线  02–04 机制与方法   /   05–09 服务与精度   /   10–12 策略与算子   /   13–14 研究评估", "README.md")

chapter("knowledge",graph,"缓存命中率只能解释一部分结果",
        "知识图谱以容量、工作量与生成序列为三条线索。不同颜色区分影响路径。",
        [r"H=\frac{\sum_i h_i}{\sum_i n_i},\qquad U=\sum_i(n_i-h_i),\qquad 0\leq h_i\leq n_i-1"],
        [("从 token 到时间","第 i 条请求的输入长度记为 n，复用量记为 h。H 是按输入量加权的命中率，U 是未复用的输入总数。不同位置的计算、访存、调度和排队成本并不相同。"),
         ("12 份文档的例子","每轮 11022 个输入 token。36 块分组时有 6144 个可复用，未命中 4878 个。客户端仍需等待预填充和四个生成 token，不能按命中比例直接折算加速。")],
        "数据  /  results/ablation/summary.json","results/ablation/summary.json")

chapter("capacity",capacity,"先把容量、碎片和传输分开计算",
        "以下是理论容量示例。真实服务使用另一份 0.5B 模型，不能直接套用本页数字。",
        [r"b=2LH_{\mathrm{KV}}d\,s,\quad C_{\mathrm{pages}}=bP\sum_i\left\lceil n_i/P\right\rceil",
         r"\rho=1-\frac{b\sum_i n_i}{C_{\mathrm{pages}}},\qquad \Delta T=T_{\mathrm{saved}}-\left(\frac{D}{B}+\tau\right)"],
        [("每页的代价","L 为层数，H 的 KV 下标表示 KV 头数，d 为头维，s 为单元素字节，P 为页长。假设请求间不共享。示例 269 页、每页 16 个槽位，空置 58 个，碎片率为 1.35%。"),
         ("何时值得调入下级缓存","传输量 D 除以有效带宽 B，再加固定延迟 τ。传输 1 GiB、带宽 16 GB/s、固定开销 2 ms，合计 69.11 ms。若可省 120 ms，理论净省 50.89 ms。")],
        "数据  /  results/kv_cache_results.json","results/kv_cache_results.json")

chapter("workflow",procedure,"把缓存开关、容量和分段逐项拆开",
        "12 份文档 × 3 个问题 × 12 轮 × 6 个配置。每个实例单独启动，客户端串行。",
        [r"D_i=\mathbf{1}\!\left[\exists\,t:\ y_{i,t}\ne y^{(0)}_{i,t}\right],\qquad R=\frac{1}{N}\sum_{i=1}^{N} D_i"],
        [("四步输出如何比较","对齐请求编号 i 和生成位置 t，以关闭复用的首轮为基线。任一位置的 ID 改变就记一次差异。同模式每个顺序分母为 216 个请求。六次重复不代表六个独立问题。"),
         ("控制条件","模型为 Qwen2.5-0.5B-Instruct，FP16、eager、温度 0，上下文上限 2048，每页 64 token。不同轮使用独立缓存盐值，并检查文档首次访问为冷。")],
        "方法  /  examples/cache_probe.py","examples/cache_probe.py")

chapter("service",service,"分组提高命中率，却延长了整轮时间",
        "主机非流式 HTTP 时间包含四个输出 token。每个顺序重复六轮，比较同模式的 A 与 B。",
        [r"\Delta_{\mathrm{mean}}=\frac{\overline{T}_B}{\overline{T}_A}-1,\qquad \frac{3571.915}{3391.335}-1\approx 5.32\%"],
        [("小池下的代价","36 块时分组平均每轮多约 181 ms。216 次请求的 p95 从 121.27 增至 136.54 ms。六次差异全部对应 [6,2]。这项测试不能推出所有分组都会变慢。"),
         ("大池下的盲点","64 块时两种顺序均命中 55.74%，彼此生成结果相同，但都与关闭复用时的 [6,2] 不同。仅在两个启用缓存的顺序之间互验会漏掉这个问题。")],
        "数据  /  results/ablation/small.json 与 large.json","results/ablation/large.json")

chapter("pairs",forest,"配对结果显示延迟波动不可忽略",
        "相邻两轮组成一个 AB 或 BA 对。每对都用交错时间作分母，保留方向与幅度。",
        [r"\delta_j=100\left(\frac{T_{B,j}}{T_{A,j}}-1\right),\quad \widetilde{\delta}=\mathrm{median}_{j=1}^{6}\,\delta_j",
         r"\overline{t}_{k}=\frac{S_{k,\mathrm{end}}-S_{k,\mathrm{start}}}{N_{k,\mathrm{end}}-N_{k,\mathrm{start}}}"],
        [("均值比和配对中位数回答不同问题","36 块时六对中有五对变慢，配对变化中位数为 +6.55%。上页的 +5.32% 是轮均耗时之比。样本仅六对，未作总体显著性或独立同分布假设。"),
         ("按服务端计数拆解","每轮直方图计数差须为 36。分组每条预填充多 1.99 ms，解码多 2.80 ms，TTFT 多 2.09 ms。TTFT 已含预填充，不可重复相加。尚无内核级时间线。")],
        "统计  /  examples/cache_analysis.py","examples/cache_analysis.py")

chapter("lengths",lambda:forest(True),"长前缀已驻留时，复用更有价值",
        "每个长度六对，固定末尾 50 个 token。两边都有相同预热工作，正式计时排除预热。",
        [r"\delta^{\mathrm{warm}}_j=100\left(\frac{T_{\mathrm{warm},j}}{T_{\mathrm{cold},j}}-1\right)"],
        [("长度收益与风险一起看","1920-token 组冷、热中位数为 141.00 和 90.82 ms，六对均加速且输出一致。256-token 组中位变化为 −9.50%，但六对都改变输出。不能只按速度选策略。"),
         ("不能由此划出通用阈值","前缀由固定输入片段重复构成，每行内仅改变是否可读到预热的页。跨行内容也随长度改变。未计入构建缓存、空闲占用和多用户竞争的机会成本。")],
        "数据  /  results/ablation/lengths.json","results/ablation/lengths.json")

chapter("margin",divergence,"分歧出现在第一个生成 token",
        "同一个 306-token 输入。What 对应 3555，Define 对应 18614。只比较生成历史仍相同的位置。",
        [r"p_j=\frac{\exp(z_j)}{\sum_k\exp(z_k)},\qquad \Delta=\log p_{18614}-\log p_{3555}=z_{18614}-z_{3555}"],
        [("零命中也能触发同一选择","强制每步最多 256 token，关闭跨请求复用后仍生成 Define，差值为 0.0078125。四个生成 ID 与 256 命中组相同，但完整前五概率不完全相同。"),
         ("开关必须使用匹配的基线","批次不变模式下，开、关复用的 432 条对应请求全部一致，30 次探针四步前五候选与概率也一致。该模式始终选 Define，不能承诺重现原冷路径的 What。")],
        "数据  /  results/ablation/chunked.json 与 invariant.json","results/ablation/chunked.json")

chapter("precision",precision,"近似并列时，小误差足以改变排序",
        "独立参考使用相同输入与权重。参考精度改变了计算过程，不能恢复权重存储时已丢失的信息。",
        [r"\gamma=z_{(1)}-z_{(2)},\quad \|\widehat{z}-z\|_\infty\leq\varepsilon,\quad \gamma>2\varepsilon\ \Longrightarrow\ \mathrm{argmax}\,\widehat{z}=\mathrm{argmax}\,z"],
        [("充分条件及其边界","若每个分数偏移至多 ε，原第一名最坏下降 ε，竞争者最多上升 ε。原间隔大于 2ε 才能用此界保证首选不变。条件不满足时也可能保持原排序。"),
         ("独立计算的结果","相对整段，切分后最大绝对 logit 差在 FP32 下约为 0.00002623，在 FP16 下为 0.046875。FP16 偏移方向与 vLLM 不完全相同，仍不能指认某个算子出错。")],
        "数据  /  results/ablation/reference.json","results/ablation/reference.json")

chapter("policy",policy,"保护旧热点也可能拖慢新热点进入",
        "小规模元数据模拟，比较三种策略。未分配 GPU 张量，也未模拟并发和排队。",
        [r"K_{\mathrm{protected}}\leq\left\lfloor0.75K\right\rfloor,\qquad \Delta_{\mathrm{pp}}=100(H_{\mathrm{policy}}-H_{\mathrm{LRU}})"],
        [("回放约束","仅复用连续完整页，至少留一枚 token 计算 logits。只淘汰当前请求没有锁定的叶子。保护版提升重复命中的块，老化版在连续八次其他访问未复用后撤销保护。"),
         ("策略决策","40 块切换热点时，从保护版 72.76% 回升至老化版 83.74%，仍低于 LRU 的 85.54%。扫描型流量可先做离线试验，未知流量优先保留 LRU 作为基线。")],
        "数据  /  results/prefix_policy.json","results/prefix_policy.json")

chapter("kernel",kernel,"压缩页直接参与注意力计算",
        "单请求、单查询、8 个头、头维 64。先求各页的局部加权和，再合并到共同尺度。",
        [r"s_i=q^\top k_i/\sqrt{d},\quad m_j=\max_{i\in P_j}s_i,\quad m=\max_j m_j",
         r"\ell_j=\sum_{i\in P_j}e^{s_i-m_j},\quad u_j=\sum_{i\in P_j}e^{s_i-m_j}v_i,\quad o=\frac{\sum_j e^{m_j-m}u_j}{\sum_j e^{m_j-m}\ell_j}"],
        [("为什么能合并","每页的分子与分母同时乘以局部最大值到全局最大值的指数修正项，恰好还原同一 softmax。精确算术下等价；浮点舍入和量化仍会产生误差。"),
         ("局部结果","FP16 SDPA 为 89.09 微秒，压缩页直读为 46.08 微秒，速度比约 1.93。合成张量取三个种子的中位数。没有把该内核接入 vLLM，本页不能解释服务分歧。")],
        "实现  /  examples/kv_int8_lab.py","examples/kv_int8_lab.py")

chapter("quant",error_chart,"量化轴决定异常值影响哪些元素",
        "每组 64 个值共享一个 FP32 缩放因子。INT8 对称量化，比较 K 的两种分组方式。",
        [r"s_g=\frac{\max(\max_{i\in g}|x_i|,10^{-8})}{127},\quad \hat{x}_i=s_g\,\mathrm{clip}\!\left(\mathrm{round}(x_i/s_g),-127,127\right)",
         r"E=\frac{\|\hat{o}-o_{\mathrm{FP16}}\|_2}{\|o_{\mathrm{FP16}}\|_2},\quad 1-\frac{1+4/64}{2}=46.875\%"],
        [("存储口径","单层 8192 token 的 K 和 V 载荷从 16 降为 8.5 MiB，计入缩放因子，另有 264 KiB 合并工作区。参考张量同时驻留，未证明进程峰值显存下降同样比例。"),
         ("验证口径","对量化后独立还原的 FP32 SDPA 校验计算，再对原始 FP16 输出计算相对 L2。24 组覆盖两种长度、两种缩放、两种压力和三枚种子，未测真实语料困惑度。")],
        "数据  /  results/kv_int8.json","results/kv_int8.json")


chapter("methods",methods,"研究贡献与期刊投稿边界",
        "SCI / SCIE 是期刊引文索引。具体稿件能否发表，取决于目标期刊范围、原创性、证据与同行评审。",
        [r"R_{\mathrm{flip}}(\gamma\leq t)=\frac{\sum_i\mathbf{1}[\gamma_i\leq t]\,\mathbf{1}[y_{i,1}\ne y^{(0)}_{i,1}]}{\sum_i\mathbf{1}[\gamma_i\leq t]}"],
        [("优先检验一个可证伪的假设","在先前输出相同的前提下，冷路径候选间隔越小，分段后的首选翻转率是否越高？按预设阈值 t 分层，只报告分母非零的组。该式是后续研究设计，尚未验证预测性。"),
         ("投稿前需要的证据","用独立语料、多个模型家族、硬件和引擎复测；加入真实任务得分与并发延迟。按文档或会话聚类估计置信区间，保留未见测试集。用算子追踪隔离分段、精度和后端。")],
        "相近研究  /  Same Request, Different Answer  ·  arXiv:2609.04748","https://arxiv.org/abs/2609.04748")

refs = [
    ("KIVI · K 与 V 的量化轴", "arXiv:2402.02750", "https://arxiv.org/abs/2402.02750"),
    ("Flash-Decoding · 拆分与归约", "Stanford CRFM", "https://crfm.stanford.edu/2023/10/12/flashdecoding.html"),
    ("Same Request, Different Answer · 缓存分歧", "arXiv:2609.04748", "https://arxiv.org/abs/2609.04748"),
    ("vLLM · Batch Invariance", "官方文档", "https://docs.vllm.ai/en/stable/features/batch_invariance/"),
    ("PrefixShield · 一次性流量与租户", "arXiv:2608.01657", "https://arxiv.org/abs/2608.01657"),
    ("Feather · 批量与前缀同质性", "arXiv:2605.06046", "https://arxiv.org/abs/2605.06046"),
    ("Clarivate · 期刊遴选与索引", "Web of Science", "https://clarivate.com/academia-government/scientific-and-academic-research/research-discovery-and-referencing/web-of-science/web-of-science-core-collection/editorial-selection-process/journal-evaluation-process-selection-criteria/"),
    ("IEEE Computer Society · 评审指南", "Reviewer Guidelines", "https://www.computer.org/publications/reviewer-resources"),
]


def audit():
    header("复核清单   /   同一硬件下的其他算子与框架","算子数值为本轮归档的毫秒数。不同形状的路径不能横向比较。")
    op=read("operator_audit")
    rows=[("算子","实现 A","实现 B","A / B 耗时"),
          ("向量加法","Triton","PyTorch",f'{op["vector_add"]["triton_ms"]:.3f} / {op["vector_add"]["torch_ms"]:.3f}'),
          ("RMSNorm","融合 Triton","分步 PyTorch",f'{op["rmsnorm"]["triton_ms"]:.3f} / {op["rmsnorm"]["torch_ms"]:.3f}'),
          ("因果注意力","显式分步","SDPA",f'{op["attention"]["naive_ms"]:.3f} / {op["attention"]["sdpa_ms"]:.3f}')]
    for i,row in enumerate(rows):
        y=129+i*60
        box(22,y,956,58,N if i==0 else L if i%2 else S)
        for x,v in zip([42,288,520,765],row):
            txt(x,y+28,v,20,W if not i else N,bold=i==0)
    txt(25,407,"SGLang 1.0.1   /   两次前缀各匹配 4 个 token，共享后占 6 个槽位。",19,N)
    txt(25,454,"llama.cpp   /   CPU 四线程，量化 CTest 1/1；pp128 为 157.79，tg32 为 9.13 token/s。",19,N)
    txt(25,507,"vLLM   /   关停阶段出现 EngineDeadError。六组取样均已完成，尚未验证长期资源回收。",17,O)


chapter("audit",audit,"复现入口与参考文献",
        "点击下方文献与每页页脚可打开原文或归档。论文预印本仅用作相关工作与优先权线索。",
        [],[], "复现  /  python examples/cache_analysis.py    ·    python -m unittest discover -s tests","docs/cache_ablation.md")

SCALE = 595/1100
H = 842/SCALE
REPO = "https://github.com/aitachi/kv-running/blob/2e480a5/"


def setup(w, h, left=0, top=0):
    global ax
    ww, hh = fig.get_size_inches()*72/SCALE
    ax=fig.add_axes([left/ww, 1-(h+top)/hh, w/ww, h/hh])
    ax.set_xlim(0,w)
    ax.set_ylim(h,0)
    ax.axis("off")


def paragraph(x,y,s,width,size=21):
    fp=FontProperties(fname=FONT, size=size*SCALE)
    renderer=fig.canvas.get_renderer()
    row=""
    import re
    for word in re.findall(r"[A-Za-z0-9][A-Za-z0-9.,%/+_-]*|.",s):
        w=renderer.get_text_width_height_descent(row+word,fp,False)[0]*72/fig.dpi/SCALE
        if w>width and word not in "，。；、：）":
            txt(x,y,row,size,N)
            y+=35
            row=""
        row+=(word if row else word.lstrip())
    txt(x,y,row,size)
    return y+35


def compact_svg(svg):
    # Join multiline paths without changing their coordinate separators.
    import re
    data=svg.read_text(encoding="utf8")
    data=re.sub(r' d="[^"]*"', lambda m: " " + " ".join(m.group().split()), data)
    svg.write_text("\n".join(line.rstrip() for line in data.splitlines())+"\n", encoding="utf8")


def make_report(filename="kv_research_report_zh.pdf", title_meta="KV 缓存与推理优化实验报告"):
    global fig
    with PdfPages(TMP/"full.pdf",metadata={"Title":title_meta,"Author":"kv-running",
                                          "CreationDate":None}) as pdf:
        for no,(slug,draw,title,deck,eqs,notes,source,link) in enumerate(pages,1):
            print(no,slug,flush=True)
            fig=plt.figure(figsize=(1000*SCALE/72,540*SCALE/72),dpi=144)
            setup(1000,540)
            draw()
            fig.savefig(ART/(slug+".svg"),metadata={"Date":None,"Title":title})
            svg=ART/(slug+".svg")
            import re
            svg.write_text(re.sub(r'width="[0-9.]+pt" height="[0-9.]+pt"', 'width="1000" height="540"',
                                  svg.read_text(encoding="utf8"), count=1), encoding="utf8")
            compact_svg(svg)
            if slug in ("overview","lengths","kernel"):
                fig.savefig(ART/(slug+".png"),dpi=270)
            plt.close(fig)
            fig=plt.figure(figsize=(595/72,842/72),dpi=144)
            setup(1100,H)
            txt(52,62,"KV-RUNNING    /    RESEARCH REPORT",17,T,bold=True)
            txt(1045,62,f"{no:02d}   /   {len(pages)}",18,N,"right",True)
            line(52,89,1048,89)
            txt(52,149,title,38,N,bold=True,width=996)
            txt(52,211,deck,19,M,width=998)
            box(48,255,1004,544,G)
            setup(1000,540,50,257)
            box(0,0,1000,540,W)
            draw()
            setup(1100,H)
            y=840
            if eqs:
                ht=116 if len(eqs)==1 else 192
                box(50,y,1000,ht,S)
                box(50,y,5,ht,T)
                for k,eq in enumerate(eqs):
                    obj=ax.text(550,y+ht/2+(k-(len(eqs)-1)/2)*88,"$"+eq+"$",va="center",ha="center",
                                fontsize=33*SCALE,color=N)
                    width=obj.get_window_extent(fig.canvas.get_renderer()).width*72/fig.dpi/SCALE
                    if width>943:obj.set_fontsize(33*SCALE*943/width)
                y+=ht+45
            for label,body in notes:
                txt(54,y,label,24,T,bold=True)
                y=paragraph(54,y+46,body,985)+40
            if y>1500:raise ValueError((slug,y))
            if slug=="audit":
                txt(54,849,"研究依据与评审背景",24,T,bold=True)
                for j,(t,name,url) in enumerate(refs):
                    yy=908+65*j
                    txt(54,yy,f"{j+1:02d}",18,T,bold=True)
                    txt(125,yy,t,20,N,url=url)
                    txt(1040,yy,name,18,B,"right",url=url)
                    line(54,yy+31,1042,yy+31)
            line(53,1468,1048,1468)
            txt(53,1505,source,16,M,width=992,url=link if link.startswith("https") else REPO+link)
            pdf.savefig(fig)
            plt.close(fig)
    with pymupdf.open(TMP/"full.pdf") as doc:
        doc.set_toc([[1,p[2],i+1] for i,p in enumerate(pages)])
        doc.save(DOC/filename,garbage=4,deflate=True)
    with pymupdf.open(DOC/filename) as doc:
        for i,page in enumerate(doc):
            assert pages[i][2] in page.get_text()
            page.get_pixmap(matrix=pymupdf.Matrix(.85,.85)).save(TMP/f"p{i+1}.png")


def make_readme():
    path=BASE/"README.md"
    original=path.read_text(encoding="utf8")
    start="<!-- BEGIN KV RESEARCH -->"
    end="<!-- END KV RESEARCH -->"
    intro=original.split(start)[0] if start in original else original.split("## 2026-12-29")[0]
    tail=original.split(end)[1] if end in original else "## 2026-12-29"+original.split("## 2026-12-29",1)[1]
    def image(i):
        slug,_,title,*_=pages[i-1]
        ext="png" if i==1 else "svg"
        return f"![{title}](docs/figures/{slug}.{ext})"

    def math(i):
        return "\n\n".join("```math\n"+s+"\n```" for s in pages[i-1][4])

    def more(title,body):
        return "<details>\n<summary>"+title+"</summary>\n\n"+body+"\n\n</details>"

    sections=[
        start,
        "[**下载 14 页中文汇总报告**](docs/kv_research_report_zh.pdf) · [全部矢量图和高清图](docs/figures/) · [受控实验设计](docs/cache_ablation.md) · [原始数据](results/ablation/)",
        image(1),
        "## 图解 KV 缓存的收益与风险",
        "**保留默认请求顺序。** 在 36 块实验中，分组把命中率从 0 提高到 55.74%，平均每轮却慢了 5.32%。同一请求还在第一个输出 token 上发生分歧。应先比输出，再分别测预填充、解码和整轮等待时间。",
        image(2),
        "设第 i 个请求有 n 个输入 token，其中 h 个可复用。下式分别定义按 token 加权的命中率与尚需预填充的 token 数。",
        math(2),
        more("展开结构图、分页容量、碎片率与下级缓存收益",image(3)+"\n\n"+pages[2][5][0][1]+"\n\n"+math(3)+"\n\n"+pages[2][5][1][1]),
        "### 对照实验如何排除混淆因素",
        image(4),
        "将同一个请求的输出与关闭复用的基线逐位比较。D 为请求是否出现任一 ID 分歧，R 为出现分歧的请求比例。重复同一条请求不能增加独立问题的数量。",
        math(4),image(5),math(5),
        more("展开六对 AB / BA 观测与服务端计时公式",image(6)+"\n\n"+math(6)+"\n\n"+pages[5][5][0][1]+"\n\n"+pages[5][5][1][1]),
        "### 什么时候值得复用已驻留的前缀？",
        image(7),math(7),
        pages[6][5][0][1]+" "+pages[6][5][1][1]+" [高清 PNG](docs/figures/lengths.png)",
        "### 为什么同一个问题会生成不同的首词？",
        image(8),"首个生成位置上，两个候选的对数概率差等于它们的 logit 差。下标分别为 Define 与 What 的 token ID。",math(8),
        pages[7][5][0][1],
        more("展开独立精度对照与首选 token 稳定的充分条件",image(9)+"\n\n"+math(9)+"\n\n"+pages[8][5][0][1]+"\n\n"+pages[8][5][1][1]),
        "### 工程优化分别解决什么问题？",
        image(11),"把每页的最大值、指数和、加权向量归约到共同尺度。下式中 P 为页内位置集合，o 为单次注意力输出。",math(11),
        pages[10][5][1][1]+" [高清 PNG](docs/figures/kernel.png)",
        more("展开 INT8 量化公式、误差与显存口径",image(12)+"\n\n"+math(12)+"\n\n"+pages[11][5][0][1]+"\n\n"+pages[11][5][1][1]),
        more("展开 LRU、保护与老化策略的命中率热图",image(10)+"\n\n"+math(10)+"\n\n"+pages[9][5][0][1]+"\n\n"+pages[9][5][1][1]),
        "### 研究价值与期刊投稿判断",
        "**现有成果适合继续发展为系统实证研究，尚不足以主张原创算法或普适性能优势。** SCI / SCIE 收录的是期刊。稿件需要按目标刊物单独审查研究问题、原创性、技术严谨性与外部有效性。",
        image(13),
        "- **已有方法**　[KIVI](https://arxiv.org/abs/2402.02750) 已研究 K/V 分轴量化，[Flash-Decoding](https://crfm.stanford.edu/2023/10/12/flashdecoding.html) 已采用分块与跨块归约。仓库独立实现了 INT8 两阶段内核，没有复现整篇论文或证明优于先进部署方案。\n- **相近实证**　[Same Request, Different Answer](https://arxiv.org/abs/2609.04748) 已研究缓存诱发的分歧。这里值得跟进的是零命中强制分段、同模式开关复用和独立精度对照的组合。尚无证据证明该设计首创。\n- **待验证假设**　以冷路径前两名的 logit 间隔分层，在独立文档上测首词翻转率。下式只在分母非零时计算，尚未验证阈值可用于预测。",
        math(13),pages[12][5][1][1],
        more("展开算子复核、来源与图表构建说明",image(14)+"\n\n"+" · ".join(f"[{t}]({u})" for t,n,u in refs)+"\n\n详见 [图表构建与版本说明](docs/figures/README.md)。"),
        end]
    path.write_text(intro.rstrip()+"\n\n"+"\n\n".join(sections)+"\n\n"+tail.lstrip(),encoding="utf8")


if __name__=="__main__":
    make_report()
    make_readme()
