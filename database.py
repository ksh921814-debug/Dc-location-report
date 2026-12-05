"""
엑셀 DB 관리 (data/dc_db.xlsx)

시트 구성
  사례DB    : 사람이 관리하는 검수 완료 사례. 코드가 내용을 바꾸지 않음.
              '보고서표시'에 Y 를 넣은 행이 보고서 사례 표에 나감.
  기사_누적 : 매일 수집한 기사를 중복 없이 누적. '검수' 열(O/X/중복)은 사람이 채우고, 다음 실행에도 유지됨.
  신규후보  : 오늘 처음 수집된 기사. 사례DB로 옮길지 검토할 목록.
  집계      : 기사_누적 기준 권역×단계 건수.
"""

from datetime import date
from pathlib import Path

import pandas as pd

CASE_COLS = ["사업명", "권역", "지역", "용량(MW)", "사업주체", "주체 유형", "단계",
             "시점", "핵심 특징", "출처", "보고서표시"]


def load_cases(path: Path) -> pd.DataFrame:
    df = pd.read_excel(path, sheet_name="사례DB")
    df["용량(MW)"] = pd.to_numeric(df["용량(MW)"], errors="coerce")
    df["보고서표시"] = df["보고서표시"].fillna("").astype(str).str.upper()
    return df


def update_db(path: Path, new_articles: pd.DataFrame | None) -> dict:
    """기사 누적·신규후보·집계를 갱신하고, 보고서에 쓸 숫자를 돌려준다."""
    cases = load_cases(path)
    try:
        old = pd.read_excel(path, sheet_name="기사_누적")
    except ValueError:  # 첫 실행
        old = pd.DataFrame()

    today = date.today().isoformat()
    if new_articles is not None and len(new_articles):
        known = set(old["_key"]) if "_key" in old else set()
        fresh = new_articles[~new_articles["_key"].isin(known)].copy()
        fresh["수집일"] = today
        fresh["검수"] = ""
        merged = pd.concat([old, fresh], ignore_index=True)
    else:
        fresh = pd.DataFrame(columns=list(old.columns) or ["제목"])
        merged = old

    if len(merged):
        merged = merged.sort_values("기사일", ascending=False)
        summary = pd.pivot_table(merged, index="권역", columns="단계", values="제목",
                                 aggfunc="count", fill_value=0, margins=True,
                                 margins_name="합계")
    else:
        summary = pd.DataFrame()

    with pd.ExcelWriter(path, engine="openpyxl") as w:
        cases.to_excel(w, sheet_name="사례DB", index=False)
        merged.to_excel(w, sheet_name="기사_누적", index=False)
        fresh.to_excel(w, sheet_name="신규후보", index=False)
        summary.to_excel(w, sheet_name="집계")
    _tidy(path)

    pending = int((merged.get("검수", pd.Series(dtype=str)).fillna("") == "").sum())
    return {"cases": cases, "n_articles": len(merged), "n_new": len(fresh), "n_pending": pending}


def _tidy(path: Path):
    """열 너비·머리글 고정 정도의 가벼운 서식."""
    from openpyxl import load_workbook
    from openpyxl.styles import Font, PatternFill

    wb = load_workbook(path)
    for ws in wb.worksheets:
        ws.freeze_panes = "B2"
        for c in ws[1]:
            c.font = Font(bold=True)
            c.fill = PatternFill("solid", fgColor="F2F2F2")
        for col in ws.columns:
            longest = max((len(str(c.value)) for c in col if c.value is not None), default=6)
            ws.column_dimensions[col[0].column_letter].width = min(max(8, longest * 1.6), 60)
    wb.save(path)
