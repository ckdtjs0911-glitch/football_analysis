# 축구 분석 프로젝트 — 작업 규칙

- 데이터 출처: FotMob 공개 API (사용자 FotMob 계정에서 팔로우하는 8개 리그, `football/fotmob.py` 의 `LEAGUES`).
- 갱신: `python -m football.report` → 데이터 수집 후 `site/*.html` 까지 자동 생성
  (`reports/*.md` 는 중간 산출물, BePro 문서만 고쳤을 때는 `python -m football.site`).
- **모든 결과물은 HTML로 생성한다.** 분석·리포트·요약 등 새 결과물은 `site/` 정적 HTML 페이지로 만들고
  (네비게이션에 추가), 사이트 아티팩트(https://claude.ai/artifact/FHfDupeyFEZTZgUpaFFhFK)에 다시 게시한다.
  채팅 답변은 요약 + 링크로. BePro 분석은 `site/bepro/` 에 **별도** 구성.
- **키워드 "비프로 확인" / "비프로분석"**: `bepro/` 폴더 자료(시트 내보내기, 메모 캡처/텍스트)와
  `https://analytics.bepro.ai/analyze/238297/sheets/290583` 작업 내용을 바탕으로 취약점 분석을
  `bepro/BEPRO_REPORT.md` 에 정리 → `python -m football.site` 로 `site/bepro/index.html` 생성·게시 후 요약을 보여줄 것.
  (BePro는 로그인 필요 — 클라우드 세션에서는 직접 접근 불가, 내보낸 자료 필요)
