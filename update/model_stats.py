"""dist/model_stats.json: the game-pick model's net error this season, the benchmark's ranked test applied to the picks.

Each game is replayed with the current model using only what was known before it (last season's 3-year ratings, each
team's results before that day, the players who dressed). A team's rating is the average of its pre-game ratings over
its games; net error = RMSE against its opponent-adjusted margin (least squares with home court, as in SRS), both
centered on the league average. Also the average miss on each game's final margin."""
import json, math, sys, numpy as np, pandas as pd
dist, games_csv, minutes_csv = sys.argv[1], sys.argv[2], sys.argv[3]
h = open(f"{dist}/index.html").read(); i = h.index("const DATA = JSON.parse(") + len("const DATA = JSON.parse(")
x, _ = json.JSONDecoder().raw_decode(h, i); D = json.loads(x); C = D["cur"]; prm = C["params"]; season = C["season"]
rec = {int(r[0]): r for r in C["players"]}
g = pd.read_csv(games_csv, dtype={"game_id": str}); g = g[(g.season == season) & g.home_pts.notna()].sort_values("tip_utc")
m = pd.read_csv(minutes_csv, dtype={"game_id": str}); m = m[m["min"] > 0]; mg = dict(tuple(m.groupby("game_id")))
def allocate(mp):
    a = np.array(mp, float); MAX = prm.get("max_min", 40)
    for _ in range(20):
        free = a < MAX - 1e-9; fs = a[free].sum(); cap = a[~free].sum()
        if fs <= 0: break
        a[free] *= (240 - cap) / fs
        if (a <= MAX + 1e-9).all(): break
        a = np.minimum(a, MAX)
    return a
known = lambda r: r is not None and r[2] is not None and r[3] is not None and r[4] >= 5
def preseason(ids):
    rs = [rec.get(p) for p in ids]; mm = allocate([r[3] if known(r) else prm["unknown_mpg"] for r in rs])
    X = sum(mm[j] / 48 * r[2] for j, r in enumerate(rs) if known(r)); U = sum(mm[j] / 48 for j, r in enumerate(rs) if not known(r))
    return prm["a"] + prm["b"] * X + prm["c"] * U
stage = lambda gp: next((s for s in prm["stages"] if s["lo"] <= gp <= s["hi"]), prm["stages"][-1])
hist, rows, PICKS = {}, [], {}
for d, day in g.groupby("date"):
    for r in day.itertuples():
        if r.game_id not in mg: continue
        mm = mg[r.game_id]; T = {}
        for t in (r.home, r.away):
            hs = hist.get(t, []); gp = len(hs); mov = np.mean(hs) if gp else 0
            T[t] = ((gp * mov + prm["k"] * preseason(list(mm[mm.team == t].nba_id))) / (gp + prm["k"]), gp)
        sg_ = stage(min(T[r.home][1], T[r.away][1])); hca = 0 if r.neutral else sg_["hca"]
        PICKS[f"{d}|{r.home}|{r.away}"] = round(0.5 * (1 + math.erf((T[r.home][0] - T[r.away][0] + hca) / sg_["sigma"] / math.sqrt(2))), 3)
        rows.append((r.home, r.away, T[r.home][0], T[r.away][0], T[r.home][0] - T[r.away][0] + hca, r.home_pts - r.away_pts, r.neutral, d))
    for r in day.itertuples():
        hist.setdefault(r.home, []).append(r.home_pts - r.away_pts); hist.setdefault(r.away, []).append(r.away_pts - r.home_pts)
G = pd.DataFrame(rows, columns="home away rh ra pm margin neutral date".split())
# record: the same replay, plus games the league leaves out of the standings (the NBA Cup final), which the site counts.
# Such a game uses each team's players from its last game before it and no home court (neutral site).
EXTRA = [("2026-12-11", "BOS", "SAS", 94, 84, 1)]   # NBA Cup final, Indianapolis
W = int(((G.pm > 0) == (G.margin > 0)).sum()); L = len(G) - W
last_ids = {}
for d0, day in g.groupby("date"):
    for r in day.itertuples():
        if r.game_id in mg:
            for t in (r.home, r.away): last_ids.setdefault(t, []).append((d0, list(mg[r.game_id][mg[r.game_id].team == t].nba_id)))
for d0, hm, aw, hp, ap, neu in EXTRA:
    if d0 > G.date.max(): continue
    T = {}
    for t in (hm, aw):
        ids = [x for dd, x in last_ids.get(t, []) if dd < d0][-1]
        res = [mm_ for dd, mm_ in [(r.date, (r.home_pts - r.away_pts) if r.home == t else (r.away_pts - r.home_pts)) for r in g.itertuples() if t in (r.home, r.away)] if dd < d0]
        gp = len(res); mov = np.mean(res) if gp else 0
        T[t] = (gp * mov + prm["k"] * preseason(ids)) / (gp + prm["k"])
    ok = (T[hm] - T[aw] > 0) == (hp > ap); W += ok; L += (not ok)
    sg_ = stage(25); PICKS[f"{d0}|{hm}|{aw}"] = round(0.5 * (1 + math.erf((T[hm] - T[aw]) / sg_["sigma"] / math.sqrt(2))), 3)
teams = sorted(set(G.home) | set(G.away)); col = {t: i for i, t in enumerate(teams)}
A = np.zeros((len(G), len(teams) + 1)); A[np.arange(len(G)), [col[t] for t in G.home]] = 1; A[np.arange(len(G)), [col[t] for t in G.away]] = -1; A[:, -1] = 1 - G.neutral.values
st = np.linalg.lstsq(A, G.margin.values, rcond=None)[0][:-1]; y = np.array([st[col[t]] - st.mean() for t in teams])
tr = np.array([np.mean(list(G.rh[G.home == t]) + list(G.ra[G.away == t])) for t in teams]); tr -= tr.mean()
out = {"season": season, "games": int(len(G)), "through": str(G.date.max()), "net_error": round(float(np.sqrt(np.mean((tr - y) ** 2))), 2),
       "margin_miss": round(float(np.mean(np.abs(G.margin - G.pm))), 1), "w": int(W), "l": int(L), "picks": PICKS}
json.dump(out, open(f"{dist}/model_stats.json", "w")); print({k: v for k, v in out.items() if k != "picks"}, len(PICKS), "picks")
