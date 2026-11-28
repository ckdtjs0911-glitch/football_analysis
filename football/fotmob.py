"""FotMob 공개 데이터 수집 (사용자 FotMob 계정에서 팔로우 중인 리그 기준)."""
from __future__ import annotations

import gzip
import json
import time
import urllib.parse
import urllib.request
from pathlib import Path

UA = "Mozilla/5.0 (football-analysis)"
CACHE = Path(__file__).resolve().parent.parent / "data" / "cache"

# FotMob 계정에서 팔로우 중인 리그 (스크린샷 기준)
LEAGUES = {
    9080: "K League 1",
    9116: "K League 2",
    525: "AFC Champions League Elite",
    9469: "AFC Champions League Two",
    47: "Premier League",
    48: "Championship",
    54: "Bundesliga",
    146: "2. Bundesliga",
}

TEAM_STATS = [
    "goals_team_match", "goals_conceded_team_match", "expected_goals_team",
    "expected_goals_conceded_team", "_xg_diff_team", "possession_percentage_team",
    "big_chance_team", "big_chance_missed_team", "accurate_pass_team",
    "_set_piece_goals_team", "_set_piece_goals_conceded_team", "interception_team",
    "total_tackle_team", "poss_won_att_3rd_team", "clean_sheet_team",
    "penalty_conceded_team", "touches_in_opp_box_team", "rating_team",
]
PLAYER_STATS = [
    "goals", "expected_goals", "goal_assist", "expected_assists",
    "_expected_goals_and_expected_assists_per_90", "rating", "big_chance_created",
    "defensive_contributions", "big_chance_missed",
]


def _get(url: str, cache_name: str, max_age: float = 6 * 3600):
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / cache_name
    if path.exists() and time.time() - path.stat().st_mtime < max_age:
        return json.loads(path.read_text(encoding="utf-8"))
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "gzip"})
    with urllib.request.urlopen(req, timeout=30) as r:
        raw = r.read()
        if raw[:2] == b"\x1f\x8b":
            raw = gzip.decompress(raw)
    data = json.loads(raw)
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return data


def league(league_id: int) -> dict:
    return _get(f"https://www.fotmob.com/api/data/leagues?id={league_id}", f"league_{league_id}.json")


def team(team_id: int) -> dict:
    return _get(f"https://www.fotmob.com/api/data/teams?id={team_id}", f"team_{team_id}.json",
                max_age=24 * 3600)


def squad_by_nationality(team_ids, ccode: str = "KOR") -> list[dict]:
    """팀 스쿼드에서 특정 국적 선수 추출 (리그 통계의 국적 코드가 비어 있는 경우 보완)."""
    out = []
    for tid in team_ids:
        try:
            t = team(int(tid))
        except Exception:
            continue
        for grp in (t.get("squad") or {}).get("squad", []) or []:
            if grp.get("title") == "coach":
                continue
            for m in grp.get("members", []):
                if m.get("ccode") == ccode:
                    out.append(dict(player_id=m["id"], player=m["name"], team=t["details"]["name"],
                                    pos=grp.get("title"), goals=m.get("goals"),
                                    assists=m.get("assists"), rating=m.get("rating"),
                                    injured="부상" if m.get("injured") else ""))
    return out


def previous_season(lg: dict) -> dict | None:
    """직전 시즌 데이터 (예측 모델 학습용)."""
    seasons = lg.get("allAvailableSeasons") or []
    cur = lg["details"].get("selectedSeason")
    if cur not in seasons or seasons.index(cur) + 1 >= len(seasons):
        return None
    prev = seasons[seasons.index(cur) + 1]
    lid = lg["details"]["id"]
    q = urllib.parse.quote(prev, safe="")
    try:
        return _get(f"https://www.fotmob.com/api/data/leagues?id={lid}&season={q}",
                    f"league_{lid}_{prev.replace('/', '-')}.json", max_age=7 * 86400)
    except Exception:
        return None


def stat_list(url: str) -> list[dict]:
    name = url.split("/stats/")[-1].replace("/", "_")
    try:
        d = _get(url, f"stat_{name}")
    except Exception:
        return []
    lists = d.get("TopLists") or []
    return lists[0]["StatList"] if lists else []


def stat_urls(lg: dict, kind: str) -> dict[str, str]:
    """kind = 'teams' | 'players' -> {stat_name: fetchAllUrl}"""
    out = {}
    for s in (lg.get("stats") or {}).get(kind, []) or []:
        if s.get("fetchAllUrl"):
            out[s["name"]] = s["fetchAllUrl"]
    return out
