"""Box score adjustment (2.1): a small addition to each single season, from per-100-possession box numbers in league standard
deviations (possession-weighted, small samples pulled toward the league by 300 possessions).
  offense  + scoring efficiency, scoring load (shots, free throws, turnovers), mid-range attempts, threes set up, possessions played
           - turnovers
  defense  + steals off passes, blocks at the rim
           - scoring load
Each player's sum is multiplied by n / (n + 1000), n = his possessions in the single-season regression (chip_build.py).
Weights were kept only where next-season prediction held (1997-2026). Every season uses the same rule: finished seasons are in
base/box_adj.csv.xz (regular season and playoffs, from play-by-play); the season being played comes from data.json.
usage: python box_adj.py <season>   replaces that season's rows in box_adj.csv"""
import json, os, sys, numpy as np, pandas as pd
OFF = {"eff": 0.2083, "load": 0.1917, "mid_a": 0.10, "tov": -0.15, "ast3": 0.125, "tot": 0.15}
DEF = {"stl_int": 0.0917, "blk_rim": 0.15, "load": -0.0333}


def counts(D, season):
    """one row per player with this season's regular-season totals"""
    si = D["seasons"].index(season); ids = [int(x) for x in D["ids"]]
    P = pd.DataFrame({c: D["P"][c] for c in ("p", "s", "t", "pts", "tov", "fg2a", "fg3a", "fta", "pos")}); P = P[(P.s == si) & (P.t == 0)]; P["pid"] = [ids[k] for k in P.p]
    a = P.groupby("pid")[["pts", "tov", "fg2a", "fg3a", "fta", "pos"]].sum(); a = a[a.pos > 0]; q = a.pos.values; tb = {}
    for k in ("dpt", "pt", "zn"):
        d = pd.DataFrame(D[k]["rows"], columns=D[k]["cols"]); d = d[d.s == si]; d = d[d.t == 0] if "t" in d else d
        tb[k] = d.assign(pid=[ids[x] for x in d.k]).groupby("pid").sum(numeric_only=True).reindex(a.index)
    # a player missing from a table counts a little under the league rate
    fill = lambda v: np.where(v.notna(), v.fillna(0), v.sum() / max(q[v.notna().values].sum(), 1) * q * 0.9)
    o = pd.DataFrame(index=a.index); o["n"] = a.pos.astype(float); o["pts"] = a.pts; o["tov"] = a.tov; o["tsa"] = a.fg2a + a.fg3a + 0.44 * a.fta
    o["mid_a"] = a.fg2a - np.minimum(fill(tb["zn"].ra_a), a.fg2a); o["ast3"] = fill(tb["pt"].ast_three)
    o["stl_int"] = fill(tb["dpt"].stl_int); o["blk_rim"] = fill(tb["dpt"].blk_rim) * 1.15
    return o.astype(float)


def zscores(c, m=300.0):
    w = c.n.values; L = c.sum(); r = {k: (c[k].values + m * L[k] / L.n) / (w + m) * 100 for k in ("tov", "tsa", "mid_a", "ast3", "stl_int", "blk_rim")}
    r["eff"] = (c.pts.values - L.pts / L.tsa * c.tsa.values) / (w + m) * 100; r["load"] = r["tsa"] + r["tov"]; r["tot"] = np.sqrt(w / max(np.quantile(w, 0.97), 1))
    def z(v): mu = np.average(v, weights=w); return np.clip((v - mu) / max(np.sqrt(np.average((v - mu) ** 2, weights=w)), 1e-9), -4, 5)
    return {k: z(v) for k, v in r.items()}


def rows(c, season):
    Z = zscores(c); f = lambda W: sum(b * Z[k] for k, b in W.items())
    return pd.DataFrame({"p": c.index.astype(int), "season": season, "o": np.round(f(OFF), 4), "d": np.round(f(DEF), 4)})


if __name__ == "__main__":
    season = sys.argv[1]; new = rows(counts(json.load(open("../site/data.json")), season), season); old = pd.read_csv("box_adj.csv")
    pd.concat([old[old.season != season], new], ignore_index=True).to_csv("box_adj.csv", index=False); print(season, len(new), "players")
