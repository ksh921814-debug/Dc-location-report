# 국내 데이터센터 입지 변화 분석: 자동 보고서

매일 아침 7시에 뉴스를 수집해 **엑셀 DB**를 갱신하고, **1페이지 PDF 보고서**를 다시 만듭니다.

```
뉴스 수집(네이버 API) → data/dc_db.xlsx 갱신 → output/latest.pdf 생성
```

- 최신 보고서: [`output/latest.pdf`](output/latest.pdf)
- 엑셀 DB: [`data/dc_db.xlsx`](data/dc_db.xlsx) (사례DB · 기사_누적 · 신규후보 · 집계)

## 폴더 구성

| 파일 | 역할 |
|---|---|
| `main.py` | 실행 진입점 (수집 → 엑셀 → PDF) |
| `crawler.py` | 네이버 뉴스 API 수집, 지역·용량·주체·단계 1차 자동 분류 |
| `database.py` | 엑셀 DB 갱신 (사람이 입력한 내용은 보존) |
| `report.py` + `templates/report.html.j2` | 보고서 HTML 작성 → A4 PDF 변환 |
| `config.yaml` | **보고서 문구·지표·ACH 점수**를 고치는 곳 |
| `.github/workflows/daily-report.yml` | GitHub에서 매일 07:00 자동 실행 |
| `run_daily.bat` | 내 PC(윈도우)에서 매일 07:00 실행할 때 사용 |

## 처음 한 번만 설정

### 1. 네이버 검색 API 키 발급 (무료)
[developers.naver.com](https://developers.naver.com) → Application → 애플리케이션 등록 → 사용 API에서 **검색** 선택 → Client ID와 Client Secret 확인

### 2. 내 PC에서 실행해 보기
```bash
pip install -r requirements.txt
python -m playwright install chromium
copy .env.example .env        # 맥은 cp. 그다음 .env 에 키 입력
python main.py --sample       # API 없이 시험 (보고서 모양 확인용)
python main.py                # 실제 수집까지
```

### 3. 매일 07:00 자동 실행: 둘 중 하나 선택

**A. GitHub Actions (추천: PC가 꺼져 있어도 돌아감)**
1. 이 폴더를 GitHub 저장소로 올립니다. 공개 저장소여야 지원서 링크를 누구나 볼 수 있습니다.
2. 저장소 Settings → Secrets and variables → Actions → New repository secret
   - `NAVER_ID`, `NAVER_SECRET` 두 개를 등록
3. Actions 탭 → "매일 데이터센터 보고서 갱신" → **Run workflow**로 한 번 시험
4. 이후 매일 07:00(KST)쯤 자동 실행되고, 결과가 저장소에 커밋됩니다.

**B. 내 PC 작업 스케줄러 (윈도우)**
`run_daily.bat` 맨 위 설명대로 `schtasks` 명령을 한 번 실행합니다. PC가 켜져 있어야 돌아갑니다.

> 두 가지를 동시에 쓰면 엑셀 파일이 서로 충돌하니 하나만 쓰세요.

## 매일 사람이 할 일 (5분)
1. `data/dc_db.xlsx` → **신규후보** 시트에서 새 기사를 확인합니다.
2. 실제 사업이면 **사례DB** 시트에 한 줄을 추가합니다. 보고서 표에 띄우려면 `보고서표시`에 `Y`를 넣습니다.
3. **기사_누적** 시트의 `검수` 열에 O(채택) / X(무관) / 중복 중 하나를 적습니다. 다음 실행에도 유지됩니다.
4. 결론에 영향을 주는 사례면 `config.yaml`의 ACH 근거와 점수를 고칩니다.

> GitHub Actions를 쓴다면, 엑셀을 고치기 전에 `git pull`로 최신본을 받고 수정 후 `git push` 하세요.

## 무엇이 자동이고 무엇이 수동인가
| 자동 갱신 | 수동 관리 (`config.yaml`·사례DB) |
|---|---|
| 기사 누적 건수, 신규후보, 권역×단계 집계 | 정부·국회 자료 지표 (53.4%, 3.0% 등) |
| '최대 단일 프로젝트' 지표 (사례DB 최대 MW) | ACH 근거 문장과 점수 → 생존·기각은 자동 계산 |
| 사례 DB 건수, 갱신 시각, 검수 대기 건수 | 요약·시사점 문장 |

정부 지표는 보도자료로 나오므로 자동 수집하지 않습니다. 새 자료가 나오면 `config.yaml`의 숫자와 기준 시점을 바꾸세요.

## 보고서 모양 고치기
- 문구·숫자: `config.yaml`
- 서체·여백·표 모양: `templates/report.html.j2` 맨 위 `<style>`
  - 서체 순서: Times New Roman(영문·숫자) → 바탕(한글). 윈도우에는 바탕체가 기본으로 있고, GitHub Actions에서는 Noto Serif CJK(명조 계열)로 대체됩니다.
- 수집 없이 보고서만 다시 만들기: `python main.py --no-crawl`
