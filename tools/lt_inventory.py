"""Produce the reproducible index for raw evidence and manuscript sources."""

import json
import subprocess
from collections import Counter
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def inventory():
    rows = []
    paths = (
        subprocess.check_output(
            [
                "git",
                "-c",
                "core.quotepath=false",
                "ls-files",
                "--stage",
                "--",
                ".",
                ":(exclude)EVIDENCE_FILES.md",
            ],
            cwd=ROOT,
        )
        .decode("utf8")
        .splitlines()
    )
    entries = [(x.split()[1], x.split("\t", 1)[1]) for x in paths]
    out = subprocess.check_output(
        ["git", "cat-file", "--batch"],
        input="".join(h + "\n" for h, _ in entries).encode(),
        cwd=ROOT,
    )
    off = 0
    for oid, rel in entries:
        e = out.index(b"\n", off)
        got, kind, size = out[off:e].decode().split()
        if got != oid or kind != "blob":
            raise ValueError(rel)
        blob = out[e + 1 : e + 1 + int(size)]
        off = e + 2 + int(size)
        path = Path(rel)
        folder = path.parts[0] if len(path.parts)>1 else "root"
        if path.suffix == ".json":
            json.loads(blob)
        key = (
            "results/" + (path.parent.name if path.parent.name != "results" else "base")
            if folder == "results"
            else folder
        )
        rows.append((key, rel, len(blob), sha256(blob).hexdigest()))
    return rows


if __name__ == "__main__":
    rows = inventory()
    counts = Counter(row[0] for row in rows)
    lines = [
        "# 历史实验文件与校验索引",
        "",
        "收录仓库实验记录、代码、论文、图表与技术文档。按 Git 暂存区对象字节计算 SHA-256。以相同 Git 换行设置复核，避免把工作树的自动换行转换误判为数据漂移。文件数量不代表独立实验数。",
        "",
        "[结论和成熟度](RESEARCH_LEDGER.md) · [项目入口](README.md)",
        "",
        "|目录|文件数|",
        "|---|---:|",
    ]
    lines.extend(f"|{k}|{v}|" for k, v in sorted(counts.items()))
    for kind in sorted(counts):
        lines += ["", "## " + kind, "", "|文件|字节|SHA-256|", "|---|---:|---|"]
        lines.extend(
            f"|[{rel}]({rel})|{size}|`{h}`|" for k, rel, size, h in rows if k == kind
        )
    (ROOT / "EVIDENCE_FILES.md").write_text("\n".join(lines) + "\n", encoding="utf8")
    print(len(rows), dict(counts))
