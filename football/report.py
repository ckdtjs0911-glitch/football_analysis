"""리그별 마크다운 리포트 + 차트 생성.

실행: python -m football.report
"""
from __future__ import annotations

import datetime as dt
import re
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

from . import analysis as A  # noqa: E402
from . import fotmob  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "reports"
CHARTS = OUT / "charts"


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def md_table(df: pd.DataFrame, floatfmt: str = ".2f") -> str:
    if df.empty:
        return "_데이터 없음_\n"
    cols = list(df.columns)
    lines = ["| " + " | ".join(map(str, cols)) + " |", "|" + "---|" * len(cols)]
    for _, r in df.iterrows():
        cells = ["-" if pd.isna(v) else format(v, floatfmt) if isinstance(v, float) else str(v)
                 for v in r]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"


def xg_chart(ts: pd.DataFrame, name: str) -> str | None:
    need = {"expected_goals_team", "expected_goals_conceded_team"}
    if ts.empty or not need <= set(ts):
        return None
    d = ts.dropna(subset=list(need))
    fig, ax = plt.subplots(figsize=(8, 6), dpi=110)
    ax.scatter(d.expected_goals_team, d.expected_goals_conceded_team, s=50, color="#2a6fdb")
    for _, r in d.iterrows():
        ax.annotate(r.team, (r.expected_goals_team, r.expected_goals_conceded_team),
                    fontsize=7, xytext=(4, 3), textcoords="offset points")
    ax.axvline(d.expected_goals_team.mean(), color="#999", lw=0.8, ls="--")
    ax.axhline(d.expected_goals_conceded_team.mean(), color="#999", lw=0.8, ls="--")
    ax.invert_yaxis()
    ax.set_xlabel("xG for (season total)  → better attack")
    ax.set_ylabel("xG against (season total)  ↑ better defence")
    ax.set_title(f"{name}: attack vs defence (xG)")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    CHARTS.mkdir(parents=True, exist_ok=True)
    path = CHARTS / f"{slug(name)}_xg.png"
    fig.savefig(path)
    plt.close(fig)
    return f"charts/{path.name}"


