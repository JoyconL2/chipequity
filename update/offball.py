"""Off-ball offense for the player pages: dist/offball.json.

NBA.com play types (points finished off cuts, off-ball screens, handoffs, spot-ups and rolls to the rim), catch-and-shoot threes (2013-14 on)
and screen assists (2017-18 on), read from the public tables in github.com/gabriel1200/site_Data. History is already in dist/offball.json;
a daily run refreshes only the season being played, and keeps the last saved rows if the source can't be read or has gone backwards.

rows: [k, season, off-ball possessions, off-ball points, points off screens and handoffs, points on cuts and rolls, catch-and-shoot 3s made, attempted, screen assists]
Regular season only. Screen assists are -1 where the league didn't count them.

usage: python update/offball.py <data.json> <dist> <season | --history> [local clone]"""
import json, os, sys
import pandas as pd

RAW = "https://raw.githubusercontent.com/gabriel1200/site_Data/master"
COLS = ["k", "s", "obposs", "obpts", "scr", "cut", "c3m", "c3a", "sa"]
SCR, CUT = ("off_screen", "hand_off"), ("cut", "pr_roll")
OFF = SCR + CUT + ("spot",)


def rows(pl, cs, hu, kidx, seasons, only=None):
    """play types, catch-and-shoot and hustle tables (one row per player, team and season) -> site rows"""
    pl = pl[pl.playtype.isin(OFF)].dropna(subset=["PLAYER_ID"])
    pl = pl.drop_duplicates([c for c in ("PLAYER_ID", "year", "playtype", "Team", "GP", "Poss", "Points") if c in pl])
    out = {}
    def at(pid, y):
        s = f"{int(y) - 1}-{int(y) % 100:02d}"; k = kidx.get(int(pid))
        if k is None or s not in seasons or (only and s != only): return None
        return out.setdefault((k, seasons.index(s)), [0, 0, 0, 0, 0, 0, 0 if int(y) >= 2018 else -1])
    for r in pl.itertuples():
        o = at(r.PLAYER_ID, r.year)
        if o is None: continue
        o[0] += int(r.Poss); o[1] += int(r.Points)
        if r.playtype in SCR: o[2] += int(r.Points)
        if r.playtype in CUT: o[3] += int(r.Points)
    for r in cs.fillna(0).itertuples():
        o = at(r.PLAYER_ID, r.year) if r.PLAYER_ID else None
        if o is not None: o[4] += int(r.CATCH_SHOOT_FG3M); o[5] += int(r.CATCH_SHOOT_FG3A)
    for r in hu.fillna(0).itertuples():
        o = at(r.PLAYER_ID, r.year)
        if o is not None: o[6] = max(o[6], 0) + int(r.SCREEN_ASSISTS)
    return [[k, s] + v for (k, s), v in sorted(out.items(), key=lambda x: (x[0][1], x[0][0]))]


def main():
    data, dist, what = sys.argv[1:4]; src = sys.argv[4] if len(sys.argv) > 4 else RAW
    D = json.load(open(data)); S = D["seasons"]; kidx = {int(p): k for k, p in enumerate(D["ids"])}
    f = os.path.join(dist, "offball.json"); T = json.load(open(f)) if os.path.exists(f) else {"cols": COLS, "rows": []}
    try: pl, cs, hu = (pd.read_csv(f"{src}/{x}", low_memory=False) for x in ("playtype.csv", "tracking/catchshoot.csv", "hustle.csv"))
    except Exception as e: print(f"::warning::off-ball stats not updated ({e})"); return
    if what == "--history": T = {"cols": COLS, "rows": rows(pl, cs, hu, kidx, S)}
    else:
        new, si = rows(pl, cs, hu, kidx, S, what), S.index(what); old = [r for r in T["rows"] if r[1] == si]
        if sum(r[3] for r in new) < sum(r[3] for r in old): print("::warning::off-ball source is behind the saved rows; kept the saved ones")
        else: T["rows"] = [r for r in T["rows"] if r[1] != si] + new
    json.dump(T, open(f, "w"), separators=(",", ":"))
    print(len(T["rows"]), "off-ball rows;", len([r for r in T["rows"] if r[1] == len(S) - 1]), "for", S[-1])


if __name__ == "__main__": main()
