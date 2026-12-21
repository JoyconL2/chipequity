"""This season's finished games and who played, for the game-pick record (update/model_stats.py).

Writes <out>/games_<season>.csv   (game_id, season, date, tip_utc, home, away, home_pts, away_pts, neutral)
   and <out>/minutes_<season>.csv (game_id, team, nba_id, min)
from the files the daily update already downloads: games.csv and box/<gid>.json (update/fetch_season.py) and the
season's stints (stintbuild/build_live_json.py). Regular season only; minutes are the player's time on the floor.

usage: python update/save_games.py <season work dir> <season> <stints csv> <out dir>"""
import json, os, sys
import pandas as pd

wd, season, stints_csv, out = sys.argv[1:5]
G = pd.read_csv(os.path.join(wd, "games.csv"), dtype={"gid": str})
G = G[(G.stype == "rs") & ((G.hp > 0) | (G.ap > 0))]
rows = []
for g in G.itertuples():
    tip, neutral = "", 0
    p = os.path.join(wd, "box", f"{g.gid}.json")
    if os.path.exists(p):
        try:
            B = json.load(open(p)).get("game", {})
            tip = B.get("gameTimeUTC") or ""
            neutral = int(bool(B.get("isNeutral", False)))
        except (ValueError, OSError):
            pass
    rows.append(dict(game_id=g.gid, season=season, date=g.date, tip_utc=tip or f"{g.date}T23:00:00Z", home=g.home_ab, away=g.away_ab,
                     home_pts=int(g.hp), away_pts=int(g.ap), neutral=neutral))
games = pd.DataFrame(rows)
ab = {}
for g in G.itertuples(): ab[(g.gid, int(g.home))] = g.home_ab; ab[(g.gid, int(g.away))] = g.away_ab

S = pd.read_csv(stints_csv, dtype={"game_id": str})
S["game_id"] = S.game_id.str.zfill(10); S["sec"] = (S.start_sec - S.end_sec).abs()
acc = {}
for r in S.itertuples():
    for team, players in ((r.home_team, r.home_players), (r.away_team, r.away_players)):
        t = ab.get((r.game_id, int(team)))
        if t is None: continue
        for q in str(players).split("-"):
            k = (r.game_id, t, int(q)); acc[k] = acc.get(k, 0.0) + r.sec
mins = pd.DataFrame([(g, t, p, round(s / 60, 2)) for (g, t, p), s in acc.items()], columns=["game_id", "team", "nba_id", "min"])
games = games[games.game_id.isin(set(mins.game_id))]      # a game whose play-by-play couldn't be read has no minutes: leave it out
os.makedirs(out, exist_ok=True)
games.sort_values(["date", "game_id"]).to_csv(os.path.join(out, f"games_{season}.csv"), index=False)
mins.sort_values(["game_id", "team", "nba_id"]).to_csv(os.path.join(out, f"minutes_{season}.csv"), index=False)
print(f"saved {len(games)} games, {len(mins)} player-games")
