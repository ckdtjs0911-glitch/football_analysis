"""순위·폼·팀 약점·선수 비교·경기 예측 분석."""
from __future__ import annotations

import math
from collections import defaultdict

import pandas as pd

from . import fotmob

# 높을수록 나쁜 지표 / 낮을수록 나쁜 지표
WORSE_IF_HIGH = {
    "goals_conceded_team_match": "경기당 실점",
    "expected_goals_conceded_team": "허용 xG(xGA)",
    "_set_piece_goals_conceded_team": "세트피스 실점",
    "penalty_conceded_team": "PK 허용",
    "big_chance_missed_team": "빅찬스 미스",
}
WORSE_IF_LOW = {
    "goals_team_match": "경기당 득점",
    "expected_goals_team": "생성 xG",
    "_xg_diff_team": "xG 득실차",
    "possession_percentage_team": "점유율",
    "big_chance_team": "빅찬스 생성",
    "accurate_pass_team": "패스 성공",
    "interception_team": "인터셉트",
    "total_tackle_team": "태클",
    "poss_won_att_3rd_team": "전방 볼 탈취(압박)",
    "clean_sheet_team": "클린시트",
    "touches_in_opp_box_team": "상대 박스 터치",
    "_set_piece_goals_team": "세트피스 득점",
}


# ---------------------------------------------------------------- 순위/경기
def standings(lg: dict) -> pd.DataFrame:
    rows = []
    for block in lg.get("table") or []:
        data = block.get("data", {})
        groups = []
        if "table" in data:
            groups.append(("", data["table"]))
        for t in data.get("tables") or []:
            groups.append((t.get("leagueName", ""), t.get("table", {})))
        for gname, tbl in groups:
            for r in tbl.get("all", []) or []:
                gf, ga = (r.get("scoresStr") or "0-0").split("-")[:2]
                rows.append(dict(group=gname, pos=r["idx"], team=r["name"], team_id=r["id"],
                                 P=r["played"], W=r["wins"], D=r["draws"], L=r["losses"],
                                 GF=int(gf), GA=int(ga), GD=r["goalConDiff"], Pts=r["pts"]))
    return pd.DataFrame(rows)


def matches(lg: dict, with_previous: bool = False) -> pd.DataFrame:
    """with_previous=True 이면 직전 시즌 경기도 포함 (season='prev')."""
    df = _matches(lg, "cur")
    if with_previous:
        prev = fotmob.previous_season(lg)
        if prev:
            df = pd.concat([_matches(prev, "prev"), df]).sort_values("time")
    return df.reset_index(drop=True)


def _matches(lg: dict, season: str) -> pd.DataFrame:
    rows = []
    for m in (lg.get("fixtures") or {}).get("allMatches", []) or []:
        st = m.get("status", {})
        if st.get("cancelled"):
            continue
        hg = ag = None
        if st.get("finished") and st.get("scoreStr"):
            try:
                hg, ag = [int(x) for x in st["scoreStr"].replace(" ", "").split("-")[:2]]
            except ValueError:
                pass
        rows.append(dict(id=m["id"], time=st.get("utcTime"), round=m.get("round"),
                         home=m["home"]["name"], away=m["away"]["name"],
                         finished=bool(st.get("finished")) and hg is not None, hg=hg, ag=ag,
                         season=season))
    df = pd.DataFrame(rows)
    if not df.empty:
        df["time"] = pd.to_datetime(df["time"], utc=True, errors="coerce")
        df = df.sort_values("time")
    return df


def form(ms: pd.DataFrame, n: int = 5) -> dict[str, str]:
    res = defaultdict(list)
    for _, m in ms[ms.finished].iterrows():
        h, a = ("W", "L") if m.hg > m.ag else (("L", "W") if m.hg < m.ag else ("D", "D"))
        res[m.home].append(h)
        res[m.away].append(a)
    return {t: "".join(v[-n:]) for t, v in res.items()}


# ---------------------------------------------------------------- 팀 약점
def team_stats(lg: dict) -> pd.DataFrame:
    urls = fotmob.stat_urls(lg, "teams")
    frames = []
    for name in fotmob.TEAM_STATS:
        if name not in urls:
            continue
        sl = fotmob.stat_list(urls[name])
        if sl:
            frames.append(pd.DataFrame([{"team": s["ParticipantName"], "team_id": s["TeamId"],
                                         name: s["StatValue"]} for s in sl]).set_index(["team_id"]))
    if not frames:
        return pd.DataFrame()
    df = frames[0]
    for f in frames[1:]:
        df = df.join(f.drop(columns="team"), how="outer")
    return df.reset_index()


def weaknesses(ts: pd.DataFrame, threshold: float = 0.25) -> dict[str, list[str]]:
    """리그 하위 25% 구간 지표를 약점으로 표시."""
    out: dict[str, list[str]] = {}
    if ts.empty:
        return out
    pct = {}
    for col, label in WORSE_IF_HIGH.items():
        if col in ts:
            pct[label] = 1 - ts[col].rank(pct=True)
    for col, label in WORSE_IF_LOW.items():
        if col in ts:
            pct[label] = ts[col].rank(pct=True)
    p = pd.DataFrame(pct)
    p.index = ts["team"]
    for team, row in p.iterrows():
        bad = row[row <= threshold].sort_values()
        out[team] = [f"{k} (하위 {v:.0%})" for k, v in bad.items()]
    return out


