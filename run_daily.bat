@echo off
REM ─────────────────────────────────────────────────────────
REM  내 PC에서 매일 07:00 실행하고 싶을 때 쓰는 파일 (윈도우)
REM  GitHub Actions로 돌린다면 이 파일은 필요 없습니다.
REM
REM  작업 스케줄러 등록 (명령 프롬프트에서 한 번만, 경로는 본인 폴더로):
REM    schtasks /create /tn "DC_Report_Daily" /tr "\"C:\dc_report\run_daily.bat\"" /sc daily /st 07:00
REM  등록 확인:  schtasks /query /tn "DC_Report_Daily"
REM  지금 바로 시험:  schtasks /run /tn "DC_Report_Daily"
REM ─────────────────────────────────────────────────────────
chcp 65001 >nul
cd /d "%~dp0"
if not exist logs mkdir logs
echo ===== %date% %time% ===== >> logs\run.log
python main.py >> logs\run.log 2>&1

REM 결과를 GitHub에도 올리려면 아래 세 줄의 REM 을 지우세요.
REM git add data/dc_db.xlsx output/
REM git commit -m "자동 갱신 %date%"
REM git push
