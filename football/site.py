"""reports/*.md -> site/*.html (정적 사이트). BePro는 site/bepro/ 에 별도 구성.

실행: python -m football.site
"""
from __future__ import annotations

import re
import shutil
from pathlib import Path

import markdown

from . import fotmob
from .report import slug

ROOT = Path(__file__).resolve().parent.parent
REPORTS = ROOT / "reports"
SITE = ROOT / "site"
BEPRO_SRC = ROOT / "bepro"

CSS = """
:root{--bg:#0f1720;--panel:#16212d;--line:#24364a;--fg:#e6edf3;--mut:#93a4b8;--acc:#3fb950;--bad:#f0883e}
@media (prefers-color-scheme: light){:root{--bg:#f6f8fa;--panel:#fff;--line:#d0d7de;--fg:#1f2328;--mut:#59636e;--acc:#1a7f37;--bad:#bc4c00}}
*{box-sizing:border-box}body{margin:0;font:15px/1.6 -apple-system,"Segoe UI","Noto Sans KR",sans-serif;background:var(--bg);color:var(--fg)}
.wrap{display:grid;grid-template-columns:240px 1fr;min-height:100vh}
nav{background:var(--panel);border-right:1px solid var(--line);padding:18px 14px;position:sticky;top:0;height:100vh;overflow:auto}
nav h2{font-size:13px;color:var(--mut);margin:18px 6px 6px;text-transform:uppercase;letter-spacing:.05em}
nav a{display:block;padding:6px 8px;border-radius:6px;color:var(--fg);text-decoration:none;font-size:14px}
nav a:hover,nav a.on{background:var(--line)}
main{padding:28px 36px;max-width:1150px;overflow-x:auto}
h1{margin-top:0}h2{border-bottom:1px solid var(--line);padding-bottom:6px;margin-top:36px}
table{display:block;overflow-x:auto;max-width:100%;border-collapse:collapse;margin:10px 0 22px;font-size:13px;font-variant-numeric:tabular-nums}
th,td{border-bottom:1px solid var(--line);padding:5px 10px;text-align:left;white-space:nowrap}
th{color:var(--mut);font-weight:600}tr:hover td{background:var(--panel)}
img{max-width:100%;border-radius:8px;background:#fff;margin:8px 0}
em{color:var(--mut)}li{margin:4px 0}code{background:var(--panel);padding:1px 5px;border-radius:4px}
.W{color:var(--acc);font-weight:700}.L{color:var(--bad);font-weight:700}
@media(max-width:800px){.wrap{grid-template-columns:1fr}nav{position:static;height:auto}main{padding:18px}}
"""


def nav_html(active: str, prefix: str = "") -> str:
    items = [("index.html", "요약 · 한국 선수")]
    items += [(f"{slug(n)}.html", n) for n in fotmob.LEAGUES.values()]
    links = "".join(f'<a href="{prefix}{h}" class="{"on" if h == active else ""}">{t}</a>'
                    for h, t in items)
    return (f'<nav><strong>⚽ 축구 분석</strong><h2>FotMob 리그</h2>{links}'
            f'<h2>별도</h2><a href="{prefix}bepro/index.html" class="{"on" if active == "bepro" else ""}">BePro 분석</a></nav>')


def page(title: str, body: str, active: str, prefix: str = "") -> str:
    return (f'<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width,initial-scale=1"><title>{title}</title>'
            f'<link rel="stylesheet" href="{prefix}style.css"></head><body><div class="wrap">'
            f'{nav_html(active, prefix)}<main>{body}</main></div></body></html>')


def color_form(html: str) -> str:
    def rep(m):
        return "<td>" + "".join(f'<span class="{c}">{c}</span>' if c in "WL" else c
                                for c in m.group(1)) + "</td>"
    return re.sub(r"<td>([WDL]{1,5})</td>", rep, html)


def md_to_html(text: str) -> str:
    text = re.sub(r"\]\(([\w\-]+)\.md\)", r"](\1.html)", text)
    return color_form(markdown.markdown(text, extensions=["tables"]))


def build():
    if SITE.exists():
        shutil.rmtree(SITE)
    SITE.mkdir()
    (SITE / "style.css").write_text(CSS, encoding="utf-8")
    if (REPORTS / "charts").exists():
        shutil.copytree(REPORTS / "charts", SITE / "charts")

    for md in REPORTS.glob("*.md"):
        name = "index.html" if md.stem == "README" else f"{md.stem}.html"
        text = md.read_text(encoding="utf-8")
        title = text.splitlines()[0].lstrip("# ")
        (SITE / name).write_text(page(title, md_to_html(text), name), encoding="utf-8")

    # BePro: 별도 섹션
    bp = SITE / "bepro"
    bp.mkdir()
    src = BEPRO_SRC / "BEPRO_REPORT.md"
    text = src.read_text(encoding="utf-8") if src.exists() else "# BePro 분석\n\n_자료 대기 중_"
    for f in BEPRO_SRC.glob("*.png"):
        shutil.copy(f, bp / f.name)
    (bp / "index.html").write_text(page("BePro 분석", md_to_html(text), "bepro", "../"),
                                   encoding="utf-8")
    print("site ->", SITE)


if __name__ == "__main__":
    build()
