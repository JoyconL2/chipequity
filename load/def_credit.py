"""Who leads the defense (2.1): one player on the floor gets all the credit for a lineup's defense, the one with the highest
  score = 3-year defensive regression rating (window ending that season; 1-year if he has no 3-year window; -1 if unrated)
          + half of the solo-lineup gap: how his team defended in his minutes without each teammate against that teammate's
          minutes without him, after the ratings of everyone else on the floor (load/solo.py), last three seasons, x n / (n + 2000)
Before 2.1 the regression rating alone picked him, and in the playoffs he got half (the lead on offense got the other half).
Sharing the credit (top two, top three, all five by rating or evenly) predicted next season no better.
Used by def_share.py (regular season) and po_def.py (playoffs). Same rule in every season since 1996-97."""
import os
import numpy as np, pandas as pd
K_SOLO, W_SOLO = 2000, 0.5


def ratings():
    """3-year defensive rating, and the same with 1-year ratings filled in"""
    d1 = pd.read_csv("../cepm/disp1.csv"); d3 = pd.read_csv("../cepm/disp3.csv")
    D3 = {(int(p), s): d for p, s, d in zip(d3.player, d3.window_end, d3.d_rapm)}
    return D3, {**{(int(p), s): d for p, s, d in zip(d1.player, d1.window_end, d1.d_rapm)}, **D3}


def scores():
    """{(player, season): score}"""
    _, pick = ratings()
    x = pd.concat([pd.read_csv(f) for f in ("solo_base.csv", "solo.csv") if os.path.exists(f)]).drop_duplicates(["p", "season"], keep="last")
    acc = {(int(p), int(s[:4])): (a, b) for p, s, a, b in zip(x.p, x.season, x.num, x.den)}
    out = {}
    for p, s in set(pick) | {(int(p), s) for p, s in zip(x.p, x.season)}:
        v = [acc.get((p, int(s[:4]) - j), (0.0, 0.0)) for j in range(3)]
        out[(p, s)] = pick.get((p, s), -1.0) + W_SOLO * sum(a for a, _ in v) / (sum(b for _, b in v) + K_SOLO)
    return out


def shares(P5, score, season):
    """P5: stints x five player ids -> 1 for the defensive lead of each stint, 0 for the other four"""
    u, inv = np.unique(P5, return_inverse=True); x = np.array([score.get((int(p), season), -1.0) for p in u])[inv.reshape(P5.shape)]
    w = np.zeros(x.shape); w[np.arange(len(x)), x.argmax(1)] = 1.0; return w
