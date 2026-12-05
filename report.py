"""
config.yaml + 사례DB → HTML → A4 PDF (Playwright/Chromium)
"""

from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
from jinja2 import Environment, FileSystemLoader

ROOT = Path(__file__).parent
MARK = {2: "++", 1: "+", 0: "0", -1: "−", -2: "−−"}


def _fmt_mw(v) -> str:
    return "–" if pd.isna(v) else f"{v:,.0f} MW"


def _ach(cfg: dict) -> dict:
    hyps = cfg["hypotheses"]
    rows = cfg["evidence"]
    negs = [sum(min(r["scores"][i], 0) for r in rows) for i in range(len(hyps))]
    best = max(negs)  # 0에 가장 가까운 값
    out = []
    for name, neg in zip(hyps, negs):
        out.append({"name": name, "neg_label": str(neg).replace("-", "−"), "survives": neg == best})
    # "H1. 전력 제약" → "전력 제약(H1)"
    alive = [f"{h['name'].split('. ', 1)[-1]}({h['name'].split('.')[0]})" for h in out if h["survives"]]
    return {
        "hyps": out,
        "rows": [{"text": r["text"], "marks": [MARK[s] for s in r["scores"]]} for r in rows],
        "headline": " 및 ".join(alive) + " 생존",
    }


def _kpis(cfg_kpis: list, cases: pd.DataFrame) -> list:
    top = cases.loc[cases["용량(MW)"].idxmax()] if cases["용량(MW)"].notna().any() else None
    auto = {
        "auto:max_mw": f"{top['용량(MW)']:,.0f}" if top is not None else "–",
        "auto:max_mw_name": f"{top['사업명']} ({top['권역']})" if top is not None else "",
    }
    return [{k: auto.get(str(v), v) for k, v in item.items()} for item in cfg_kpis]


def _cases(cases: pd.DataFrame) -> list:
    shown = cases[cases["보고서표시"] == "Y"]
    return [{
        "name": f"{c['사업명']} / {str(c['지역']).split()[-1]}",
        "zone": c["권역"],
        "mw": _fmt_mw(c["용량(MW)"]),
        "stage": c["단계"],
        "strong": any(k in str(c["단계"]) for k in ("착공", "무산")),
        "note": "" if pd.isna(c["핵심 특징"]) else c["핵심 특징"],
    } for _, c in shown.iterrows()]


def render_html(cfg: dict, db: dict) -> str:
    env = Environment(loader=FileSystemLoader(ROOT / "templates"), autoescape=True)
    now = datetime.now(ZoneInfo("Asia/Seoul"))
    return env.get_template("report.html.j2").render(
        r=cfg["report"],
        summary=cfg["summary"],
        kpis=_kpis(cfg["kpis"], db["cases"]),
        ach=_ach(cfg["ach"]),
        cases=_cases(db["cases"]),
        implications=cfg["implications"],
        sources=cfg["sources"],
        n_cases=len(db["cases"]),
        n_articles=db["n_articles"],
        n_pending=db["n_pending"],
        updated=now.strftime("%Y.%m.%d %H:%M KST"),
    )


def html_to_pdf(html_path: Path, pdf_path: Path, footer_text: str):
    from playwright.sync_api import sync_playwright

    footer = (
        '<div style="width:100%;margin:0 16mm;border-top:1px solid #555;padding-top:5px;'
        'font-family:\'Times New Roman\',\'Liberation Serif\',Batang,\'Noto Serif CJK KR\',serif;'
        'font-size:8pt;color:#333;display:flex;justify-content:space-between">'
        f'<span>{footer_text}</span>'
        '<span>Page <span class="pageNumber"></span> of <span class="totalPages"></span></span></div>'
    )
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch()
        except Exception:  # 내장 Chromium이 없으면 설치된 Chrome 사용
            browser = p.chromium.launch(channel="chrome")
        page = browser.new_page()
        page.goto(html_path.resolve().as_uri(), wait_until="networkidle")
        page.pdf(
            path=str(pdf_path), format="A4", print_background=True,
            display_header_footer=True, header_template="<span></span>", footer_template=footer,
            margin={"top": "14mm", "bottom": "18mm", "left": "16mm", "right": "16mm"},
        )
        browser.close()
