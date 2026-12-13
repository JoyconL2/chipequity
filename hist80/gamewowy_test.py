"""Test for gamewowy.py on 1996-97..2025-26: does box estimate + game-level fit predict the real season Chip Equity better
than the box estimate alone, each season held out? Weighted by possessions. Results (Dec 2026, LAMBDA 3000, WINDOW 1):
error 0.725 -> 0.683 all players, 1.122 -> 1.043 top 10%; same with possessions estimated from season pace;
blend 0.828 x box + 0.330 x game-level - 0.005; real top seasons over the blend's 1.05-1.07 (1.067 at top 25);
the change goes 0.40 : 0.55 to offense : defense. base.csv = scale_check.py's joined table."""
import pandas as pd, numpy as np, sys, glob
J = pd.read_csv("base.csv")[["pid","name","season","est","site","sp","mpg"]]
J = J[J.season < "2026-27"]
def ev(f):
    g = pd.read_csv(f); D = J.merge(g, on=["pid","season"], how="left"); D["gw"] = D.gw.fillna(0)
    S = sorted(D.season.unique()); pa, pb = np.zeros(len(D)), np.zeros(len(D))
    for s in S:
        tr, te = D.season != s, D.season == s
        w = D.sp[tr]
        # A: box only (scale + intercept fitted the same way)
        Xa = np.c_[D.est[tr], np.ones(tr.sum())]; ca = np.linalg.lstsq(Xa * np.sqrt(w.values)[:,None], D.site[tr] * np.sqrt(w.values), rcond=None)[0]
        Xb = np.c_[D.est[tr], D.gw[tr], np.ones(tr.sum())]; cb = np.linalg.lstsq(Xb * np.sqrt(w.values)[:,None], D.site[tr] * np.sqrt(w.values), rcond=None)[0]
        pa[te.values] = np.c_[D.est[te], np.ones(te.sum())] @ ca
        pb[te.values] = np.c_[D.est[te], D.gw[te], np.ones(te.sum())] @ cb
    D["pa"], D["pb"] = pa, pb
    def rm(m, c): return np.sqrt(np.average((D.site[m] - D[c][m])**2, weights=D.sp[m]))
    allm = D.sp >= 1500; top = allm & (D.site >= D[allm].site.quantile(.9))
    print(f"{f:22s} coef(last) est {cb[0]:.2f} gw {cb[1]:.2f} | RMSE all box {rm(allm,'pa'):.3f} +gw {rm(allm,'pb'):.3f} | top10% box {rm(top,'pa'):.3f} +gw {rm(top,'pb'):.3f} | corr gw~site {D[allm].gw.corr(D[allm].site):.2f}")
    return D
for f in sorted(glob.glob("gw_*.csv")): D = ev(f)
print("--- anchored to the box estimate")
for f in sorted(glob.glob("gp_*.csv")):
    D = ev(f); m = D.sp >= 1500; top = m & (D.site >= D[m].site.quantile(.9))
    r = lambda mm: np.sqrt(np.average((D.site[mm] - D.gw[mm])**2, weights=D.sp[mm]))
    print(f"   {f}: the anchored fit itself RMSE all {r(m):.3f} top10% {r(top):.3f}")
