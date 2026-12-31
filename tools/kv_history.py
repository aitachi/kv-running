"""Build a self-contained, local Chinese research archive. No network requests."""

import base64
import hashlib
import html
import json
import mimetypes
import os
import re
import sys
from functools import lru_cache
from pathlib import Path
from urllib.parse import unquote

import markdown
from bs4 import BeautifulSoup
from latex2mathml.converter import convert

ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT)
esc = html.escape


def read(name):
    return Path(name).read_text(encoding="utf-8-sig")


def data(name):
    return json.loads(read(name))


def uri(p):
    return (
        "data:"
        + (mimetypes.guess_type(p.name)[0] or "application/octet-stream")
        + ";base64,"
        + base64.b64encode(p.read_bytes()).decode()
    )


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def rel(p):
    return p.resolve().relative_to(ROOT).as_posix()


raw = {}
for sub in [
    "results",
    "docs",
    "01_evidence",
    "02_selective",
    "03_mechanism",
    "examples",
    "tests",
    "tools",
]:
    for p in sorted(Path(sub).rglob("*")):
        if (
            p.is_file()
            and (
                sub == "results"
                or p.suffix
                in (".py", ".md", ".tex", ".sh", ".cu", ".cpp", ".bib", ".ps1", ".txt")
            )
            and "__pycache__" not in p.parts
            and p.suffix != ".tmp"
        ):
            raw[rel(p)] = p.read_bytes().decode("utf8")
for p in Path().glob("*.md"):
    raw[rel(p)] = p.read_bytes().decode("utf8")
pdfs = sorted(
    p
    for sub in ("docs", "01_evidence", "02_selective", "03_mechanism")
    for p in Path(sub).rglob("*.pdf")
)
assets = {rel(p): "pdf" + str(i) for i, p in enumerate(pdfs)}


@lru_cache(None)
def mathml(s):
    try:
        return convert(s.strip())
    except Exception:  # noqa: BLE001 - preserve unparsed TeX in the report
        return "<code>" + esc(s) + "</code>"


def doc(name, start=None, end=None):
    s = read(name)
    if start:
        s = s[s.index("## " + start) :]
    if end:
        s = s.split("## " + end, 1)[0]
    math = []

    def formula(m):
        k = len(math)
        math.append('<div class="math">' + mathml(m[1]) + "</div>")
        return "\n\nMATHPLACE" + str(k) + "END\n\n"

    s = re.sub(r"\$\$(.*?)\$\$", formula, s, flags=re.DOTALL)
    s = re.sub(r"```math\s*\n(.*?)\n```", formula, s, flags=re.DOTALL)
    body = markdown.markdown(
        s, extensions=["tables", "fenced_code", "sane_lists", "md_in_html"]
    )
    soup = BeautifulSoup(body, "html.parser")
    for node in soup.find_all("img"):
        f = (Path(name).parent / unquote(node["src"])).resolve()
        if f.is_file():
            node["src"] = uri(f)
            node["loading"] = "lazy"
        else:
            node.replace_with(node.get("alt", ""))
    for a in soup.find_all("a", href=True):
        url = a["href"]
        if url.startswith(("http:", "https:")):
            a["target"] = "_blank"
            a["rel"] = "noopener noreferrer"
            continue
        f = (Path(name).parent / unquote(url.split("#")[0])).resolve()
        if not f.is_relative_to(ROOT):
            a.unwrap()
            continue
        key = rel(f)
        if key in assets:
            a["href"] = "#" + assets[key]
        elif key in raw or (f.is_dir() and key.startswith("results")):
            a["data-file"] = key
            a["href"] = "#archive"
        elif f.is_file() and f.suffix in (".svg", ".png"):
            a["href"] = uri(f)
            a["download"] = f.name
        else:
            a.unwrap()
    for t in soup.find_all("table"):
        t.wrap(soup.new_tag("div", attrs={"class": "scroll"}))
    for t in soup.find_all(["h1", "h2", "h3"]):
        t.name = "h3" if t.name != "h3" else "h4"
    for t in soup.find_all(string=re.compile(r"\$[^$\n]+\$")):
        if t.find_parent(["pre", "code"]):
            continue
        parts = re.split(r"\$([^$\n]+)\$", str(t))
        for i, v in enumerate(parts):
            t.insert_before(BeautifulSoup(mathml(v), "html.parser") if i % 2 else v)
        t.extract()
    out = str(soup)
    for i, v in enumerate(math):
        out = out.replace(f"<p>MATHPLACE{i}END</p>", v)
    return out


def detail(title, body):
    return "<details><summary>" + esc(title) + "</summary>" + body + "</details>"


