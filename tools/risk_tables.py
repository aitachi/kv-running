"""Render both held-out tests, including phase ablations and same-device controls."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
data = json.loads((ROOT / "results/risk/summary.json").read_text(encoding="utf8"))
lines = [
    "# 分段风险检测 · 全量配对表",
    "",
    "[复现与计时口径](REPRODUCE_RISK.md) · [原始 ID 和 HTTP 时钟](results/risk/) · [实证分析](01_evidence/README.md) · [方法](02_selective/README.md)",
    "",
    "时间单位为 ms。均值与 P95 为客户端发起 POST 到收到完整 ID。总时长为每窗末次响应时刻之和，含等待。另列含预热时长。峰值为 PyTorch 最大分配 MiB。并发为 HTTP 在途请求最大数，迟发为最大发送滞后。命中率按输入 token 加权。",
    "",
    "偏离先比较本模式冷参考，再比较同组默认冷参考。bi 为 vLLM 批次不变模式。fit 缩池到 261 页。A 组其余路径 304 页，B 和 C 组统一 261 页。未检测路径没有 TP、FP、FN。检测路径按本次实际草稿判定。不同路径的草稿可能不同。",
    "",
    "## 原 120 条 · 重测",
    "",
    "以原冷输出为参照，变化数为新草稿与对应历史草稿的 ID 偏离数。时间不含预热。",
    "",
    "|路径|TP|FP|FN|最终偏离|草稿变化|重算批数|重算|总时长|",
    "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
]
for k, r in data["revisit"].items():
    lines.append(
        "|"
        + k
        + "|"
        + "|".join(
            "—" if k == "warm" and x in ("tp", "fp", "fn") else str(r[x])
            for x in ("tp", "fp", "fn", "diff", "changed", "calls", "retry", "ms")
        )
        + "|"
    )
for m in data["models"].values():
    lines.extend(
        [
            "",
            "## " + m["name"],
            "",
            f"{m['gpu']}，vLLM {m['version']}。标准和受限 KV 张量分别为 {m['pools']['normal']} 和 {m['pools']['fit']} MiB。",
            "",
            "### 检测器消融（A、B 各 32 个题号，C 共 72 个题号。expanded 仅用于 C 组，训练另含 A 组固定草稿）",
            "",
            "表格各格为 TP / FP / FN / 涉及批次数。在相同的固定阈值草稿上离线重放，控制重算造成的后续命中变化。仅检测，不计时。阈值按生成顺序排列，−1 为关闭。phase 按首次分歧估计，global、two 和 four 在有限集合搜索。",
            "",
            "|检测器|阈值|校准 56|A 组 72|B 组 72|C 组 72|",
            "|---|---|---|---|---|---|",
        ]
    )
    for k, t in m["levels"].items():
        vals = [
            " / ".join(str(s[k][q]) for q in ("tp", "fp", "fn", "calls"))
            if k in s
            else "—"
            for s in (m["cal"], m["A"]["offline"], m["B"]["offline"], m["C"]["offline"])
        ]
        lines.append(f"|{k}|{t}|" + "|".join(vals) + "|")
    for c in "ABC":
        tr = m[c]["trial"]
        for group in next(iter(tr.values())):
            lines.extend(
                [
                    "",
                    f"### {c} 组 · "
                    + ("全部窗口" if group == "all" else group + " 输入"),
                    "",
                    "|模式与路径|均值|P95|总时长|含预热|服务|重算|峰值|并发|迟发|",
                    "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
                ]
            )
            for k, entry in tr.items():
                v = entry[group]
                lines.append(
                    "|"
                    + k
                    + "|"
                    + "|".join(
                        f"{v[z]:.2f}"
                        for z in (
                            "mean",
                            "p95",
                            "span",
                            "inclusive",
                            "service",
                            "retry",
                            "peak",
                            "concurrent",
                            "late",
                        )
                    )
                    + "|"
                )
            lines.extend(
                [
                    "",
                    "|模式与路径|请求|TP|FP|FN|重算批数|重算后仍异|偏离|对默认偏离|命中 %|零命中行|",
                    "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
                ]
            )
            for k, entry in tr.items():
                v = entry[group]
                vals = [
                    str(v[z]) if k.endswith(("fixed", "adaptive")) else "—"
                    for z in ("tp", "fp", "fn")
                ]
                lines.append(
                    f"|{k}|{v['n']}|"
                    + "|".join(
                        vals
                        + [
                            str(v[z])
                            for z in (
                                "calls",
                                "retry_diff",
                                "diff",
                                "vs_default",
                                "hit_pct",
                                "zero_hits",
                            )
                        ]
                    )
                    + "|"
                )
(ROOT / "RISK_TABLES.md").write_text("\n".join(lines) + "\n", encoding="utf8")
