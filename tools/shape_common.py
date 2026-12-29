"""Shared chart helpers for the two manuscripts. Use repository fonts and vector paths."""

import research_report as p

p.REPO = "https://github.com/aitachi/kv-running/blob/main/"


def prepare(folder):
    p.pages.clear()
    p.DOC = p.BASE / folder
    p.TMP = p.BASE / "build" / folder
    p.ART = p.DOC / "figures"
    for d in (p.TMP, p.ART):
        d.mkdir(exist_ok=True, parents=True)


def table(labels, rows, xs, top=124, h=43, fs=17):
    for i, row in enumerate([labels] + rows):
        y = top + i * h
        p.box(22, y, 956, h, p.N if not i else p.S if i % 2 else p.L)
        for j, (x, val) in enumerate(zip(xs, row)):
            p.txt(
                x,
                y + h * 0.5,
                str(val),
                fs,
                p.W if not i else p.N,
                bold=not i,
                width=(xs + [985])[j + 1] - x - 6,
            )


def chapter(key, draw, title, desc, eq, notes, src):
    p.chapter(key, draw, title, desc, eq, notes, src, src)


def effect(v):
    return f"{v['delta']:+.2f}% [{v['ci'][0]:+.2f}%, {v['ci'][1]:+.2f}%]"


def finish(name, title, lines):
    (p.DOC / "measurements.md").write_text("\n".join(lines).rstrip() + "\n", encoding="utf8")
    p.make_report(name, title)