def table(head, rows):
    return (
        '<div class="scroll"><table><thead><tr>'
        + "".join("<th>" + esc(str(x)) + "</th>" for x in head)
        + "</tr></thead><tbody>"
        + "".join(
            "<tr>" + "".join("<td>" + esc(str(v)) + "</td>" for v in row) + "</tr>"
            for row in rows
        )
        + "</tbody></table></div>"
    )


pages = []


def section(key, title, note, body):
    pages.append(
        (
            key,
            title,
            f'<section id="{key}"><small>KV / {len(pages) + 1:02d}</small><h2>{title}</h2><p class="lead">{note}</p>{body}</section>',
        )
    )


d = data("results/operator/summary.json")
grid = d["grid"]
names = {"7b": "Qwen2.5 7B", "q05": "Qwen2.5 0.5B", "smol": "SmolLM2 135M"}
arms = {
    "hot": "普通热复用",
    "adaptive": "自适应",
    "first": "仅首层",
    "suffix": "仅后缀",
    "blind": "统一补 64 行",
    "bi_hot": "不变模式热",
    "bi_cold": "不变模式冷",
    "cold": "普通冷",
}


def results():
    out = ""
    for m, title in names.items():
        r = grid[m]
        out += (
            "<h3>"
            + title
            + "</h3><p>预分析耗时 %.1f ms。不变模式热与自身冷参考偏离 %d 条。下表全部相对默认冷参考。耗时变化相对普通热复用，括号给出按批配对的 95%% 重采样区间。</p>"  # noqa: UP031
            % (r["profile_ms"], r["within_bi"])
        )
        rows = []
        for k, label in arms.items():
            v = r[k]
            rows.append(
                [
                    label,
                    len(v["bad"]),
                    len(v["fixed"]),
                    len(v["induced"]),
                    "%.2f" % (v["ms"] / 1000),
                    "{:+.2f}% [{:+.2f}, {:+.2f}]".format(*tuple(v["time_pct"])),
                    "%.2f" % (v["prime_ms"] / 1000),
                    v["peak_mib"],
                    v["patched"],
                ]
            )
        out += table(
            [
                "执行方式",
                "偏离",
                "恢复",
                "新增",
                "请求合计 s",
                "耗时变化",
                "预热 s",
                "峰值 MiB",
                "修改批数",
            ],
            rows,
        )
        out += detail(
            "按长度、批宽拆解，查看全部偏离题号",
            table(
                ["策略", "4×512", "4×2048", "4×4096", "2×长输入", "2×2048", "偏离题号"],
                [
                    [label, *r[k]["by_grid"], str(r[k]["bad"])]
                    for k, label in arms.items()
                ],
            ),
        )
    return out


