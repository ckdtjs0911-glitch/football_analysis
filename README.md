# 축구 분석

FotMob 계정에서 팔로우 중인 리그(K리그1·2, AFC 챔피언스리그 엘리트·투, 프리미어리그, 챔피언십, 분데스리가, 2. 분데스리가)를 분석하는 정적 사이트입니다.

- **순위·최근 폼**
- **팀별 약점·강점**: 리그 내 백분위 기준이며 xG 공수 산점도 포함
- **선수 비교·스카우팅**: xG, 결정력(G-xG), 90분당 xG+xA, 평점, 수비 기여
- **해외파 한국 선수**: 대표팀 관점
- **경기 결과 예측**: 시간 가중 포아송 모델이며 백테스트와 기준선 비교 포함
- **BePro 분석**: `site/bepro/`에 별도로 구성

```bash
pip install -r requirements.txt
python -m football.report   # 데이터 수집 + reports/*.md
python -m football.site     # site/*.html 생성
```

`site/index.html`을 브라우저로 열면 됩니다.
