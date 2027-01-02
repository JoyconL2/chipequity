"""Solo lineups on defense (2.1), one row per player-season: his team's defense in his minutes without each teammate, minus
that teammate's minutes without him, after taking out the 3-year defensive ratings of the five on the floor. num = the
possession-weighted sum of those gaps (points per 100), den = its weight. Regular season and playoffs (playoff stints adjusted
for the opponent's regular-season offense), garbage time out. def_credit.py pools the last three seasons. Writes solo.csv."""
import os, sys, numpy as np, pandas as pd
from def_credit import ratings
sys.argv = ["x"]; src = open("../rapm_engine.py").read(); exec(src[:src.index("def main(")])
SLOPE = 1.08          # points allowed per 100 for each point of summed defensive rating, 1996-97 to 2025-26
df = pd.read_pickle(os.environ.get("STINTS_PKL", "../rapm_out/stints_all.pkl")); df = df[~garbage_time(df)]; _, PICK = ratings()
rows = []
for season, ds in df.groupby("season"):
    rs = ds[ds.season_type == "rs"]
    if rs.empty: continue
    lg = 100 * (rs.home_pts.sum() + rs.away_pts.sum()) / (rs.home_poss.sum() + rs.away_poss.sum()); off = {}
    for a in ("home", "away"):
        for t, x in rs.groupby(f"{a}_team")[[f"{a}_pts", f"{a}_poss"]].sum().iterrows(): v = off.setdefault(t, [0.0, 0.0]); v[0] += x.iloc[0]; v[1] += x.iloc[1]
    num, den, mean_x = {}, {}, 0.0
    for st in ("rs", "po"):
        d = ds[ds.season_type == st]; parts = []
        if d.empty: continue
        for a, b in (("home", "away"), ("away", "home")):
            w = ((d[f"{a}_poss"] + d[f"{b}_poss"]) / 2).values.astype(float); k = w > 0
            adj = np.array([100 * off[t][0] / off[t][1] - lg if t in off else 0.0 for t in d[f"{b}_team"]]) if st == "po" else np.zeros(len(d))
            P5 = np.array([[int(x) for x in s_.split("-")] for s_ in d[f"{a}_players"].values[k]], dtype=np.int64)
            parts.append((P5, w[k], (w * lg - 100 * d[f"{b}_pts"].values + w * adj)[k], d[f"{a}_team"].values[k]))
        P5, w, y, tm = (np.concatenate([x[i] for x in parts]) for i in range(4))
        u, inv = np.unique(P5, return_inverse=True); x = np.array([PICK.get((int(p), season), -1.0) for p in u])[inv.reshape(P5.shape)].sum(1)
        if st == "rs": mean_x = np.average(x, weights=w)
        e = y - w * SLOPE * (x - mean_x)                       # possessions x defense beyond what the five ratings say
        if st == "rs": e -= w * y.sum() / w.sum()
        for t in np.unique(tm):
            i = tm == t; us, iv = np.unique(P5[i], return_inverse=True); A = np.zeros((i.sum(), len(us))); A[np.arange(len(A))[:, None], iv.reshape(-1, 5)] = 1.0
            k = A.T @ w[i] >= (600 if st == "rs" else 100); A = A[:, k]; us = us[k]
            if len(us) < 2: continue
            J = A.T @ (w[i][:, None] * A); Y = A.T @ (e[i][:, None] * A); S = np.diag(J)[:, None] - J; V = np.diag(Y)[:, None] - Y   # minutes with him, without the other
            ok = (S > 50) & (S.T > 50); S = np.where(S > 0, S, 1.0); h = np.where(ok, 1 / (1 / S + 1 / S.T), 0.0); g = np.where(ok, V / S - (V / S).T, 0.0); m = max(1.0, (len(us) - 1) / 4)
            for p, a_, b_ in zip(us, (h * g).sum(1) / m, h.sum(1) / m): num[p] = num.get(p, 0.0) + a_; den[p] = den.get(p, 0.0) + b_
    rows += [(int(p), season, round(num[p], 3), round(den[p], 3)) for p in num]; print(season, len(num), flush=True)
pd.DataFrame(rows, columns=["p", "season", "num", "den"]).to_csv("solo.csv", index=False); print(len(rows))
