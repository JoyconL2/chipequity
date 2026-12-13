"""The 1980-96 scale, measured: how far the box-score estimate (v1) falls short of the site's Chip Equity at the top.
Each 1996-97..2025-26 season is estimated by a model trained without that season (as in allv1.py), given the same
steadying the 1980-96 numbers get (60% season + 40% possession-weighted 3-season estimate), then compared with the
site's season ratings (dist/index.html, 1,500+ possessions). K = mean of the real top-25 / mean of the estimated top-25.
Result (Dec 2026): top-10 1.291, top-25 1.297, top-50 1.283, top-100 1.297, slope 1.272 -> K = 1.29 in pre97_11.py."""
import json, sys, numpy as np, pandas as pd
sys.argv = ["x"]; import v1_model as V
from sklearn.model_selection import GroupKFold
P, rw, D = V.modern_box(); ids = [int(x) for x in D["ids"]]; S = D["seasons"]
M = V.features(P[P.t == 0]); M["pid"] = [ids[k] for k in M.p]; M["name"] = [D["names"][k] for k in M.p]
F = M.merge(rw[["p", "season", "o", "d", "r"]], on=["p", "season"], suffixes=("", "_real")); F = F[F.season != "1996-97"].reset_index(drop=True)
mk = V.models()["gbm"]
for tgt in ("o", "d"): M[tgt + "_v1"] = np.nan
for tr_i, te_i in GroupKFold(10).split(F, groups=F.season):              # each season predicted by a model without it
    seasons = set(F.season.iloc[te_i])
    for tgt in ("o", "d"):
        m = mk(); m.fit(F.iloc[tr_i][V.X_COLS], F.iloc[tr_i][tgt]); sel = M.season.isin(seasons); M.loc[sel, tgt + "_v1"] = m.predict(M.loc[sel, V.X_COLS])
for tgt in ("o", "d"):                                                    # 1996-97 (not in training): full model
    m = mk(); m.fit(F[V.X_COLS], F[tgt]); sel = M.season == "1996-97"; M.loc[sel, tgt + "_v1"] = m.predict(M.loc[sel, V.X_COLS])
M["r_v1"] = M.o_v1 + M.d_v1

import json, os
h = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "dist", "index.html")).read()
i = h.index("const DATA = JSON.parse(") + len("const DATA = JSON.parse("); x, _ = json.JSONDecoder().raw_decode(h, i); DD = json.loads(x)
site = pd.DataFrame([dict(p=k, season=DD["seasons"][s], site=r, sp=n) for k, s, w, o, dd, r, rk, n in DD["rw"]["rows"] if w == 1])
M["y"] = M.season.str[:4].astype(int); VV = {(p, y): (v, n) for p, y, v, n in zip(M.p, M.y, M.r_v1, M.on)}
def w3(p, y):
    xs = [VV[(p, t)] for t in (y - 2, y - 1, y) if (p, t) in VV]; return sum(a * n for a, n in xs) / sum(n for _, n in xs)
M["est"] = [0.6 * v + 0.4 * w3(p, y) for p, y, v in zip(M.p, M.y, M.r_v1)]
J = M.merge(site, on=["p", "season"]); J = J[(J.sp >= 1500) & (J.season < "2026-27")]
for q in (10, 25, 50, 100): print(f"top-{q}: {J.nlargest(q, 'site').site.mean() / J.nlargest(q, 'est').est.mean():.3f}")
print("slope", round(float(np.polyfit(J.est, J.site, 1)[0]), 3))