def league_report(lid: int, name: str, kor_players: list) -> tuple[str, str]:
    lg = fotmob.league(lid)
    season = lg["details"].get("selectedSeason", "")
    st = A.standings(lg)
    ms_all = A.matches(lg, with_previous=True)  # 예측 모델 학습용
    ms = ms_all[ms_all.season == "cur"] if not ms_all.empty else ms_all
    fm = A.form(ms) if not ms.empty else {}
    ts = A.team_stats(lg)
    ps = A.player_stats(lg)
    weak, strong = A.weaknesses(ts), A.strengths(ts)

    md = [f"# {name} ({season})\n", f"_FotMob 공개 데이터 · 생성 {dt.date.today()}_\n"]

    # 1. 순위 + 폼
    md.append("## 1. 순위 · 최근 폼\n")
    if not st.empty:
        t = st.copy()
        t["Form"] = t.team.map(fm).fillna("")
        cols = ["pos", "team", "P", "W", "D", "L", "GF", "GA", "GD", "Pts", "Form"]
        for g, gdf in t.groupby("group", sort=False):
            if g:
                md.append(f"**{g}**\n")
            md.append(md_table(gdf[cols].head(24)))
    else:
        md.append("_아직 순위표 없음 (시즌 시작 전 또는 토너먼트 단계)_\n")

    # 2. 팀 약점/강점
    md.append("## 2. 팀별 약점 · 강점 (리그 내 백분위)\n")
    md.append("하위 25% 지표 = 약점, 상위 20% 지표 = 강점.\n")
    chart = xg_chart(ts, name)
    if chart:
        md.append(f"![xG]({chart})\n")
    order = list(dict.fromkeys(list(st.team) + list(weak)))
    for team in order:
        if team not in weak and team not in strong:
            continue
        w = ", ".join(weak.get(team, [])) or "뚜렷한 약점 없음"
        s = ", ".join(strong.get(team, [])[:5]) or "-"
        md.append(f"- **{team}** — 약점: {w} / 강점: {s}")
    if not weak:
        md.append("_팀 통계 미제공_")
    md.append("")

    # 3. 선수 비교
    md.append("## 3. 선수 비교 · 스카우팅\n")
    if not ps.empty:
        if "expected_goals" in ps:
            top = ps.sort_values("expected_goals", ascending=False).head(10)
            md.append("**xG 상위 (득점 기대치)**\n")
            md.append(md_table(top[["player", "team", "apps", "goals", "expected_goals", "g_minus_xg"]]
                               .rename(columns={"expected_goals": "xG", "g_minus_xg": "G-xG"})))
            fin = ps[ps.expected_goals.fillna(0) >= 3].sort_values("g_minus_xg")
            md.append("**결정력 과대/과소 (G-xG, xG≥3)** — 과대: 하락 가능성, 과소: 반등 후보\n")
            md.append(md_table(pd.concat([fin.tail(5).iloc[::-1], fin.head(5)])[
                ["player", "team", "goals", "expected_goals", "g_minus_xg"]]
                .rename(columns={"expected_goals": "xG", "g_minus_xg": "G-xG"})))
        key = "_expected_goals_and_expected_assists_per_90"
        if key in ps:
            top = ps[ps.mins.fillna(0) >= 900].sort_values(key, ascending=False).head(10)
            md.append("**90분당 xG+xA (900분 이상)**\n")
            md.append(md_table(top[["player", "team", "mins", key]].rename(columns={key: "xG+xA/90"})))
        if "rating" in ps:
            md.append("**FotMob 평점 상위**\n")
            md.append(md_table(ps.sort_values("rating", ascending=False).head(10)[
                ["player", "team", "apps", "rating"]]))
        if "defensive_contributions" in ps:
            md.append("**수비 기여 상위**\n")
            md.append(md_table(ps.sort_values("defensive_contributions", ascending=False).head(10)[
                ["player", "team", "apps", "defensive_contributions"]]))
    else:
        md.append("_선수 통계 미제공_\n")

    # 유럽 리그 한국 선수 (대표팀 해외파) — 스쿼드 국적 기준
    if lid in (47, 48, 54, 146) and not st.empty:
        idx = ps.set_index("player_id") if not ps.empty else pd.DataFrame()
        for k in fotmob.squad_by_nationality(st.team_id.unique()):
            r = idx.loc[k["player_id"]] if k["player_id"] in idx.index else {}
            g = (lambda c, d=None: r.get(c, d) if len(r) and pd.notna(r.get(c, d)) else d)
            kor_players.append(dict(league=name, player=k["player"], team=k["team"], pos=k["pos"],
                                    mins=g("mins", 0), goals=g("goals", 0),
                                    assists=g("goal_assist", 0), xG=g("expected_goals"),
                                    xA=g("expected_assists"), rating=g("rating", k["rating"]),
                                    상태=k["injured"]))

    # 4. 예측
    md.append("## 4. 경기 결과 예측 (포아송 모델)\n")
    md.append("홈/원정 공격·수비 강도를 직전 시즌 + 이번 시즌 결과로 추정 (반감기 180일 시간 가중, 리그 평균 쪽 축소).\n")
    model = A.poisson_model(ms_all) if not ms_all.empty else None
    bt = A.backtest(ms_all) if not ms_all.empty else None
    if bt:
        better = "기준선보다 나음" if bt["brier"] < bt["baseline"] else "기준선보다 나쁨 — 참고용"
        md.append(f"**백테스트** (이번 시즌 {bt['n']}경기, 경기 직전 데이터로만 예측): 적중률 {bt['accuracy']:.0%}, "
                  f"Brier {bt['brier']:.3f} vs 기준선(리그 홈/무/원정 비율) {bt['baseline']:.3f} → {better}\n")
    upcoming = ms[~ms.finished].head(10) if not ms.empty else ms
    rows = []
    for _, m in upcoming.iterrows():
        p = A.predict(model, m.home, m.away)
        if p:
            rows.append(dict(date=m.time.strftime("%m-%d") if pd.notna(m.time) else "",
                             match=f"{m.home} vs {m.away}", 홈승=f"{p['home']:.0%}",
                             무=f"{p['draw']:.0%}", 원정승=f"{p['away']:.0%}",
                             xG=f"{p['xg_home']:.1f}-{p['xg_away']:.1f}", 최빈스코어=p["score"]))
    md.append(md_table(pd.DataFrame(rows)) if rows else "_예측 가능한 예정 경기 없음_\n")

    path = OUT / f"{slug(name)}.md"
    path.write_text("\n".join(md), encoding="utf-8")

    # 요약 라인
    leader = st.iloc[0].team if not st.empty else "-"
    summary = f"| [{name}]({path.name}) | {season} | {leader} | {len(ms[ms.finished]) if not ms.empty else 0} |"
    return path.name, summary


def main():
    OUT.mkdir(exist_ok=True)
    kor, lines = [], []
    for lid, name in fotmob.LEAGUES.items():
        try:
            _, s = league_report(lid, name, kor)
            lines.append(s)
            print("ok", name)
        except Exception as e:  # 한 리그 실패해도 계속
            print("fail", name, e)
            lines.append(f"| {name} | 오류: {e} | | |")

    md = ["# 축구 분석 요약\n", f"_생성 {dt.date.today()} · 출처: FotMob (계정 팔로우 리그)_\n",
          "| 리그 | 시즌 | 1위 | 종료 경기 |", "|---|---|---|---|", *lines, ""]
    md.append("## 해외 리그 한국 선수 (대표팀 관점)\n")
    if kor:
        df = pd.DataFrame(kor).drop_duplicates(["player", "league"])
        md.append(md_table(df.sort_values("mins", ascending=False)))
    else:
        md.append("_해당 없음_\n")
    md.append("\n## BePro\n\nBePro 작업물·메모는 `bepro/` 폴더 참고. 'BePro 확인' 요청 시 `bepro/BEPRO_REPORT.md` 로 정리.\n")
    (OUT / "README.md").write_text("\n".join(md), encoding="utf-8")

    # 결과물은 항상 HTML 사이트로 생성
    from . import site
    site.build()


if __name__ == "__main__":
    main()
