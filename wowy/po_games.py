"""Playoff lineups game by game, so WOWY's date slider can cut a postseason anywhere: dist/po/<season>.json
  {"d": [day of each game, days since 1970-01-01], "r": {"<team abbr index>": [[game, k1..k5, possessions, points for,
  points against, opp offense x poss, opp defense x poss], ...]}}
Same rules as the playoff rows in lineups/<season>.json (garbage time out, the opposing five's regular-season ratings), so a
team's games add up to them; seasons before 2020-21 use the opposing team's regular-season strength, as their lineup files do. dist/po/days.json = {"<season>": {"<team>": [first day, last day]}} for the slider's ends.
Dates: NBA.com game lists from 2020-21 on; earlier seasons from the shot-chart archive (shufinskiy/nba_data, shotdetail_po).
  python3 po_games.py <stints_<season>_po.csv[.xz]> ...      (run from wowy/)"""
import sys, os, json, lzma, tempfile, numpy as np, pandas as pd
files = sys.argv[1:]; sys.argv = ["x"]; src = open("../rapm_engine.py").read(); exec(src[:src.index("def main(")])
from opp_lineup import ce_lookup, unit_strength
D = json.load(open("../site/data.json")); S = D["seasons"]; SI = {s: i for i, s in enumerate(S)}; kOf = {int(p): k for k, p in enumerate(D["ids"])}
T = D["T"]; amap = {}
for a, s, t in zip(T["a"], T["s"], T["t"]):
    if t == 0: amap[(s, int(D["teamIds"][a]))] = a
def team_strength(season):
    """each team's regular-season offense and defense vs league per 100, + = good (as TSR in wowy_build.py)"""
    f = f"../base/stints_hist/stints_{season}_rs.csv.xz"
    with tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False) as t: pd.read_csv(lzma.open(f), dtype={"game_id": str}).to_csv(t.name, index=False)
    d = mark_starters_and_fatigue(load([t.name])); os.remove(t.name); d = d[~garbage_time(d).values]; acc = {}
    lg = 100 * (d.home_pts.sum() + d.away_pts.sum()) / (d.home_poss.sum() + d.away_poss.sum())
    for side, opp in (("home", "away"), ("away", "home")):
        for t_, r in d.groupby(f"{side}_team")[[f"{side}_pts", f"{opp}_pts", f"{side}_poss", f"{opp}_poss"]].sum().iterrows(): acc.setdefault(int(t_), np.zeros(4)); acc[int(t_)] += r.values
    return {t_: (100 * v[0] / v[2] - lg, lg - 100 * v[1] / v[3]) for t_, v in acc.items()}
CE = ce_lookup(D); OUT = "../dist/po"; os.makedirs(OUT, exist_ok=True); dj = os.path.join(OUT, "days.json")
days = json.load(open(dj)) if os.path.exists(dj) else {}
for f in files:
    raw = pd.read_csv(lzma.open(f) if f.endswith(".xz") else f, dtype={"game_id": str})
    if not len(raw): continue
    with tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False) as t: raw.to_csv(t.name, index=False)
    df = mark_starters_and_fatigue(load([t.name])); os.remove(t.name); df = df[~garbage_time(df).values]
    season = df.season.iloc[0]; si = SI[season]; LF = f"../dist/lineups/{season}.json"
    by5 = not os.path.exists(LF) or json.load(open(LF)).get("_adj") == "lineup"; TS = None if by5 else team_strength(season)     # the same adjustment as the season's lineup file
    gd = df.drop_duplicates("game_id").sort_values(["game_date", "game_id"]); games = list(gd.game_id); gi = {g: i for i, g in enumerate(games)}
    if gd.game_date.isna().any(): sys.exit(f"{season}: a playoff game without a date")
    day = [(pd.Timestamp(x) - pd.Timestamp("1970-01-01")).days for x in gd.game_date]; acc = {}
    for side, opp in (("home", "away"), ("away", "home")):
        for g, team, pl, op, ot, p1, p2, pf, pa in df[["game_id", f"{side}_team", f"{side}_players", f"{opp}_players", f"{opp}_team", f"{side}_poss", f"{opp}_poss", f"{side}_pts", f"{opp}_pts"]].values:
            a = amap.get((si, int(team))); poss = (p1 + p2) / 2
            if a is None or poss <= 0: continue
            ks = tuple(sorted({kOf[int(x)] for x in str(pl).split("-") if int(x) in kOf}))
            if len(ks) != 5: continue
            oo, od = unit_strength(op, si, CE) if by5 else TS[int(ot)]; v = acc.setdefault((a, gi[g], ks), np.zeros(5)); v += (poss, pf, pa, poss * oo, poss * od)
    R = {}
    for (a, g, ks), v in sorted(acc.items()): R.setdefault(str(a), []).append([g, *ks, round(float(v[0]), 1), int(v[1]), int(v[2]), round(float(v[3]), 1), round(float(v[4]), 1)])
    json.dump({"d": day, "r": R}, open(os.path.join(OUT, f"{season}.json"), "w"), separators=(",", ":"))
    days[season] = {a: [min(day[r[0]] for r in q), max(day[r[0]] for r in q)] for a, q in R.items()}
    print(f"{season}: {len(games)} playoff games, {sum(map(len, R.values()))} rows, {len(R)} teams, {gd.game_date.min()} to {gd.game_date.max()}")
json.dump(dict(sorted(days.items())), open(dj, "w"), separators=(",", ":"))
