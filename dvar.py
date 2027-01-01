import os
def patch(src):
    """defense part of the box model fitted on other sets of stats (D_VAR)"""
    return src.replace("    cd, idf = ridge_fit(X[mask], T.d.values[mask], W[mask], lam)\n", '''    cd, idf = dfit(X[mask], T.d.values[mask], W[mask], lam)
''',1).replace("def fit(mask, lam):", '''DV = os.environ.get("D_VAR", "now"); _D = [c.startswith("d_") or c == "mpg" for c in FEATS]; _S = [c in ("o_oreb", "o_tov_live", "o_tov_dead", "o_off_fouls", "o_ast_three", "o_ast_rim_mid") for c in FEATS]
def dfit(X, y, w, lam):
    if DV == "now": return ridge_fit(X, y, w, lam)
    if DV == "mix": a, b = (dfit_(X, y, w, lam, v) for v in ("now", "donly")); return (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
    return dfit_(X, y, w, lam, DV)
def dfit_(X, y, w, lam, v):
    if v == "now": return ridge_fit(X, y, w, lam)
    k = np.array(_D) if v == "donly" else np.array(_D) | np.array(_S); c = np.zeros(X.shape[1]); c[k], i = ridge_fit(X[:, k], y, w, lam); return c, i
def fit(mask, lam):''',1)
