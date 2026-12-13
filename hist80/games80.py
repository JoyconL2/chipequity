"""Per-game inputs for gamewowy.py from the NBA.com game logs, 1979-80..1995-96 (RAW80, as build80.py).
Games whose player minutes don't add up to the team's (within 3%) are dropped (838 of 17,302; 285 in 1984-85).
Possessions per team-game = FGA + 0.44 FTA - OREB + TOV; where turnovers or offensive rebounds are missing, the team's
season average (else the league's); 1979-80 and 1980-81 have none, so 104.3 (the 1981-82..1983-84 league pace).
usage: python games80.py -> games80.csv, pgame80.csv.gz, prior80.csv
then:  GAMES=games80.csv PGAME=pgame80.csv.gz PRIOR=prior80.csv TAG=_80 python gamewowy.py 3000 1; mv gp_L3000_W1_80.csv gw80.csv"""
import glob, json, os
import pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); R = os.environ.get("RAW80", os.path.join(H, "raw"))
def rs(f):
    r = json.load(open(f))["resultSets"][0]; return pd.DataFrame(r["rowSet"], columns=r["headers"])
G, M, T = [], [], []
for f in sorted(glob.glob(os.path.join(R, "gamelog_T_*_rs.json"))):
    s = f.split("_")[-2]
    if s >= "1996-97": continue
    t = rs(f); t["poss"] = t.FGA + 0.44 * t.FTA - t.OREB + t.TOV; T.append(t[["GAME_ID", "TEAM_ID", "MIN"]])
    h = t[t.MATCHUP.str.contains(" vs. ")]; a = t[t.MATCHUP.str.contains(" @ ")]; g = h.merge(a, on="GAME_ID", suffixes=("_h", "_a"))
    G.append(pd.DataFrame(dict(game_id=g.GAME_ID, season=s, home=g.TEAM_ID_h, away=g.TEAM_ID_a, hp=g.PTS_h, ap=g.PTS_a, hposs=g.poss_h, aposs=g.poss_a)))
    p = rs(f.replace("gamelog_T", "gamelog_P")); p = p[p.MIN.fillna(0) > 0]
    M.append(pd.DataFrame(dict(gid=p.GAME_ID, team=p.TEAM_ID, p=p.PLAYER_ID, secs=p.MIN.astype(float) * 60)))
G, M, T = pd.concat(G), pd.concat(M), pd.concat(T)
c = M.groupby(["gid", "team"]).secs.sum().div(60).rename("pm").reset_index().merge(T, left_on=["gid", "team"], right_on=["GAME_ID", "TEAM_ID"])
bad = set(c[~(c.pm / c.MIN).between(0.97, 1.03)].gid); G = G[~G.game_id.isin(bad)]; M = M[M.gid.isin(G.game_id)]
tp = pd.concat([G[["season", "home", "hposs"]].set_axis(["season", "t", "p"], axis=1), G[["season", "away", "aposs"]].set_axis(["season", "t", "p"], axis=1)]).groupby(["season", "t"]).p.mean()
for side, tm in (("hposs", "home"), ("aposs", "away")):
    G[side] = [v if pd.notna(v) else tp.get((s, t_)) for v, s, t_ in zip(G[side], G.season, G[tm])]
lg = pd.concat([G.hposs, G.aposs]).groupby(pd.concat([G.season, G.season])).mean()
for side in ("hposs", "aposs"): G[side] = G[side].fillna(G.season.map(lg))
G.loc[G.season.isin(["1979-80", "1980-81"]), ["hposs", "aposs"]] = 104.3
G.to_csv(os.path.join(H, "games80.csv"), index=False); M.to_csv(os.path.join(H, "pgame80.csv.gz"), index=False)
print(len(G), "games", len(bad), "dropped")
# the prior for gamewowy.py: each player-season's steadied box estimate, as pre97_11.py makes it (60% season, 40% 3-season)
d = json.load(open(os.path.join(H, "pre97_v1.json"))); rs_ = pd.DataFrame(d["rs"], columns=d["cols"]); rs_["y"] = rs_.season.str[:4].astype(int)
V = {(p, y): (b, n) for p, y, b, n in zip(rs_.pid, rs_.y, rs_.before, rs_.poss)}
def w3(p, y):
    xs = [V[(p, t)] for t in (y - 2, y - 1, y) if (p, t) in V]; return sum(a * n for a, n in xs) / sum(n for _, n in xs)
rs_["est"] = [0.6 * b + 0.4 * w3(p, y) for p, y, b in zip(rs_.pid, rs_.y, rs_.before)]
rs_[["pid", "season", "est"]].to_csv(os.path.join(H, "prior80.csv"), index=False)
