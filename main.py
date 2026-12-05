"""
매일 실행하는 진입점: 뉴스 수집 → 엑셀 DB 갱신 → 1페이지 PDF 보고서 생성

  python main.py              # 전체 실행 (네이버 API 키 필요)
  python main.py --no-crawl   # 수집 없이 엑셀·설정만으로 보고서 다시 만들기
  python main.py --sample     # API 없이 예시 기사로 시험 실행

결과
  data/dc_db.xlsx                 엑셀 DB (사례DB·기사_누적·신규후보·집계)
  output/report_YYYYMMDD.pdf      날짜별 보고서
  output/latest.pdf, latest.html  최신본 (GitHub에서 바로 열람용)
"""

import argparse
import os
import shutil
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import yaml

import crawler
import database
import report

ROOT = Path(__file__).parent
DB = ROOT / "data" / "dc_db.xlsx"
OUT = ROOT / "output"


def load_env_file():
    """.env 파일이 있으면 NAVER_ID / NAVER_SECRET 을 읽어 온다 (GitHub에는 올리지 말 것)."""
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.strip().startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())


def sample_articles() -> pd.DataFrame:
    rows = [
        ("GS, 동해에 1.2GW AI 데이터센터 착공…2029년 가동", "강원 동해 북평산단 1단계 100MW"),
        ("삼성SDS, 구미 AI 데이터센터 기공식…60MW로 시작", "최대 120MW까지 확장"),
        ("고양 덕이동 데이터센터 주민 반발 집회 이어져", "전자파·소음 우려"),
    ]
    now = datetime.now().strftime("%a, %d %b %Y %H:%M:%S +0900")
    df = pd.DataFrame([{"title": t, "description": d, "pubDate": now, "originallink": "",
                        "link": "https://news.example/sample", "query": "sample"} for t, d in rows])
    return crawler.classify(df)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-crawl", action="store_true")
    ap.add_argument("--sample", action="store_true")
    args = ap.parse_args()

    load_env_file()
    cfg = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
    OUT.mkdir(exist_ok=True)

    print("1) 뉴스 수집")
    if args.sample:
        articles = sample_articles()
    elif args.no_crawl:
        articles = None
    else:
        c = cfg["crawl"]
        articles = crawler.crawl(c["queries"], c["since"], c["max_per_query"])
    print(f"   {0 if articles is None else len(articles)}건")

    print("2) 엑셀 DB 갱신")
    db = database.update_db(DB, articles)
    print(f"   누적 {db['n_articles']}건 / 신규 {db['n_new']}건 / 사례DB {len(db['cases'])}건")

    print("3) 보고서 생성")
    stamp = datetime.now(ZoneInfo("Asia/Seoul")).strftime("%Y%m%d")
    html = report.render_html(cfg, db)
    html_path = OUT / "latest.html"
    html_path.write_text(html, encoding="utf-8")
    pdf_path = OUT / f"report_{stamp}.pdf"
    report.html_to_pdf(html_path, pdf_path, cfg["report"]["footer"])
    shutil.copy(pdf_path, OUT / "latest.pdf")
    print(f"   → {pdf_path.name}, latest.pdf")


if __name__ == "__main__":
    main()
