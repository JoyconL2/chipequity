"""1980-96 Chip Equity with the 1.1 treatment -> dist/pre97.json (the site's 1980-96 page and the 1980-96 box on player pages).

Input: hist80/pre97_v1.json, the original v1 file (box-score estimate; 'before' = v1 before any playoff weighting).
What 1.1 changes here (the play-by-play parts of 1.1 can't apply before 1996-97):
  steadying  each season takes 40% from the player's 3-season number (possession-weighted v1 of that season and the two
             before it; 1.1 uses a 3-year regression, which doesn't exist for these years)
  playoffs   up to 15% x n / (n + 500) of his playoff-only v1 (n = playoff possessions), on the regular-season scale
             (x the regular-season spread over the playoff spread for the same player-seasons), replacing v1's light weighting
  games      the regular-season number blends the box estimate with a game-level fit (hist80/gamewowy.py, hist80/gw80.csv):
             every game's margin explained by each player's share of the game, both teams, anchored to his box estimate.
             S = 0.828 x box + 0.330 x game-level - 0.005, then x 1.067 (the real top seasons over the blend's, top 10 to
             top 100: 1.05-1.07). All measured on 1996-97..2025-26 with each season held out (hist80/gamewowy_test.py):
             error 0.725 -> 0.683 for all players, 1.122 -> 1.043 for the top 10%. The change from the box-only number goes
             42% to offense, 58% to defense (the same test). A player-season with no game rows keeps the box-only number.
  scale      the playoff part stays box only, x K = 1.29 (scale_check.py: real top seasons over box-estimated ones)
  stretches  5-year stretches weight seasons by rank (site/template.html, renderClassic), as 1.1 does for 4-5 years
Offense and defense take the change in proportion to their size, so they still add up to the total.
usage: python pre97_11.py [K]   (default 1.29)"""
import json, os, sys
import numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); K = float(sys.argv[1]) if len(sys.argv) > 1 else 1.29
d = json.load(open(os.path.join(H, "pre97_v1.json")))
rs = pd.DataFrame(d["rs"], columns=d["cols"]); po = pd.DataFrame(d["po"], columns=d["pcols"])
rs["y"] = rs.season.str[:4].astype(int); po["y"] = po.season.str[:4].astype(int)
V = {(p, y): (b, n) for p, y, b, n in zip(rs.pid, rs.y, rs.before, rs.poss)}
def w3(p, y):
    xs = [V[(p, t)] for t in (y - 2, y - 1, y) if (p, t) in V]; return sum(a * n for a, n in xs) / sum(n for _, n in xs)
rs["st"] = [0.6 * b + 0.4 * w3(p, y) for p, y, b in zip(rs.pid, rs.y, rs.before)]
GW = pd.read_csv(os.path.join(H, "gw80.csv")); GW = {(p, s): g for p, s, g in zip(GW.pid, GW.season, GW.gw)}
rs["gw"] = [GW.get((p, s)) for p, s in zip(rs.pid, rs.season)]
rs["rsv"] = np.where(rs.gw.notna(), 0.828 * rs.st + 0.330 * rs.gw.fillna(0) - 0.005, 1.22 * rs.st + 0.06) * 1.067
m = rs.merge(po[["pid", "y", "poss", "total"]].rename(columns={"poss": "pn", "total": "pr"}), on=["pid", "y"], how="left")
both = m.pr.notna() & (m.poss >= 1500) & (m.pn >= 300); SC = m[both].before.std() / m[both].pr.std()
a = 0.15 * m.pn.fillna(0) / (m.pn.fillna(0) + 500); m["new"] = (1 - a) * m.st + a * m.pr.fillna(0) * SC
# offense / defense: the change from v1's weighted total is shared in proportion to |off| and |def|
dl = m.new - m.total; ab = m["off"].abs() + m["def"].abs(); fo = np.where(ab > 0, m["off"].abs() / ab, 0.5)
m["o2"] = (m["off"] + dl * fo) * K; m["d2"] = (m["def"] + dl * (1 - fo)) * K; m["t2"] = m.new * K; m["v1"] = m.total * K
# game-level results: the regular-season part becomes the blend (already on the site's scale); its change splits 42/58
tg = (1 - a) * m.rsv + a * m.pr.fillna(0) * SC * K; dg = tg - m.t2
m["o2"] += 0.42 * dg; m["d2"] += 0.58 * dg; m["t2"] = tg
r2 = lambda x: round(float(x), 2)
# 2.1: 1996-97 on is spread 16% wider than in 1.3, so these years are multiplied by the same amount (order unchanged)
SC21 = 1.157
for c in ("o2", "d2", "t2", "v1"): m[c] *= SC21
K *= SC21
out = {"note": "Chip Equity v1 (box-score estimate) blended with a game-level fit from NBA.com game logs, 1979-80..1995-96, with the 1.1 "
               "treatment (steadying 40%, playoff blend up to 15%), on the site scale (hist80/pre97_11.py)",
       "fit": {"K": r2(K / SC21), "scale_2_1": SC21, "po_scale": r2(SC), "v1": d.get("fit")},
       "cols": ["pid", "name", "season", "team", "mpg", "poss", "off", "def", "total", "v1"],
       "rs": [[int(x.pid), x.name, x.season, x.team, x.mpg, int(x.poss), r2(x.o2), r2(x.d2), r2(x.t2), r2(x.v1)] for x in m.sort_values("t2", ascending=False).itertuples()],
       "pcols": d["pcols"],
       "po": [[int(x.pid), x.name, x.season, x.team, int(x.gp), int(x.poss), r2(x.off * SC * K), r2(x.total * SC * K - r2(x.off * SC * K)), r2(x.total * SC * K)]
              for x in po.sort_values("total", ascending=False).itertuples()]}
json.dump(out, open(os.path.join(H, "..", "dist", "pre97.json"), "w"), ensure_ascii=False, separators=(",", ":"))
print(f"K {K:.3f}  playoff scale {SC:.2f}  top:", [(r[1], r[2], r[8]) for r in out["rs"][:5]])
