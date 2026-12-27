"""Team net rating and SRS with garbage time filtered out (the same Cleaning-the-Glass rule the player ratings use), regular
season. Per game, each team's margin per 100 possessions over the non-garbage stints; net = its season total, and SRS solves
margin = rating(team) - rating(opponent) by least squares (league mean 0, no home-court term), so SRS = net adjusted for
schedule. Offensive and defensive SRS come from the same games: a team's points per 100 = league average + its offense - the
opponent's defense (least squares, both average 0, + = good); the small gap to SRS is split evenly so the two add up to it.
Writes team_srs.csv: season, team (NBA team id), gp, net_f, srs_f, osrs_f, dsrs_f (points per 100 possessions)."""
import os, sys, numpy as np, pandas as pd
sys.argv = ["x"]; src = open("../rapm_engine.py").read(); exec(src[:src.index("def main(")])
df = pd.read_pickle(os.environ.get("STINTS_PKL", "../rapm_out/stints_all.pkl")); df = df[df.season_type == "rs"].copy(); df = df[~garbage_time(df)]
rows = []
for season, d in df.groupby("season"):
    g = d.groupby(["game_id", "home_team", "away_team"])[["home_pts", "away_pts", "home_poss", "away_poss"]].sum().reset_index()
    g = g[(g.home_poss + g.away_poss) > 0]
    pos = (g.home_poss + g.away_poss) / 2; mg = 100 * (g.home_pts - g.away_pts) / pos
    teams = sorted(set(g.home_team) | set(g.away_team)); ix = {t: i for i, t in enumerate(teams)}
    X = np.zeros((len(g) + 1, len(teams))); X[np.arange(len(g)), g.home_team.map(ix).values] = 1; X[np.arange(len(g)), g.away_team.map(ix).values] = -1
    X[-1] = 1; y = np.append(mg.values, 0.0)                        # last row: ratings average zero
    w = np.append(pos.values, pos.sum()); r = np.linalg.lstsq(X * np.sqrt(w)[:, None], y * np.sqrt(w), rcond=None)[0]
    n = len(teams); hi, ai = g.home_team.map(ix).values, g.away_team.map(ix).values; q = np.arange(len(g)); A = np.zeros((2 * len(g) + 2, 2 * n + 1)); A[:-2, -1] = 1
    A[q, hi] = 1; A[q, n + ai] = -1; A[len(g) + q, ai] = 1; A[len(g) + q, n + hi] = -1; A[-2, :n] = 1; A[-1, n:2 * n] = 1
    hp, ap = g.home_poss.clip(lower=1).values, g.away_poss.clip(lower=1).values; yo = np.r_[100 * g.home_pts / hp, 100 * g.away_pts / ap, 0, 0]; wo = np.sqrt(np.r_[hp, ap, pos.sum(), pos.sum()])
    od = np.linalg.lstsq(A * wo[:, None], yo * wo, rcond=None)[0]; gap = (r - od[:n] - od[n:2 * n]) / 2; ofs, dfs = od[:n] + gap, od[n:2 * n] + gap
    for t in teams:
        h = g[g.home_team == t]; a = g[g.away_team == t]
        pf = h.home_pts.sum() + a.away_pts.sum(); pa = h.away_pts.sum() + a.home_pts.sum()
        po = h.home_poss.sum() + a.away_poss.sum(); pd_ = h.away_poss.sum() + a.home_poss.sum()
        rows.append(dict(season=season, team=int(t), gp=len(h) + len(a), net_f=round(100 * pf / po - 100 * pa / pd_, 3), srs_f=round(r[ix[t]], 3), osrs_f=round(ofs[ix[t]], 3), dsrs_f=round(dfs[ix[t]], 3)))
    print(f"  largest gap {np.abs(gap).max() * 2:.2f}")
    print(season, len(teams), flush=True)
pd.DataFrame(rows, columns=["season", "team", "gp", "net_f", "srs_f", "osrs_f", "dsrs_f"]).to_csv("team_srs.csv", index=False); print(len(rows))
