"""(1.2 test, steadier ratings; needs stints/ and box priors for each season, e.g. cepm/prior_w1.csv built with ONLY_END) Per season and checkpoint: fit the single-season regression on the first N games with the lambda picked by
cross-validation (as before 1.3) or fixed, then (a) predict every later stint's margin and (b) pick the next 150 games
(players + home court only; no in-game score effects). Box priors for that season."""
import sys, numpy as np, pandas as pd
import os; ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT); import rapm_engine as E
SEA = sys.argv[1]; CHECK = [150, 360, 700]; NEXT = 150; FIX = [1000, 2000]
df = E.load([f"{ROOT}/stints/stints_{SEA}_rs.csv"]); df = E.mark_starters_and_fatigue(df); df = E.back_to_back(df)
full = df.copy(); df = df[~E.garbage_time(df)].copy(); df["era"], _ = E.era_scale(df)
pr = pd.read_csv(os.environ.get("PRIORS", f"{ROOT}/cepm/prior_w1.csv")); pr = pr[pr.window_end == SEA]
games = list(full.drop_duplicates("game_id").sort_values(["game_date", "game_id"]).game_id)
fin = full.groupby("game_id").agg(h=("home_pts", "sum"), a=("away_pts", "sum")); res = (fin.h - fin.a)
y = lambda x: ((x.home_pts - x.away_pts) / x.poss * 100 * x.era).values
for n in CHECK:
    tr = df[df.game_id.isin(games[:n])].copy(); rest = df[df.game_id.isin(games[n:])].copy(); nx = df[df.game_id.isin(games[n:n + NEXT])].copy()
    g1 = tr.drop_duplicates("game_id"); most = pd.concat([g1.home_team, g1.away_team]).value_counts().max()
    mp = int(min(1000, max(50, round(50 * 0.67 * most)))); idx, _ = E.player_index(tr, mp); N = len(idx) + 1
    pv = pr.set_index("player").reindex([int(p) for p in idx]); cov = pv.prior_o.notna().mean(); pv = pv.fillna(0)
    prior = np.r_[pv.prior_o.values + pv.prior_d.values, -2.0, np.zeros(len(E.COVS))]
    build = lambda a, b: (E.design_net(a, idx), y(a), a.poss.values, N, E.design_net(b, idx), y(b), b.poss.values)
    cvl, _ = E.cv_lambda(tr, build, [250, 500, 1000, 2000, 4000, 8000, 16000], None, prior=prior)
    Xtr, Xr, Xn = E.design_net(tr, idx), E.design_net(rest, idx), E.design_net(nx, idx)
    keep = np.ones(Xn.shape[1]); keep[N + 2:] = 0                       # players + replacement + home court
    out = [SEA, n, round(cov, 2), cvl]
    for lam in [cvl] + FIX:
        b = E.ridge(Xtr, y(tr), tr.poss.values, lam, N, prior=prior)
        err = float(np.sum(rest.poss.values * (y(rest) - Xr @ b) ** 2) / rest.poss.sum())
        nx["pm"] = Xn @ (b * keep) * nx.poss.values / 100; pm = nx.groupby("game_id").pm.sum(); r = res.reindex(pm.index)
        out += [round(err, 2), int(((pm > 0) == (r > 0)).sum())]
    print(*out, flush=True)
