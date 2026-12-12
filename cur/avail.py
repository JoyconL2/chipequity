"""Who's available tonight, for the game picks (adds D["cur"]["avail"] to site/data.json).
For each team in the season being played: its regulars so far (3+ games and 8+ minutes a game for that team), each
with his minutes a game and his value = prior 3-year CEPM (ending last season; -1 without one) minus replacement (-2),
and "sbar" = the team's average availability index over its games so far. The index for a game is
sum over the regulars who play of min(mpg, 40) / 48 x value, with regulars as of before that game.
On the site a game's margin gets + 0.24 x (home index tonight - home sbar) - 0.24 x (away index - away sbar), where
tonight's index leaves out regulars ESPN lists as out (or who have left the team).
Tested on 1997-98 to 2025-26, each season held out (gtest): game picks 67.70% -> 68.06%, log loss 0.5982 -> 0.5950,
better in 20 of 29 seasons. 0.24 is the all-season fit alongside the back-to-back and altitude terms (site/template.html, GSCHED)."""
import json, collections
import pandas as pd
D = json.load(open("../site/data.json")); C = D.get("cur") or {}
if not C.get("in_progress"):
    C["avail"] = None; json.dump(D, open("../site/data.json", "w"), separators=(",", ":"), allow_nan=False); raise SystemExit("not in progress: no availability")
CUR, LAST = C["season"], C["prior"]; REPL = -2.0
NAME = {int(i): n for i, n in zip(D["ids"], D["names"])}         # names too: this season's rookies have no prior record on the site's roster
cep = pd.read_csv("../cepm/cepm3_rs.csv"); cep = cep[cep.window_end == LAST].set_index("player").rapm.to_dict()
val = lambda p: (cep.get(p, -1.0)) - REPL
st = pd.read_csv(f"../stints/stints_{CUR}_rs.csv", dtype={"home_players": str, "away_players": str})
st["dur"] = st.start_sec - st.end_sec
mins = collections.defaultdict(float)
for gid, ht, at, hp, ap, du in zip(st.game_id, st.home_team, st.away_team, st.home_players, st.away_players, st.dur):
    for p in str(hp).split("-"): mins[(gid, ht, int(p))] += du / 60
    for p in str(ap).split("-"): mins[(gid, at, int(p))] += du / 60
games = st.groupby("game_id").agg(date=("game_date", "first"), home=("home_team", "first"), away=("away_team", "first")).reset_index().sort_values(["date", "game_id"])
played = collections.defaultdict(dict)
for (gid, t, p), m in mins.items(): played[(gid, t)][p] = m
seen = collections.defaultdict(lambda: collections.defaultdict(lambda: [0, 0.0])); hist = collections.defaultdict(list)
for g in games.itertuples():
    for t in (g.home, g.away):
        regs = {p: v[1] / v[0] for p, v in seen[t].items() if v[0] >= 3}
        pres = played[(g.game_id, t)]
        hist[t].append(sum(min(m, 40) / 48 * val(p) for p, m in regs.items() if p in pres and m >= 8) if regs else 0.0)
    for t in (g.home, g.away):
        for p, m in played[(g.game_id, t)].items(): e = seen[t][p]; e[0] += 1; e[1] += m
T = D["T"]; si = D["seasons"].index(CUR)
ab = {int(D["teamIds"][a]): D["abbrs"][a] for a, s_, t_ in zip(T["a"], T["s"], T["t"]) if s_ == si and t_ == 0}   # this season's names
out = {}
for t, H in hist.items():
    regs = {p: v[1] / v[0] for p, v in seen[t].items() if v[0] >= 3 and v[1] / v[0] >= 8}
    a = ab.get(int(t))
    if a: out[a] = {"sbar": round(sum(H) / len(H), 3), "p": [[int(p), round(m, 1), round(val(p), 2), NAME.get(int(p), "")] for p, m in sorted(regs.items(), key=lambda x: -x[1])]}
C["avail"] = {"beta": 0.24, "teams": out}
json.dump(D, open("../site/data.json", "w"), separators=(",", ":"), allow_nan=False)
print("avail:", len(out), "teams;", sum(len(v["p"]) for v in out.values()), "regulars")
