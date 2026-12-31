"""Print the Chinese evidence review from its tracked Markdown source."""

from pathlib import Path

import markdown
from playwright.sync_api import sync_playwright


def main():
    parts = Path("RESEARCH_REVIEW.md").read_text(encoding="utf8").split("\n## ")[1:]
    assert len(parts) == 4
    css = """@page{size:A4;margin:0}body{margin:0;color:#17344a;font:14px/1.55 'Microsoft YaHei',sans-serif}section{box-sizing:border-box;height:297mm;padding:15mm 16mm;position:relative;break-after:page}header,footer{font-size:12px;letter-spacing:1px;color:#006b68}footer{position:absolute;bottom:12mm}h2{font-size:24px;margin:12px 0;border-top:2px solid #008179;padding-top:12px}h3{font-size:17px;color:#006b68;margin:16px 0 6px}p{margin:9px 0}table{border-collapse:collapse;width:100%;font-size:13px;line-height:1.48;margin:12px 0}th,td{padding:6px 8px;text-align:left}th{color:white;background:#14344c}tr:nth-child(even){background:#e6f0f5}td:first-child{min-width:90px;font-weight:bold}li{margin-bottom:6px}ul,ol{padding-left:21px}section:last-child{break-after:auto}"""
    html = "<meta charset=utf-8><style>" + css + "</style>"
    for i, s in enumerate(parts, 1):
        html += (
            "<section><header>KV RUNNING　 /　 实验成果与论文审查　　　　 2027 年 1 月</header><main>"
            + markdown.markdown("## " + s, extensions=["tables"])
            + f"</main><footer>研究审查　 /　 投稿前评估　　　　　　　　　　　　　 {i:02}　 /　04</footer></section>"
        )
    with sync_playwright() as w:
        browser = w.chromium.launch(channel="msedge", headless=True)
        p = browser.new_page()
        p.set_content(html)
        p.emulate_media(media="print")
        for i in range(12):
            gaps = p.evaluate(
                """()=>Array.from(document.querySelectorAll("main"),m=>{let gap=m.nextElementSibling.getBoundingClientRect().top-m.getBoundingClientRect().bottom;if(gap<16)m.style.zoom=1-0.02*("""
                + str(i + 1)
                + """);return gap})"""
            )
            if min(gaps) > 15:
                break
        print(gaps)
        assert min(gaps) > 15
        p.pdf(
            path="RESEARCH_REVIEW.pdf", prefer_css_page_size=True, print_background=True
        )
        browser.close()


if __name__ == "__main__":
    main()
