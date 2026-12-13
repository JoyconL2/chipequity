"""Game-level WOWY for seasons without play-by-play: every game's margin per 100 possessions explained by the share of the
game each player was on the floor (home +, away -) plus home court, ridge toward each player's box estimate
(prior = 1.22 x estimate + 0.06, the box-only scale), one fit per season (WINDOW 1).
Inputs (env): GAMES (game_id, season, home, away, hp, ap, hposs, aposs), PGAME (gid, team, p, secs), PRIOR (pid, season, est).
  1980-96: games80.py builds them from the NBA.com game logs (team box -> possessions; player minutes).
  1996-2026 test: games.csv / pgame.csv.gz from the play-by-play stints, PRIOR = scale_check.py's out-of-season estimates.
usage: GAMES=.. PGAME=.. PRIOR=.. TAG=_80 python gamewowy.py 3000 1   (the site uses LAMBDA 3000, WINDOW 1 -> gw80.csv)"""
import sys, numpy as np, pandas as pd, scipy.sparse as sp
from scipy.sparse.linalg import spsolve
LAM = float(sys.argv[1]); WIN = int(sys.argv[2])
import os
G = pd.read_csv(os.environ.get("GAMES", "/home/claude/gtest/games.csv"), dtype={"game_id": str}); M = pd.read_csv(os.environ.get("PGAME", "/home/claude/gtest/pgame.csv.gz"), dtype={"gid": str})
import os
if os.environ.get("ESTPOSS"):      # each game's possessions = the two teams' season-average possessions per game
    tp = pd.concat([G[["season","home","hposs"]].set_axis(["season","t","p"],axis=1), G[["season","away","aposs"]].set_axis(["season","t","p"],axis=1)]).groupby(["season","t"]).p.mean()
    G["pe"] = [(tp[(s_,h_)] + tp[(s_,a_)]) / 2 for s_,h_,a_ in zip(G.season,G.home,G.away)]
else: G["pe"] = (G.hposs + G.aposs) / 2
G["y"] = 100 * (G.hp - G.ap) / G.pe; G["w"] = G.pe
gs = M.groupby("gid").secs.sum() / 10; M["f"] = M.secs / M.gid.map(gs)
M = M.merge(G[["game_id", "home", "season"]], left_on="gid", right_on="game_id"); M["sgn"] = np.where(M.team == M.home, 1.0, -1.0)
B = pd.read_csv(os.environ.get("PRIOR", "base.csv"))[["pid", "season", "est"]]
PR = {(p, s): e for p, s, e in zip(B.pid, B.season, B.est)}
A_, C_ = 1.22, 0.06     # prior = A*est + C (the box-only scale)
S = sorted(G.season.unique()); out = []
for i, s in enumerate(S):
    ss = S[max(0, i - WIN // 2): i + WIN // 2 + 1]
    g = G[G.season.isin(ss)].reset_index(drop=True); gi = {v: j for j, v in enumerate(g.game_id)}
    m = M[M.gid.isin(gi)]
    ps = sorted(m.p.unique()); pi = {v: j for j, v in enumerate(ps)}
    # prior: the player's box estimate for the target season, else his nearest season in the window, else replacement
    def pri(p):
        for t in [s] + [x for x in ss if x != s]:
            if (p, t) in PR: return A_ * PR[(p, t)] + C_
        return -2.0
    p0 = np.array([pri(p) for p in ps])
    X = sp.csr_matrix((m.f * m.sgn, (m.gid.map(gi), m.p.map(pi))), shape=(len(g), len(ps)))
    X = sp.hstack([X, sp.csr_matrix(np.ones((len(g), 1)))]).tocsr(); W = sp.diags(g.w.values)
    lam = np.r_[np.full(len(ps), LAM), 1e-6]; prior = np.r_[p0, 0]
    A = X.T @ W @ X + sp.diags(lam); b = spsolve(A.tocsc(), X.T @ W @ g.y.values + lam * prior)
    on = set(M[M.season == s].p); out += [(p, s, b[pi[p]]) for p in ps if p in on]
pd.DataFrame(out, columns=["pid", "season", "gw"]).to_csv(f"gp_L{LAM:g}_W{WIN}" + ("_est" if os.environ.get("ESTPOSS") else "") + os.environ.get("TAG", "") + ".csv", index=False)
