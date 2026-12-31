"""Read every versioned result blob through the pinned pre-study commit."""

import hashlib
import json
import subprocess
from pathlib import Path

BASE = "0cc970f68a002e2e836460c33a40166f5ccb78aa"
D = Path("results/rowtest")


def git(*args):
    return subprocess.check_output(["git", *args])


def scan():
    commits = git("rev-list", "--reverse", BASE).decode().splitlines()
    catalog = {}
    runs = []
    old = {}
    p = subprocess.Popen(
        ["git", "cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE
    )
    for commit in commits:
        tree = {}
        for line in git("ls-tree", "-r", commit).decode().splitlines():
            info, path = line.split("\t", 1)
            if path.startswith(
                (
                    "results/",
                    "examples/",
                    "tests/",
                    "docs/",
                    "tools/",
                    "01_evidence/",
                    "02_selective/",
                )
            ) or path.endswith(".md"):
                oid = info.split()[-1]
                tree[path] = oid
                if oid in catalog:
                    continue
                p.stdin.write((oid + "\n").encode())
                p.stdin.flush()
                size = int(p.stdout.readline().split()[-1])
                blob = p.stdout.read(size)
                if len(blob) != size or p.stdout.read(1) != b"\n":
                    raise ValueError(path)
                rec = {
                    "first": commit[:7],
                    "path": path,
                    "bytes": size,
                    "sha256": hashlib.sha256(blob).hexdigest(),
                }
                if path.endswith(".json"):
                    obj = json.loads(blob)
                    rec["root"] = (
                        list(obj)[:32] if isinstance(obj, dict) else type(obj).__name__
                    )
                    rec["records"] = (
                        {k: len(v) for k, v in obj.items() if isinstance(v, list)}
                        if isinstance(obj, dict)
                        else len(obj)
                    )
                elif path.endswith((".py", ".tex", ".md", ".log")):
                    rec["lines"] = len(blob.splitlines())
                catalog[oid] = rec
        runs.append(
            {
                "commit": commit,
                "subject": git("show", "-s", "--format=%s", commit).decode().strip(),
                "changed": {k: v for k, v in tree.items() if old.get(k) != v},
                "removed": sorted(set(old) - set(tree)),
            }
        )
        old = tree
    p.stdin.close()
    if p.wait():
        raise RuntimeError("git")
    counts = {
        k: sum(path.startswith("results/") and path.endswith(".json") for path in paths)
        for k, paths in (
            ("current", tree),
            ("unique_blobs", [v["path"] for v in catalog.values()]),
        )
    }
    counts["commits"] = len(runs)
    print(counts)
    return {"counts": counts, "history": runs, "objects": catalog}


if __name__ == "__main__":
    (D / "history.json").write_bytes(
        (json.dumps(scan(), indent=2, ensure_ascii=False) + "\n").encode()
    )