root = "README.md"
section(
    "ledger",
    "历史成果与 SCI 投稿判断",
    "按问题归并历史证据，保留失败实验、重叠样本和可核验文件清单。",
    doc("RESEARCH_REVIEW.md")+doc("RESEARCH_LEDGER.md")+detail("方向性投影与原位调度的复现实验", doc("results/dispatch/README.md"))+detail("Git 记录与 SHA-256 校验", doc("EVIDENCE_FILES.md")),
)
section(
    "kernel",
    "误差认证、提前终止与非对称恢复",
    "先看两套新题、跨架构漏检和分层替换，再核对历史结果。",
    doc("01_evidence/kernel/README.md")+detail("分组统计与误差证据",doc("01_evidence/kernel/measurements.md")),
)
section(
    "states",
    "跨层恢复 · 从隐藏状态到完整词表",
    "先看旧题复现和新题盲测，再逐项核对代价及认证条件。",
    doc("01_evidence/state/README.md")
    + '<div class="lab"><small>故障复查　/　逐位置证据</small><h3>哪一步开始改变答案？</h3><div class="row"><select id="stateCase" aria-label="偏离样本"></select></div><p id="stateFact"></p><div class="scroll"><table id="stateSteps"></table></div><p>红色标出首次分歧，仅在此前历史相同的位置展示诊断量。新题没有采集普通热路径的隐藏向量，表中以空缺标识。新题的恢复数据来自带钩子的独立复测。</p></div>'
    + detail("逐层核对、分组计时、显存、门控及错例",doc("01_evidence/state/measurements.md")),
)
section(
    "decisions",
    "局部验证 · 精确排序为什么仍会出错",
    "同题复测核对历史误报，三域输入比较候选验证、局部重跑和分层干预。",
    doc("01_evidence/local/README.md")
    + detail("逐模型开销、偏离题号与门限消融",doc("01_evidence/local/measurements.md")),
)
section(
    "online",
    "新题验证 · 风险上界与整批回退",
    "上一轮独立题目验证。此前各章保留原配置、原始负例及当时的结论。",
    doc("01_evidence/online/README.md")
    + '<div class="lab"><small>新题实测\u3000 /\u3000 逐批复查</small><h3>哪些报警挽回了偏离？</h3>\n<div class="row"><select id="newModel" aria-label="新实验模型"><option value="7b">Qwen 7B</option><option value="q05">Qwen 0.5B</option><option value="smol">SmolLM2 135M</option></select><select id="newBatch" aria-label="留出批次"></select></div>\n<p id="newFacts"></p><p class="lead" id="newCost"></p>\n<p>每行对应一道新题，列为热草稿生成位置。黄色表示分差触发，红色表示与冷参考不同，蓝绿色表示一致且未触发。悬停可核对分差和整数 ID。</p>\n<div id="newTiles" style="overflow:auto"></div><div class="scroll"><table id="newRows"></table></div>\n<p>误触发按整批判定。分差来自热路径，首次分歧后不再有相同历史。门控等待整段完成再发布。</p></div>'
    + detail(
        "逐模型时延、显存、阈值与回放明细", doc("01_evidence/online/measurements.md")
    ),
)
section(
    "origin",
    "从算子与缓存容量开始",
    "先区分理论容量、真实分配、内核计时与服务响应。不同硬件、版本和输入的数字不能直接相减。",
    doc(root, "初版历史实验摘要", "开源源码导读")
    + detail("工程范围、快速开始和底层实现", doc(root, "内容范围", "初版历史实验摘要"))
    + detail("初版核验、INT8、缓存替换与服务回归", doc(root, "2026-12-28", "内容范围")),
)
section(
    "order",
    "重排提高命中率，为什么回答变了？",
    "初次两轮 12 文档实验中，同一请求两次改变文本。后续六种服务配置另行复测，保留两轮原值与后续均值。",
    doc("docs/cache_ablation.md")
    + detail(
        "早期综合评估、对比图、计算公式及文献", doc(root, "图解 KV", "2026-12-29")
    ),
)
section(
    "joint",
    "从分数间隔到自适应复用",
    "本阶段先定义候选间隔、重算门控与留出集，再核对显存口径。减少逻辑载荷不能直接换算为物理显存收益。",
    doc("docs/stability_study.md")
    + detail("同期 README 与研究假设", doc(root, "面向大模型推理的数值", "图解 KV"))
    + detail("文献与实现边界", doc("docs/stability_literature.md")),
)
section(
    "engine",
    "引擎内检测、提前停止与驻留控制",
    "检测、完整重算、提前停止和缩批重算分别改变成本与风险。按模型、块池、并发度保留完整消融。",
    doc("docs/engine_study.md")
    + detail("所有组别、区间与失败项", doc("docs/engine_results.md"))
    + detail("引擎研究图表", doc(root, "引擎内风险检测", "面向大模型推理的数值")),
)
section(
    "retry",
    "研究一 · 缩批如何改变冷参考",
    "重试已清空缓存，仍可能改变答案。区分同一实现内的可重复性与保留历史默认答案的兼容性。",
    doc("01_evidence/README.md")
    + detail("原始研究一测量附表", doc("01_evidence/measurements.md")),
)
section(
    "schedule",
    "研究二 · 问答回放、提前停止与定容",
    "比较原批恢复、占位、合批与选择性执行。两项研究共享部分对照，不能视作独立重复。",
    doc("02_selective/README.md")
    + detail("原始研究二测量附表", doc("02_selective/measurements.md")),
)
section(
    "risk",
    "误触发与真实 HTTP 回放",
    "A、B 各 72 个位置中只有 32 个不同题号。C 组使用 72 个独立题号。公开到达时序与公开数学文本组合成回放，不能代表真实生产用户。",
    doc(root, "风险检测更新", "两项研究")
    + detail("完整 HTTP 对照、门控与分组结果", doc("RISK_TABLES.md")),
)
section(
    "pages",
    "前缀页、注意力与首个翻转",
    "两个已知反例用于定位。三个模型每题切换三个复用终点，720 个热输出共享题目。首次翻转之后的报警无法保护已发出的 token。",
    doc("01_evidence/operator/pilot/method.md")
    + detail("历史机制报告与及时召回", doc("01_evidence/operator/pilot/README.md"))
    + detail(
        "每个条件、每个切点的明细", doc("01_evidence/operator/pilot/measurements.md")
    ),
)
section(
    "op",
    "逐算子干预与误差传播",
    "逐层测量、冷值替换、热值反向注入和矩阵补行回答不同的问题。只有保留这些对照，才能区分最早观测点和最终输出的原因。",
    doc("01_evidence/operator/README.md")
    + detail("按案例、算子及干预条件查阅", doc("01_evidence/operator/measurements.md")),
)
section(
    "matrix",
    "三模型对照与消融",
    "每模型 40 批、128 个题号、固定生成 32 步。每批八条执行路径。复用阶段单列计时，峰值为请求期 PyTorch 已分配显存，包含常驻模型与池。",
    '<div class="lab"><small>配对复核\u3000 /\u3000 TOKEN INSPECTOR</small><h3>哪一步开始改变了答案？</h3><p>切换模型与策略，按题号核对默认冷参考。方格代表生成位置。橙色表示与默认冷输出的整数 ID 不同。首次翻转以后，后续比较已经包含不同的历史。</p>\n<div class="row"><select id="model" aria-label="模型"><option value="7b">Qwen2.5-7B</option><option value="q05">Qwen2.5-0.5B</option><option value="smol">SmolLM2-135M</option></select><select id="arm" aria-label="策略"><option value="adaptive">自适应</option><option value="hot">普通热</option><option value="first">仅首层</option><option value="suffix">仅后缀</option><option value="blind">统一补 64</option><option value="bi_hot">不变模式热</option><option value="bi_cold">不变模式冷</option></select><select id="qid" aria-label="题号"></select></div><p id="caption"></p><div id="tiles"></div><p class="lead" id="inspect"></p>\n<details><summary>查看每步整数 ID</summary><div class="scroll"><table id="tokens"></table></div></details></div>'
    + results(),
)
section(
    "repro",
    "复核路径与实验环境",
    "每阶段保留自己的输入、随机种子、版本及对照方式。运行 GPU 脚本请使用隔离进程，避免覆盖原始记录。",
    "".join(
        detail(k, doc(k))
        for k in [
            "REPRODUCE_SHAPE.md",
            "REPRODUCE_RISK.md",
            "01_evidence/operator/reproduce.md",
        ]
    )
    + detail("工程规范与后续扩展", doc(root, "开源源码导读")),
)
raw = {k: v for k, v in raw.items() if k != "tools/kv_history.py"}
records = {k: sha(Path(k)) for k in raw}
files = [k for k in raw if k.startswith("results/")]
section(
    "archive",
    "原始数据与代码浏览器",
    f"内嵌 {len(files)} 个结果文件，另含 {len(raw) - len(files)} 个源码及说明文件。按路径检索，打开 JSON 后可直接下钻到批次和 token。空文件保留原样。",
    """
<div class="row"><input id="filter" placeholder="文件名，例如 risk/7b 或 kv_probe" aria-label="筛选文件"><select id="file" aria-label="记录文件"></select></div>
<div class="row"><input id="path" placeholder="JSON 路径，例如 batches/0/hot/ids" aria-label="JSON 路径"><button id="go">查看</button><button id="save">导出原文件</button></div><p id="hash"></p><pre id="source" tabindex="0"></pre>
""",
)
section(
    "papers",
    "阶段报告与论文",
    "以下文件全部来自本地归档，可离线导出。旧版结论保留当时的适用范围，优先参照最新复测。",
    "".join(
        f'<p id="{assets[rel(p)]}"><a download="{p.name}" href="{uri(p)}">{rel(p)} ↓</a>　{p.stat().st_size // 1024} KiB</p>'
        for p in pdfs
    ),
)
nav = "".join(
    f'<a href="#{key}"><i>{i:02d}</i>{title}</a>'
    for i, (key, title, _) in enumerate(pages, 1)
)
online = data("results/online/summary.json")
decisions = data("results/kernel/summary.json")
def total(k):
    return sum(x[k]["n"] for x in [decisions[k] for k in ("7b","q05","smol")])
