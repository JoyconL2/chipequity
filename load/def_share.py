"""Defensive credit (2.1): the defensive half of each regular-season stint's margin goes to one player,
the defensive lead: the best defender on the floor by 3-year rating and solo lineups (load/def_credit.py).
Per player-season: dposs = his possessions as the defensive lead, dlead = defensive margin per 100 in them (league points per 100 minus
points allowed, garbage time out), dtm = the other four players' 3-year defense in them (for the teammate adjustment in
chip_build.py). Playoffs: po_def.py. Writes def_share.csv. Tested 1997-2026 on next-season prediction."""
import os, sys, numpy as np, pandas as pd
sys.argv = ["x"]; src = open("../rapm_engine.py").read(); exec(src[:src.index("def main(")])
df = pd.read_pickle(os.environ.get("STINTS_PKL", "../rapm_out/stints_all.pkl")); df = df[df.season_type == "rs"].copy(); df = df[~garbage_time(df)]
from def_credit import ratings, scores, shares
from opp_five import ratings as opp_ratings
D3, _ = ratings(); SCORE = scores(); OPP = opp_ratings()
rows = []
for season, d in df.groupby("season"):
    lg = 100 * (d.home_pts.sum() + d.away_pts.sum()) / (d.home_poss.sum() + d.away_poss.sum())    # league points per 100, non-garbage
    parts = []
    for side, opp in (("home", "away"), ("away", "home")):
        w = ((d[f"{side}_poss"] + d[f"{opp}_poss"]) / 2).values; keep = w > 0
        P5 = np.array([[int(x) for x in s_.split("-")] for s_ in d[f"{side}_players"].values[keep]], dtype=np.int64)
        w = w[keep]; pa = d[f"{opp}_pts"].values[keep].astype(float)
        u, inv = np.unique(P5, return_inverse=True); td = np.array([D3.get((int(p), season), 0.0) for p in u])[inv.reshape(P5.shape)]
        O5 = np.array([[int(x) for x in s_.split("-")] for s_ in d[f"{opp}_players"].values[keep]], dtype=np.int64); uo, io_ = np.unique(O5, return_inverse=True)
        oo = np.array([OPP.get((int(p), season), (-1.0, -1.0))[0] for p in uo])[io_.reshape(O5.shape)].sum(1)   # the opponents' offense
        W = shares(P5, SCORE, season)                              # 1 for the defensive lead of this stint
        defw = w * lg - 100 * pa                                   # possessions x defensive margin per 100
        wd = w[:, None] * W; tm = td.sum(1, keepdims=True) - td
        parts.append(pd.DataFrame({"p": P5.ravel(), "a": wd.ravel(), "b": (defw[:, None] * W).ravel(), "c": (wd * tm).ravel(), "o": (wd * oo[:, None]).ravel()}))
    acc = pd.concat(parts).groupby("p")[["a", "b", "c", "o"]].sum()
    for p, r in acc[acc.a > 0].iterrows(): rows.append(dict(p=int(p), season=season, dposs=r.a, dlead=r.b / r.a, dtm=r.c / r.a, dopp=r.o / r.a))
    print(season, len(acc), flush=True)
pd.DataFrame(rows).to_csv("def_share.csv", index=False); print(len(rows))
