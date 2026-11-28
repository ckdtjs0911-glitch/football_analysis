# 축구 분석 프로젝트 — 작업 규칙

- 데이터 출처: FotMob 공개 API (사용자 FotMob 계정에서 팔로우하는 8개 리그, `football/fotmob.py` 의 `LEAGUES`).
- 갱신: `python -m football.report && python -m football.site` → `reports/*.md`, `site/*.html`.
- 모든 결과물은 `site/` 정적 HTML 사이트로 제공. BePro 분석은 `site/bepro/` 에 **별도** 구성.
- **키워드 "비프로 확인"**: `bepro/` 폴더 자료(시트 내보내기, 메모 캡처/텍스트)와
  `https://analytics.bepro.ai/analyze/238297/sheets/290583` 작업 내용을 바탕으로 취약점 분석을
  `bepro/BEPRO_REPORT.md` 에 정리 → `python -m football.site` 로 사이트 반영 후 요약을 보여줄 것.
  (BePro는 로그인 필요 — 클라우드 세션에서는 직접 접근 불가, 내보낸 자료 필요)