hero = f"""<header id="top"><small>KV-RUNNING　 /　 RESEARCH RECORD　 ·　 2026.12.30–31</small>
<h1>KV 缓存复用<br>为何会改变生成结果？</h1><p>从缓存命中率、响应时间到逐算子误差传播，追踪每一次改变研究方向的实验。</p><div class="kpis"><div><b>5</b>本轮模型配置</div><div><b>288</b>三域模型与请求组合</div><div><b>{total("hot")} → {total("bare")}</b>三域复测热复用与内核选择偏离数</div><div><b>{len(files)}</b>结果文件</div></div></header>"""
intro = """<article><small>研究结论　/　阅读指南</small><h2>先把三个问题分开</h2><div class="cards"><div><strong>是否少算了？</strong>复用减少预填充，整轮还包括解码、同步、验证与排队。分别报告热路径与建缓存开销。</div><div><strong>和哪一条答案相同？</strong>同一模式可重复，与旧默认冷结果一致，以及逐位置 logits 相同，是三种不同检验。</div><div><strong>偏离从哪里开始？</strong>追踪相同输入的算子输出，并检验注入或消除首个差异会不会改变整条 token 序列。</div></div>"""
intro += (
    "<p class='lead'>"
    + esc(read("01_evidence/kernel/verdict.txt").strip())
    + "</p><div class='row'><a class='jump' href='#kernel'>最新内核实验 ↘</a><a class='jump' href='#matrix'>模型对照 ↘</a><a class='jump' href='#archive'>原始记录 ↘</a><button id='expand'>展开全部附表</button></div></article>"
)
intro = (
    intro[:-10]
    + '<div class="flow"><a href="#order"><b>01</b> 命中率与整轮耗时<br>文档重排与首词分歧</a><a href="#joint"><b>02</b> 分数间隔<br>决定复用或复核</a><a href="#engine"><b>03</b> 引擎内部执行<br>早停与动态驻留</a><a href="#retry"><b>04</b> 原批恢复实验<br>参考漂移与重试成本</a><a href="#risk"><b>05</b> 在线门控复测<br>误触发与漏检</a><a href="#pages"><b>06</b> 前缀与后缀<br>页替换和边界干预</a><a href="#op"><b>07</b> 首次差异<br>逐层注入与计算形状</a><a href="#matrix"><b>08</b> 自适应修复<br>逐题兼容性与代价</a></div></article>'
)
intro = (
    intro[:-10]
    + "<h3>关键数字与分母</h3>"
    + table(
        ["阶段", "原始发现", "解释边界"],
        [
            [
                "12 文档重排",
                "命中 0 → 55.74%，3.483 → 3.714 秒",
                "首轮两次均有同一文本偏离",
            ],
            ["六配置复测", "36 块时 3.391 → 3.572 秒", "不同轮次的均时分开报告"],
            ["联合复用", "全组比直接复用慢 8.35%", "长前缀比零命中快 8.46%"],
            ["缩批重试", "77 个目标有 8 个偏离", "完整原批耗时为缩批 2.93 至 4.10 倍"],
            ["7B 合批", "比原批恢复省时 33.93%", "比普通热运行慢 78.22%"],
            [
                "120 条检测",
                "误报 28 → 8，真实命中 2 → 1",
                "28/30 是报警中误报占比，负例共 118 条",
            ],
            ["C 组 7B", "比固定门控快 43.85%", "比热路径慢 34.18%，峰值多 69.2 MiB"],
            [
                "切分边界",
                "720 个热输出中有 21 次偏离",
                "每题 3 个切点，不能视为独立样本",
            ],
            [
                "首层至次层",
                "7B 两例均在输出投影首次不同",
                "修复两例，反向注入只翻转一例",
            ],
            [
                "真实权重检查",
                "异常组合 608 → 162，共 3280 个",
                "独立随机输入，组合数量不等于题数",
            ],
            [
                "三模型生成",
                "偏离 6 → 4，共 384 个模型与题号组合",
                "恢复 4，新增 2，未满足三项目标",
            ],
        ],
    )
    + "</article>"
)
intro = (
    intro[:-10]
    + """<h3>历史整批回退与当时的投稿判断</h3>
<p>三模型在新题上共出现 21 条普通热偏离，旧补行策略产生 23 条偏离。新门控本次全部恢复，213 批中重算了 144 批。124 次误触发占全部报警的 86.11%。三个模型均慢于直接冷计算。</p>
<div class="cards"><div><strong>失效机理</strong>逐算子替换与反向注入，加上独立新题反例，支持向系统测量方向的 Q2 期刊打磨。</div><div><strong>检测与修复</strong>当前成本仍高。按 Q3 实验稿继续完善，缺少优于强基线的端到端结果。</div><div><strong>一区证据缺口</strong>需要跨平台因果重复、独立真实流量、强系统基线和更低的验证成本。当前不建议宣称一区突破。</div></div><p>以上是研究成熟度的主观评价。分区由期刊和学科类别决定，不预测录用概率。</p></article>"""
)
css = """.lab{margin:36px 0 0;padding:20px;border:1px solid #c9dedd;border-radius:9px}.lab h3{margin-top:12px;padding:0;border:none}.tiles{display:grid;grid-template-columns:78px repeat(32,minmax(0,1fr));gap:2px;margin:4px 0;font-size:11px;text-align:center;line-height:2.5}.tiles span:first-child{text-align:left}.ok{background:#d4eee8;color:#124c4b}.diff{background:#af421c;color:#fff;font-weight:bold}.flow{margin:22px 0;display:grid;grid-template-columns:repeat(4,1fr);gap:9px}.flow a{padding:14px;border-top:3px solid #007568;background:#edf6f4;font-size:14px}.flow b{color:#bd5027;margin-right:4px}#tiles{overflow:auto}@media(max-width:1200px){.tiles{min-width:731px}.flow{grid-template-columns:repeat(2,1fr)}}@media(max-width:600px){.flow{grid-template-columns:1fr}}
*{box-sizing:border-box}html{scroll-padding-top:20px}body{margin:0;background:#edf1f2;color:#193448;font:16px/1.82 'Microsoft YaHei','PingFang SC',sans-serif;overflow-wrap:anywhere}nav{position:fixed;top:0;left:0;bottom:0;background:#112e41;color:white;width:270px;padding:32px 15px;overflow:auto}nav a{display:block;font-size:13px;padding:9px 13px;color:#d4e4e6;border-radius:5px;line-height:1.65}nav a:hover,nav a.active{background:#24506a;color:white}nav i{font:12px monospace;color:#71d4bc;margin-right:10px}nav .brand{font:700 21px Arial;letter-spacing:2px;color:white;padding-bottom:26px}main{margin-left:270px;padding:24px;max-width:1330px}section,header,article{padding:clamp(20px,4vw,62px);background:white;border-radius:12px;margin-bottom:22px;min-width:0}header{background:linear-gradient(130deg,#102d41 0%,#135666 100%);color:white}small{font:700 13px/1.5 Arial,sans-serif;color:#007669;letter-spacing:1.5px}header small{color:#8ae8d4}h1{font-size:clamp(31px,4vw,58px);line-height:1.28;letter-spacing:-1px;margin:24px 0}h2{font-size:clamp(24px,2.5vw,35px);line-height:1.4;margin:12px 0 20px}h3{font-size:23px;line-height:1.5;border-top:1px solid #dce6eb;padding-top:28px;margin-top:36px}h4{font-size:19px;color:#006b64}p{margin:14px 0}a{color:#006e68;text-decoration:none}a:hover{text-decoration:underline}img{display:block;max-width:100%;height:auto;margin:24px auto}pre,.scroll,.math{overflow:auto;max-width:100%}.math{text-align:center;padding:16px;background:#f0f6f8;margin:15px 0;font-size:20px}pre{font:13px/1.65 Consolas,monospace;background:#102e40;padding:18px;color:#f0f9fb;border-radius:6px;max-height:600px}code{font:14px Consolas,monospace}table{border-collapse:collapse;font-size:14px;min-width:100%;line-height:1.55}th{background:#14344a;color:white;text-align:left;white-space:nowrap}td,th{padding:12px;border-bottom:1px solid #e4eaed;min-width:70px}td{font-variant-numeric:tabular-nums}tr:nth-child(even){background:#f1f6f8}tr:hover{background:#d9f2e9}.lead,blockquote{border-left:4px solid #008372;padding:16px 20px;margin:18px 0;background:#eff8f5;color:#163d42}.kpis,.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(155px,1fr));gap:12px;margin-top:32px}.kpis div{border-top:1px solid #6f99a4;padding:12px 0;font-size:13px}.kpis b{display:block;font:700 34px/1.4 Arial;color:#9af1d9}.cards div{background:#f1f6f9;padding:18px;font-size:15px}.cards strong{display:block;margin-bottom:8px;font-size:17px}details{margin:18px 0;border:1px solid #dbe6ea;padding:14px;border-radius:7px}summary{cursor:pointer;color:#006c62;font-weight:700}.row{display:flex;gap:10px;flex-wrap:wrap;margin:14px 0}button,.jump{border:none;padding:10px 16px;font:600 14px/1.6 inherit;background:#007467;color:white;border-radius:5px;cursor:pointer}input,select{border:1px solid #99adb7;padding:10px;min-width:0;max-width:100%;flex:1 1 210px}#hash{font:13px/1.6 monospace}#source{white-space:pre-wrap;overflow-wrap:anywhere}#source:empty:before{content:'原文件为空'}@media(max-width:980px){nav{position:relative;width:100%;display:flex;white-space:nowrap;align-items:center;padding:8px}nav .brand{padding:9px 12px;font-size:16px}main{margin:0;padding:9px}section,article,header{padding:21px}body{font-size:15px}}@media print{nav,button,.jump,.row,#source{display:none}main{margin:0;padding:0}section{break-before:page}img,table{break-inside:avoid}pre,.scroll{overflow:visible;white-space:pre-wrap}*{print-color-adjust:exact}}
"""
js = """
const el=id=>document.getElementById(id), sel=el('file'), data=JSON.parse(el('payload').textContent), files=Object.keys(data.raw);
const cases4=[];
for(const key of ['7b','q05','smol']){
 const rows=JSON.parse(data.raw['results/state/'+key+'-std.json']).rows;
 const tests=JSON.parse(data.raw['results/state/'+key+'-cert.json']).rows;
 rows.forEach((r,k)=>r.keys.forEach((name,i)=>{
  const first=r.hot.ids[i].findIndex((v,t)=>v!==r.cold.ids[i][t]);
  if(first<0)return;
  el('stateCase').add(new Option((k<30?'旧题':'新题')+'  ·  '+key+'  ·  '+name,cases4.length));
  cases4.push({r,i,first,verified:k<30?r:tests[k-30]});
 }));
}
function renderState(){
 const {r,i,first,verified}=cases4[Number(el('stateCase').value)];
 const match=r.both.ids[i].every((v,j)=>v===r.cold.ids[i][j]);
 el('stateFact').textContent='输入 '+r.l+'，批大小 '+r.keys.length+'，第 '+(first+1)+' 步首次偏离。恢复后'+(match?'全部 32 步相符。':'仍有偏离。');
 const table=el('stateSteps');table.replaceChildren();
 function line4(vals,mark,header){
  const tr=table.insertRow();
  if(mark)tr.style.background='#ffdfce';
  for(const v of vals){let c=document.createElement(header?'th':'td');c.textContent=v;tr.appendChild(c)}
 }
 line4(['步','冷 ID','热 ID','恢复 ID','热隐藏 L∞','恢复隐藏 L∞','热不利漂移','恢复不利漂移'],false,true);
 for(let t=0;t<=first;t++){
  const a=r.hot.path?.[i]?.[t], b=verified.both.path[i][t];
  line4([t+1,r.cold.ids[i][t],r.hot.ids[i][t],r.both.ids[i][t],a?a[1].toPrecision(4):'—',b[1],a?a[3]:'—',b[3]],t===first,false)
 }
}
el('stateCase').onchange=renderState;renderState();
function show(){
 let k=sel.value,s=data.raw[k],p=el('path').value.trim();
 el('hash').textContent=k?k+' · SHA-256 '+data.hash[k]:'无匹配文件';
 if(k && k.endsWith('.json')){
 try{let v=JSON.parse(s);for(let part of p.split('/').filter(Boolean)){if(!Object.hasOwn(v,part))throw Error();v=v[part]}s=JSON.stringify(v,null,2)}
 catch{ s='路径不存在，请清空路径查看文件结构。' }}
 el('source').textContent=s||'';el('source').scrollTop=0;
}
function list(query=''){
 sel.replaceChildren();for(let f of files.filter(x=>x.toLowerCase().includes(query.toLowerCase())))sel.add(new Option(f,f));
 el('path').value='';show()
}
el('filter').oninput=e=>list(e.target.value);sel.onchange=()=>{el('path').value='';show()};el('go').onclick=show;
el('path').onkeydown=e=>{if(e.key==='Enter')show()};
el('save').onclick=()=>{if(!sel.value)return;let a=document.createElement('a');a.download=sel.value.split('/').pop();a.href=URL.createObjectURL(new Blob([data.raw[sel.value]]));a.click();setTimeout(()=>URL.revokeObjectURL(a.href),3000)};
document.querySelectorAll('[data-file]').forEach(a=>a.onclick=()=>{el('filter').value=a.dataset.file;list(a.dataset.file);if(files.includes(a.dataset.file))sel.value=a.dataset.file;show()});
let current=[];
function updateBatch(){
 const x=current[Number(el('newBatch').value)||0],w=x.watch,y=w.retry||w;
 el('newFacts').textContent='输入 '+x.l+'，命中 '+(x.l-x.s)+'，批宽 '+x.b+'，阈值 '+x.budget+'，'+(w.retry?'触发整批重算':'放行');
 el('newCost').textContent='普通热 '+x.hot.ms.toFixed(2)+' ms，监控草稿 '+w.ms.toFixed(2)+' ms，回退 '+(w.retry?w.retry.ms:0).toFixed(2)+' ms，含判定合计 '+w.total_ms.toFixed(2)+' ms。';
 el('newTiles').replaceChildren();
 let table='<tr><th>题号</th><th>最小分差</th><th>草稿首偏离</th><th>首报警</th><th>最终与冷参考</th></tr>';
 x.keys.forEach((key,i)=>{
   let group=document.createElement('div');group.className='tiles';let label=document.createElement('span');label.textContent=key;group.append(label);
   const g=w.gaps[i],draft=w.ids[i],ref=x.cold.ids[i];
   g.forEach((v,j)=>{let cell=document.createElement('span');cell.textContent=j+1;cell.title='分差 '+v+'，冷 '+ref[j]+'，热 '+draft[j];cell.className=draft[j]!==ref[j]?'diff':'ok';if(v<=x.budget&&draft[j]===ref[j])cell.style.background='#ffcd79';group.append(cell)});
   el('newTiles').append(group);
   table+='<tr><td>'+key+'</td><td>'+Math.min(...g)+'</td><td>'+((draft.findIndex((a,j)=>a!==ref[j])+1)||'—')+'</td><td>'+((g.findIndex(v=>v<=x.budget)+1)||'—')+'</td><td>'+(y.ids[i].every((v,j)=>v===ref[j])?'相同':'偏离')+'</td></tr>'
 });
 el('newRows').innerHTML=table;
}
function newModel(){
 current=JSON.parse(data.raw['results/online/'+el('newModel').value+'-std.json']).batches.slice(49);
 el('newBatch').replaceChildren(...current.map((x,i)=>{let wrong=JSON.stringify(x.cold.ids)!==JSON.stringify(x.watch.ids);return new Option('第 '+(i+1)+' 批 · '+(x.watch.retry?(wrong?'触发且有偏离':'误触发'):(wrong?'漏放':'正确放行')),i)}));updateBatch()
}
el('newBatch').onchange=updateBatch;el('newModel').onchange=newModel;newModel();
let rows=[];
function inspect(){
 let r=rows[Number(el('qid').value)||0]; if(!r)return;
 el('caption').textContent='题号 '+r.key+' · 第 '+r.batch+' 批 · 批宽 '+r.b+' · 输入 '+r.l+' · 命中 '+(r.l-r.s)+' · 后缀 '+r.s;
 let sets=[['默认冷',r.cold],['普通热',r.hot],['所选策略',r.arm]],msg=[];
 el('tiles').replaceChildren();
 sets.forEach(([label,ids],p)=>{
  let group=document.createElement('div');group.className='tiles';let name=document.createElement('span');name.textContent=label;group.append(name);
  let first=ids.findIndex((t,i)=>t!==r.cold[i]);
  ids.forEach((t,i)=>{let cell=document.createElement('span');cell.textContent=i+1;cell.title='第 '+(i+1)+' 步 · ID '+t;cell.className=t===r.cold[i]?'ok':'diff';group.append(cell)});
  el('tiles').append(group);
  if(p)msg.push(label+(first<0?'与默认冷一致':'第 '+(first+1)+' 步首次不同，'+r.cold[first]+' → '+ids[first]))
 });
 el('inspect').textContent=msg.join('。')+'。';
 el('tokens').innerHTML='<tr><th>步</th><th>默认冷</th><th>普通热</th><th>所选策略</th></tr>'+r.cold.map((v,i)=>'<tr><td>'+(i+1)+'</td><td>'+v+'</td><td>'+r.hot[i]+'</td><td>'+r.arm[i]+'</td></tr>').join('')
}
function rebuild(){
 let m=el('model').value,k=el('arm').value;
 let get=mode=>JSON.parse(data.raw['results/operator/'+m+'-'+mode+'.json']).batches,main=get('std'),bi=get('bi');
 rows=[];
 main.forEach((x,i)=>x.keys.forEach((key,j)=>{
  let arm=(k.startsWith('bi_')?bi[i][k.slice(3)]:x[k]).ids[j],cold=x.cold.ids[j],hot=x.hot.ids[j];
  let a=arm.some((v,i)=>v!==cold[i]),b=hot.some((v,i)=>v!==cold[i]);
  rows.push({key,batch:i+1,b:x.b,s:x.s,l:x.l,arm,hot,cold,status:a?(b?'仍偏离':'新增偏离'):(b?'已恢复':'两者一致'),rank:a?0:b?1:2})
 }));
 rows.sort((a,b)=>a.rank-b.rank);el('qid').replaceChildren(...rows.map((r,i)=>new Option(r.key+' · '+r.status,i)));inspect()
}
el('model').onchange=el('arm').onchange=rebuild;el('qid').onchange=inspect;rebuild();
el('expand').onclick=()=>{let open=el('expand').textContent.includes('展开');document.querySelectorAll('details').forEach(d=>d.open=open);el('expand').textContent=open?'收起全部附表':'展开全部附表'};
let obs=new IntersectionObserver(entries=>{for(let e of entries)if(e.isIntersecting)document.querySelectorAll('nav a').forEach(a=>a.classList.toggle('active',a.hash==='#'+e.target.id))},{rootMargin:'0px 0px -70% 0px'});
document.querySelectorAll('section').forEach(s=>obs.observe(s));list();sel.value='results/operator/summary.json';show()
"""
payload = json.dumps({"raw": raw, "hash": records}, ensure_ascii=False).replace(
    "<", "\\u003c"
)
out = Path(sys.argv[1] if len(sys.argv) > 1 else "build/KV_History.html")
out.write_text(
    '<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>KV 缓存复用研究全记录</title><style>'
    + css
    + '</style><body><nav><a class="brand" href="#top">KV / LAB</a>'
    + nav
    + "</nav><main>"
    + hero
    + intro
    + "".join(v for k, t, v in pages)
    + '</main><script type="application/json" id="payload">'
    + payload
    + "</script><script>"
    + js
    + "</script></body></html>",
    encoding="utf8",
)
print(len(raw), len(files), len(pdfs), out.stat().st_size)
