"""Audit JSON integrity, byte-level duplication and HTTP denominators at the review snapshot."""

import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path


def audit():
    root = Path("results")
    groups = Counter()
    seen = defaultdict(list)
    failed = {"dir-7", "s32", "scheck"}
    requests = {}
    incomplete = {}
    for p in sorted(root.rglob("*.json")):
        raw = p.read_bytes()
        obj = json.loads(raw)
        groups[p.parent.name if p.parent != root else "base"] += 1
        seen[hashlib.sha256(raw).hexdigest()].append(p.as_posix())
        if p.parent.name == "dispatch" and isinstance(obj, dict):
            if p.stem in failed:
                incomplete[p.stem] = len(obj["rows"])
            elif (
                obj.get("arms")
                and obj.get("blocks")
                and isinstance(obj.get("rows"), list)
            ):
                n = obj["blocks"] * len(obj["arms"]) * (1 + int(obj["reverse"]))
                if len(obj["rows"]) != n or any(
                    len(r["clients"]) != 80 for r in obj["rows"]
                ):
                    raise ValueError(p)
                requests[p.stem] = n * 80
    ids = []
    for name in ("next", "hold", "audit", "serve22"):
        path = root / "dispatch" / (name + ".json")
        if path.exists():
            ids.extend(
                k for r in json.loads(path.read_bytes())["rows"] for k in r["keys"]
            )
    if len(ids) != len(set(ids)):
        raise ValueError("repeated question ID")
    ledger = Path("RESEARCH_LEDGER.md").read_text(encoding="utf8")
    links = re.findall(r"\]\(([^)#]+)", ledger)
    missing = sorted(
        {p for p in links if not p.startswith("http") and not Path(p).exists()}
    )
    return {
        "groups": dict(groups),
        "json": sum(groups.values()),
        "identical": [v for v in seen.values() if len(v) > 1],
        "partial": incomplete,
        "http": requests,
        "complete_http": sum(requests.values()),
        "ids": len(ids),
        "missing_ledger_links": missing,
    }


if __name__ == "__main__":
    import csv

    a = audit()
    print(json.dumps(a, indent=2))
    seen = {}
    with Path("EXPERIMENTS.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(
            [
                "分组",
                "相对路径",
                "记录类型",
                "模型",
                "设备",
                "版本",
                "顶层 rows 数",
                "完整 dispatch HTTP 次数",
                "相同内容首份",
                "SHA256",
            ]
        )
        for p in sorted(Path("results").rglob("*.json")):
            raw = p.read_bytes()
            d = json.loads(raw)
            if not isinstance(d, dict):
                d = {}
            h = hashlib.sha256(raw).hexdigest()
            prior = seen.setdefault(h, p.as_posix())
            group = "base" if p.parent.name == "results" else p.parent.name
            kind = (
                "未完成，排除"
                if group == "dispatch" and p.stem in a["partial"]
                else "完全相同副本"
                if prior != p.as_posix()
                else "汇总或元数据"
                if p.stem in ("environment", "summary")
                else "记录"
            )
            writer.writerow(
                [
                    group,
                    p.as_posix(),
                    kind,
                    *[str(d.get(k, ""))[:100] for k in ("model", "gpu", "version")],
                    len(d["rows"]) if isinstance(d.get("rows"), list) else "",
                    a["http"].get(p.stem, "") if group == "dispatch" else "",
                    prior if prior != p.as_posix() else "",
                    h,
                ]
            )
