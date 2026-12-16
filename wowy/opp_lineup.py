"""Opponent strength of the five players a lineup actually faced, for opponent-adjusted playoff results.
Each opposing player counts at his regular-season rating, 3-year window ending that season (no playoff possessions in
it); -1 offense, -1 defense with none. Held-out test on 2020-21..2025-26 playoff stints (fit on five postseasons, scored
on the sixth): the opposing five explains 0.169% of stint scoring variance vs. 0.026% for the opponent team's
regular-season defense, with a coefficient of -1.00 (a one-for-one adjustment); adding the team on top adds nothing. Summed over the five on the floor, that is the
opposing unit's expected offense / defense vs. an average unit, per 100 possessions (+ = good).
Lineup playoff rows store [.., opp offense x poss, opp defense x poss]; the site adds the defense back to points scored and
takes the offense out of points allowed.
  python3 opp_lineup.py <site/data.json> <stints_<season>_po.csv[.xz]> <lineups/<season>.json>   patches one season in place"""
import sys, json, itertools, numpy as np, pandas as pd

def ce_lookup(D, base="../base/cepm3_rs.csv.xz", cur="../rapm_out/rw3.csv"):
    """regular-season-only ratings (3-year window ending that season, no playoff possessions in them), by NBA id"""
    import os
    S = D["seasons"]; SI = {s: i for i, s in enumerate(S)}; R = {}
    for f in (base, cur):
        if not os.path.exists(f): continue
        for r in pd.read_csv(f).itertuples():
            if r.window_end in SI: R[(int(r.player), SI[r.window_end])] = (float(r.o_rapm), float(r.d_rapm))
    return lambda pid, si: R.get((pid, si), (-1.0, -1.0))

def unit_strength(players, si, ce):
    o = d = 0.0
    for x in str(players).split("-"):
        a, b = ce(int(x), si); o += a; d += b
    return o, d

if __name__ == "__main__":
    src = open("../rapm_engine.py").read(); sys_argv = sys.argv; sys.argv = ["x"]; exec(src[:src.index("def main(")]); sys.argv = sys_argv
    D = json.load(open(sys.argv[1])); S = D["seasons"]; SI = {s: i for i, s in enumerate(S)}; kOf = {int(p): k for k, p in enumerate(D["ids"])}
    T = D["T"]; amap = {}
    for a, s, t in zip(T["a"], T["s"], T["t"]):
        if t == 0: amap[(s, int(D["teamIds"][a]))] = a
    ce = ce_lookup(D)
    df = mark_starters_and_fatigue(load([sys.argv[2]])); df["home_players"] = df.home_players.astype(str); df["away_players"] = df.away_players.astype(str)
    df = df[~garbage_time(df).values]
    season = df.season.iloc[0]; si = SI[season]
    acc = {}
    for side, opp in (("home", "away"), ("away", "home")):
        for team, pl, op, p1, p2 in df[[f"{side}_team", f"{side}_players", f"{opp}_players", f"{side}_poss", f"{opp}_poss"]].values:
            a = amap.get((si, int(team))); poss = (p1 + p2) / 2
            if a is None or poss <= 0: continue
            ks = tuple(sorted({kOf[int(x)] for x in str(pl).split("-") if int(x) in kOf}))
            if len(ks) != 5: continue
            oo, od = unit_strength(op, si, ce)
            v = acc.setdefault((a, ks), np.zeros(3)); v += (poss, poss * oo, poss * od)
    L = json.load(open(sys.argv[3])); n = miss = 0; dp = 0.0
    for key, rows in L.items():
        if not key.endswith("|1"): continue
        a = int(key.split("|")[0])
        for r in rows:
            v = acc.get((a, tuple(r[:5])))
            if v is None: miss += 1; continue
            dp = max(dp, abs(v[0] - r[5])); r[8], r[9] = round(float(v[1]), 1), round(float(v[2]), 1); n += 1
    L["_adj"] = "lineup"
    json.dump(L, open(sys.argv[3], "w"), separators=(",", ":"))
    print(season, "playoff lineup rows patched", n, "unmatched", miss, "max poss diff", round(dp, 2))
