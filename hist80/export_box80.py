"""Box-score profile for the 1980-96 player cards -> dist/box80.json (loaded by the site when a 1980-96 player card opens).

Input: hist80/box80.csv and hist80/team80.csv from build80.py (NBA.com season totals / game logs), dist/pre97.json (which
players the 1980-96 page lists). One row per player, season, team and season type (0 regular season, 1 playoffs):
counting totals, plus estimates that need the team's totals:
  poss  possessions he was on the floor for: team possessions x his share of team minutes (minutes / (team minutes / 5))
  usg   usage %: 100 x (FGA + 0.44 FTA + TOV) x (team minutes / 5) / (minutes x (team FGA + 0.44 team FTA + team TOV))
  astp  assist %: 100 x AST / ((minutes / (team minutes / 5)) x team FGM - FGM)
usage: python export_box80.py"""
import json, os
import pandas as pd

H = os.path.dirname(os.path.abspath(__file__)); D = os.path.join(H, "..", "dist")
b = pd.read_csv(os.path.join(H, "box80.csv")); t = pd.read_csv(os.path.join(H, "team80.csv"))
pre = json.load(open(os.path.join(D, "pre97.json"))); keep = {r[0] for r in pre["rs"]} | {r[0] for r in pre["po"]}
b = b[b.p.isin(keep) & (b.season < "1996-97") & (b["min"] > 0)].copy()
t = t.rename(columns={"TEAM_ID": "tm", "FGM": "tfgm", "fga": "tfga", "fta": "tfta", "tov": "ttov"})[["tm", "season", "t", "tfgm", "tfga", "tfta", "ttov"]]
b = b.merge(t, on=["tm", "season", "t"], how="left")
share = b["min"] / (b.T_min / 5)
b["poss"] = (b.T_poss * share).round(0)
b["usg"] = (100 * (b.fga + 0.44 * b.fta + b.tov) / (share * (b.tfga + 0.44 * b.tfta + b.ttov))).round(1)
b["astp"] = (100 * b.ast / (share * b.tfgm - b.fgm)).round(1)
C = ["p", "season", "TEAM_ABBREVIATION", "t", "gp", "min", "pts", "fgm", "fga", "fg3m", "fg3a", "ftm", "fta", "oreb", "dreb", "ast", "stl", "blk", "tov", "pf", "poss", "usg", "astp"]
b = b.sort_values(["p", "t", "season", "gp"], ascending=[True, True, True, False])
num = lambda v: None if pd.isna(v) else (int(v) if float(v).is_integer() else float(v))
rows = [[num(v) if not isinstance(v, str) else v for v in r] for r in b[C].itertuples(index=False, name=None)]
out = {"note": "NBA.com box scores, 1979-80..1995-96; poss, usg and astp estimated from team totals",
       "cols": ["pid", "season", "team", "t", "gp", "min", "pts", "fgm", "fga", "fg3m", "fg3a", "ftm", "fta", "oreb", "dreb", "ast", "stl", "blk", "tov", "pf", "poss", "usg", "astp"],
       "rows": rows}
json.dump(out, open(os.path.join(D, "box80.json"), "w"), separators=(",", ":"))
print(f"{len(rows)} rows, {b.p.nunique()} players, {os.path.getsize(os.path.join(D, 'box80.json')) / 1e3:.0f} KB")
