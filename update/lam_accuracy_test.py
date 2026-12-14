"""(1.2.3 test; needs stints/ and cepm/prior_w1.csv for the season) Accuracy check: fit the single-season regression on the first N games of a past season, with lambda picked by
cross-validation (as now) or fixed, then predict every later game's stint margins. Lower error is better."""
import sys, numpy as np, pandas as pd
import os; ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT); import rapm_engine as E
SEA = sys.argv[1]; CHECK = [int(x) for x in sys.argv[2].split(",")]; FIXES = [float(x) for x in sys.argv[3].split(",")]
df = E.load([f"{ROOT}/stints/stints_{SEA}_rs.csv"]); df = E.mark_starters_and_fatigue(df); df = E.back_to_back(df)
df = df[~E.garbage_time(df)].copy(); df["era"], _ = E.era_scale(df)
pr = pd.read_csv(f"{ROOT}/cepm/prior_w1.csv"); pr = pr[pr.window_end == SEA]
games = list(df.drop_duplicates("game_id").sort_values(["game_date", "game_id"]).game_id)
y = lambda x: ((x.home_pts - x.away_pts) / x.poss * 100 * x.era).values
for n in CHECK:
    tr = df[df.game_id.isin(games[:n])].copy(); te = df[df.game_id.isin(games[n:])].copy()
    g1 = tr.drop_duplicates("game_id"); most = pd.concat([g1.home_team, g1.away_team]).value_counts().max()
    mp = int(min(1000, max(50, round(50 * 0.67 * most))))
    idx, _ = E.player_index(tr, mp); N = len(idx) + 1
    pv = pr.set_index("player").reindex([int(p) for p in idx]).fillna(0)
    prior = np.r_[pv.prior_o.values + pv.prior_d.values, -2.0, np.zeros(len(E.COVS))]
    def build(a, b):
        return E.design_net(a, idx), y(a), (a.poss).values, N, E.design_net(b, idx), y(b), (b.poss).values
    cvl, _ = E.cv_lambda(tr, build, [250, 500, 1000, 2000, 4000, 8000, 16000], None, prior=prior)
    Xtr, Xte = E.design_net(tr, idx), E.design_net(te, idx); wte = te.poss.values; yte = y(te)
    line = [SEA, n, int(mp), cvl]
    for lam in [cvl] + FIXES:
        b = E.ridge(Xtr, y(tr), tr.poss.values, lam, N, prior=prior)
        line.append(round(float(np.sum(wte * (yte - Xte @ b) ** 2) / wte.sum()), 3))
    print(*line, flush=True)