def strengths(ts: pd.DataFrame, threshold: float = 0.80) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    if ts.empty:
        return out
    pct = {}
    for col, label in WORSE_IF_HIGH.items():
        if col in ts:
            pct[label] = 1 - ts[col].rank(pct=True) + 1 / len(ts)
    for col, label in WORSE_IF_LOW.items():
        if col in ts:
            pct[label] = ts[col].rank(pct=True)
    p = pd.DataFrame(pct)
    p.index = ts["team"]
    for team, row in p.iterrows():
        out[team] = list(row[row >= threshold].sort_values(ascending=False).index)
    return out


# ---------------------------------------------------------------- 선수
def player_stats(lg: dict) -> pd.DataFrame:
    urls = fotmob.stat_urls(lg, "players")
    frames = []
    for name in fotmob.PLAYER_STATS:
        if name not in urls:
            continue
        sl = fotmob.stat_list(urls[name])
        if sl:
            frames.append(pd.DataFrame([{
                "player_id": s["ParticiantId"], "player": s["ParticipantName"],
                "team": s.get("TeamName", ""), "nat": s.get("ParticipantCountryCode", ""),
                "mins": s.get("MinutesPlayed", 0), "apps": s.get("MatchesPlayed", 0),
                name: s["StatValue"]} for s in sl]).set_index("player_id"))
    if not frames:
        return pd.DataFrame()
    meta = ["player", "team", "nat", "mins", "apps"]
    meta_df = pd.concat([f[meta] for f in frames])
    meta_df = meta_df[~meta_df.index.duplicated(keep="first")]
    df = meta_df.join([f.drop(columns=meta) for f in frames], how="left").reset_index()
    if {"goals", "expected_goals"} <= set(df):
        df["g_minus_xg"] = df["goals"].fillna(0) - df["expected_goals"].fillna(0)
    return df


# ---------------------------------------------------------------- 예측 (포아송)
K = 6          # 리그 평균 쪽 축소 (가상 경기 수)
HALF_LIFE = 180  # 일 (백테스트로 선택)
def poisson_model(ms: pd.DataFrame, asof=None):
    """시간 가중(반감기 HALF_LIFE일) + 리그 평균 축소(K경기분) 포아송 공격/수비 강도."""
    done = ms[ms.finished]
    if asof is not None:
        done = done[done.time < asof]
    if len(done) < 10:
        return None
    ref = asof if asof is not None else done.time.max()
    w = 0.5 ** ((ref - done.time).dt.days.clip(lower=0) / HALF_LIFE)
    home_avg = (done.hg * w).sum() / w.sum()
    away_avg = (done.ag * w).sum() / w.sum()
    s = {}
    for t in set(done.home) | set(done.away):
        hm, am = done.home == t, done.away == t
        wh, wa = w[hm].sum(), w[am].sum()
        s[t] = dict(
            att_h=((done.hg[hm] * w[hm]).sum() + K * home_avg) / ((wh + K) * home_avg),
            def_h=((done.ag[hm] * w[hm]).sum() + K * away_avg) / ((wh + K) * away_avg),
            att_a=((done.ag[am] * w[am]).sum() + K * away_avg) / ((wa + K) * away_avg),
            def_a=((done.hg[am] * w[am]).sum() + K * home_avg) / ((wa + K) * home_avg),
        )
    return dict(s=s, home_avg=home_avg, away_avg=away_avg)


def _pmf(lam: float, n: int) -> float:
    return math.exp(-lam) * lam ** n / math.factorial(n)


def predict(model, home: str, away: str, max_goals: int = 8) -> dict | None:
    if not model:
        return None
    avg = dict(att_h=1, def_h=1, att_a=1, def_a=1)  # 승격팀 등 이력 없는 팀 = 리그 평균
    s = {home: model["s"].get(home, avg), away: model["s"].get(away, avg)}
    lh = s[home]["att_h"] * s[away]["def_a"] * model["home_avg"]
    la = s[away]["att_a"] * s[home]["def_h"] * model["away_avg"]
    pw = pd_ = pl = 0.0
    best, best_p = (0, 0), 0.0
    for i in range(max_goals + 1):
        for j in range(max_goals + 1):
            p = _pmf(lh, i) * _pmf(la, j)
            if i > j:
                pw += p
            elif i == j:
                pd_ += p
            else:
                pl += p
            if p > best_p:
                best, best_p = (i, j), p
    return dict(xg_home=lh, xg_away=la, home=pw, draw=pd_, away=pl, score=f"{best[0]}-{best[1]}")


def backtest(ms: pd.DataFrame) -> dict | None:
    """이번 시즌 종료 경기를 '그 시점까지의 데이터'로만 예측해 적중률·Brier 측정.
    기준선(baseline)은 직전까지의 리그 홈/무/원정 비율."""
    done = ms[ms.finished].reset_index(drop=True)
    cur = done[done.season == "cur"] if "season" in done else done.iloc[len(done) // 2:]
    if len(cur) < 20:
        return None
    hits = n = 0
    brier = base = 0.0
    keys = ("home", "draw", "away")
    for _, m in cur.iterrows():
        p = predict(poisson_model(done, asof=m.time), m.home, m.away)
        past = done[done.time < m.time]
        if not p or len(past) < 30:
            continue
        actual = "home" if m.hg > m.ag else ("away" if m.hg < m.ag else "draw")
        freq = dict(home=(past.hg > past.ag).mean(), draw=(past.hg == past.ag).mean(),
                    away=(past.hg < past.ag).mean())
        hits += max(keys, key=lambda k: p[k]) == actual
        brier += sum((p[k] - (k == actual)) ** 2 for k in keys)
        base += sum((freq[k] - (k == actual)) ** 2 for k in keys)
        n += 1
    return dict(n=n, accuracy=hits / n, brier=brier / n, baseline=base / n) if n else None
