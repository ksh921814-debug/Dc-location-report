"""
뉴스 수집 + 1차 자동 분류 (네이버 뉴스 검색 API)

공식 API만 사용하므로 사이트를 직접 긁지 않습니다(이용약관 문제 없음).
자동 분류는 1차 필터일 뿐이라, 엑셀의 '검수' 열에서 사람이 최종 확인합니다.
"""

import html
import os
import re
import time

import pandas as pd
import requests

# ── 분류 사전 ──────────────────────────────────────────────
CAPITAL_AREA = ["서울", "경기", "인천", "하남", "안양", "고양", "삼송", "파주", "용인",
                "안산", "남양주", "시흥", "김포", "부천", "평택", "수원", "성남", "분당",
                "가산", "금천", "구로", "상암", "의왕", "광명", "화성", "죽전"]
REGION_AREA = {
    "강원": ["강원", "동해", "원주", "춘천", "삼척", "강릉"],
    "부산": ["부산", "에코델타"],
    "울산": ["울산"],
    "경남": ["경남", "창원", "사천", "김해"],
    "경북": ["경북", "구미", "포항", "경주"],
    "대구": ["대구"],
    "전남·광주": ["전남", "해남", "솔라시도", "광주", "나주", "영암", "여수"],
    "전북": ["전북", "새만금", "군산", "전주"],
    "충청": ["충남", "충북", "충청", "세종", "대전", "당진", "천안", "오창", "음성"],
    "제주": ["제주"],
}
ACTOR_TYPE = {
    "통신사": ["SK텔레콤", "SKT", "KT", "LG유플러스", "SK브로드밴드"],
    "플랫폼·클라우드": ["네이버", "카카오", "삼성SDS", "LG CNS", "NHN", "AWS", "아마존",
                       "마이크로소프트", "구글", "오라클", "엔비디아"],
    "에너지·대기업": ["GS", "SK에코플랜트", "SK가스", "한전", "LS", "두산", "한화", "포스코"],
    "건설·디벨로퍼": ["DL이앤씨", "현대건설", "삼성물산", "GS건설", "대우건설",
                     "롯데건설", "태영", "HDC"],
    "국내 운용사": ["이지스", "코람코", "마스턴", "IGIS", "신한리츠", "KB자산", "미래에셋"],
    "외국계 운용사": ["케펠", "Keppel", "액티스", "Actis", "브룩필드", "Brookfield",
                     "블랙록", "KKR", "디지털엣지", "Digital Edge", "에퀴닉스", "Equinix",
                     "스톤피크", "맥쿼리", "ESR", "프린스턴디지털"],
    "정부·공공": ["과기정통부", "국가 AI", "코아크", "KOACC"],
}
STAGE = [  # 위에서부터 먼저 걸리는 단계로 분류 (늦은 단계 우선)
    ("무산", ["무산", "철회", "백지화", "취소", "불허"]),
    ("준공", ["준공", "가동", "개소", "운영 개시"]),
    ("착공", ["착공", "기공식", "첫 삽"]),
    ("인허가", ["건축허가", "인허가", "전력계통영향평가 통과", "승인"]),
    ("계획", ["MOU", "업무협약", "추진", "검토", "계획", "유치"]),
]
OPPOSITION = ["주민 반대", "주민 반발", "반발", "민원", "전자파", "집회", "행정심판"]
MW_RE = re.compile(r"(\d{1,3}(?:,\d{3})*(?:\.\d+)?)\s*(GW|기가와트|MW|메가와트|㎿)", re.I)


def clean(text: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", text or "")).strip()


def extract_mw(text: str):
    """기사 속 가장 큰 용량을 MW로 (GW는 ×1000). 없으면 None."""
    vals = []
    for num, unit in MW_RE.findall(text):
        v = float(num.replace(",", ""))
        if unit.upper() == "GW" or unit == "기가와트":
            v *= 1000
        vals.append(v)
    return max(vals) if vals else None


def classify_region(text: str):
    for region, keys in REGION_AREA.items():
        if any(k in text for k in keys):
            return "비수도권", region
    if any(k in text for k in CAPITAL_AREA):
        return "수도권", "수도권"
    return "미상", ""


def classify_actor(text: str) -> str:
    return ", ".join(t for t, keys in ACTOR_TYPE.items() if any(k in text for k in keys))


def classify_stage(text: str) -> str:
    for stage, keys in STAGE:
        if any(k in text for k in keys):
            return stage
    return "기타"


# ── 수집 ──────────────────────────────────────────────────
def _fetch(query: str, n: int, cid: str, secret: str) -> list[dict]:
    headers = {"X-Naver-Client-Id": cid, "X-Naver-Client-Secret": secret}
    out = []
    for start in range(1, min(n, 1000) + 1, 100):
        r = requests.get(
            "https://openapi.naver.com/v1/search/news.json",
            headers=headers,
            params={"query": query, "display": 100, "start": start, "sort": "date"},
            timeout=15,
        )
        r.raise_for_status()
        items = r.json().get("items", [])
        for it in items:
            it["query"] = query
        out.extend(items)
        if len(items) < 100:
            break
        time.sleep(0.15)
    return out


def classify(df: pd.DataFrame) -> pd.DataFrame:
    """원본 기사 DataFrame(title, description, pubDate, originallink, link, query) → 분류 결과."""
    df = df.copy()
    df["제목"] = df["title"].map(clean)
    df["요약"] = df["description"].map(clean)
    df["기사일"] = pd.to_datetime(df["pubDate"], format="%a, %d %b %Y %H:%M:%S %z").dt.date
    df = df[df["제목"].str.contains("데이터센터|IDC|AIDC|데이터 센터", regex=True)]
    df["_key"] = df["제목"].str.replace(r"[^가-힣A-Za-z0-9]", "", regex=True)
    df = df.drop_duplicates("_key")

    text = df["제목"] + " " + df["요약"]
    region = text.map(classify_region)
    df["권역"] = region.map(lambda x: x[0])
    df["지역"] = region.map(lambda x: x[1])
    df["용량(MW)"] = text.map(extract_mw)
    df["사업주체 유형"] = text.map(classify_actor)
    df["단계"] = text.map(classify_stage)
    df["민원 언급"] = text.map(lambda t: "Y" if any(k in t for k in OPPOSITION) else "")
    df["원문링크"] = df["originallink"].where(df["originallink"] != "", df["link"])
    df["검색어"] = df["query"]
    cols = ["기사일", "제목", "권역", "지역", "용량(MW)", "사업주체 유형", "단계",
            "민원 언급", "요약", "원문링크", "검색어", "_key"]
    return df[cols].sort_values("기사일", ascending=False).reset_index(drop=True)


def crawl(queries: list[str], since: str, max_per_query: int) -> pd.DataFrame:
    cid, secret = os.environ.get("NAVER_ID"), os.environ.get("NAVER_SECRET")
    if not cid or not secret:
        raise SystemExit("환경변수 NAVER_ID / NAVER_SECRET 가 없습니다. README의 '키 설정'을 보세요.")
    rows = []
    for q in queries:
        print(f"  [수집] {q}")
        rows += _fetch(q, max_per_query, cid, secret)
    if not rows:
        return classify(pd.DataFrame(columns=["title", "description", "pubDate",
                                              "originallink", "link", "query"]))
    df = classify(pd.DataFrame(rows))
    return df[df["기사일"] >= pd.to_datetime(since).date()].reset_index(drop=True)
