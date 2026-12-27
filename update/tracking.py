"""Time on the ball and passing for the player pages: dist/tracking.json.

NBA.com player tracking (2013-14 on: touches, time of possession, passes, potential assists), read from the public
per-season tables in github.com/gabriel1200/site_Data. History is already in dist/tracking.json; a daily run refreshes
only the season being played, and keeps the last saved rows if the source can't be read or has gone backwards.

rows: [k, season, type, gp, min, touches, minutes on the ball, dribbles per touch, passes, potential ast, ast, secondary ast, ft ast, ast points]

usage: python update/tracking.py <data.json> <dist> <season>            one season, from the web
       python update/tracking.py <data.json> <dist> --history <clone>   every finished season, from a local clone"""
import io, json, os, sys, urllib.request
import pandas as pd

RAW = "https://raw.githubusercontent.com/gabriel1200/site_Data/master"
COLS = ["k", "s", "t", "gp", "min", "touch", "top", "drib", "pass", "pot", "ast", "sec", "ft", "apts"]


def rows(tc, ps, kidx, si, ty):
    """one season's touches and passing tables -> site rows"""
    ren = {"TOUCHES": "touch", "Time OfPoss": "top", "TIME_OF_POSS": "top", "Avg Drib PerTouch": "drib", "AVG_DRIB_PER_TOUCH": "drib",
           "PassesMade": "pass", "PASSES_MADE": "pass", "PotentialAST": "pot", "POTENTIAL_AST": "pot", "SecondaryAST": "sec", "SECONDARY_AST": "sec",
           "AST PTSCreated": "apts", "AST_PTS_CREATED": "apts", "FT_AST": "ft", "AST": "ast", "GP": "gp", "MIN": "min"}
    tc = tc.rename(columns=ren).drop_duplicates("PLAYER_ID", keep="last"); ps = ps.rename(columns=ren).drop_duplicates("PLAYER_ID", keep="last")
    m = tc[["PLAYER_ID", "gp", "min", "touch", "top", "drib"]].merge(ps.rename(columns={"pass": "npass"})[["PLAYER_ID", "npass", "pot", "ast", "sec", "ft", "apts"]], on="PLAYER_ID").fillna(0)
    out = []
    for r in m.itertuples():
        k = kidx.get(int(r.PLAYER_ID))
        if k is None or r.min <= 0: continue
        out.append([k, si, ty, int(r.gp), round(float(r.min)), int(r.touch), round(float(r.top), 1), round(float(r.drib), 2), int(r.npass),
                    int(r.pot), int(r.ast), int(r.sec), int(r.ft), int(r.apts)])
    return out


def main():
    data, dist, what = sys.argv[1:4]
    D = json.load(open(data)); S = D["seasons"]; kidx = {int(p): k for k, p in enumerate(D["ids"])}
    f = os.path.join(dist, "tracking.json"); T = json.load(open(f)) if os.path.exists(f) else {"cols": COLS, "rows": []}
    if what == "--history":
        c = sys.argv[4]; new = []
        for folder, ty in (("tracking", 0), ("tracking_ps", 1)):
            tc, ps = (pd.read_csv(os.path.join(c, folder, x)) for x in ("touches.csv", "passing.csv"))
            for s in sorted(set(tc.Season) & set(ps.Season)):
                if s in S: new += rows(tc[tc.Season == s], ps[ps.Season == s], kidx, S.index(s), ty)
        T = {"cols": COLS, "rows": new}
    else:
        si = S.index(what); y = int(what[:4]) + 1
        for sub, ty in (("", 0), ("playoffs/", 1)):
            try:
                tc, ps = (pd.read_csv(io.BytesIO(urllib.request.urlopen(f"{RAW}/{y}/{sub}player_tracking/{x}.csv", timeout=60).read())) for x in ("touches", "passing"))
                new = rows(tc, ps, kidx, si, ty)
            except Exception as e:
                if not ty: print(f"::warning::tracking not updated ({e})")
                continue
            old = [r for r in T["rows"] if r[1] == si and r[2] == ty]
            if sum(r[4] for r in new) < sum(r[4] for r in old): print("::warning::tracking source is behind the saved rows; kept the saved ones"); continue
            T["rows"] = [r for r in T["rows"] if not (r[1] == si and r[2] == ty)] + new
    json.dump(T, open(f, "w"), separators=(",", ":"))
    print(len(T["rows"]), "tracking rows;", len([r for r in T["rows"] if r[1] == len(S) - 1]), "for", S[-1])


if __name__ == "__main__":
    main()
