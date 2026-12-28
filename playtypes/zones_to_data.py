"""NBA.com shot zones for the site's shot rates: data.json zn = {cols, rows}, one row per player-season and type (t: 0 regular
season, 1 playoffs): restricted-area and mid-range attempts and makes, and all field-goal attempts.
Rim rate = restricted-area attempts / FGA, mid rate = mid-range attempts / FGA (NBA.com's zones: mid-range is outside the paint).
History: zones.csv.xz, from the shot-chart archive (shufinskiy/nba_data, shotdetail and shotdetail_po, 1996-97 to 2025-26).
The season being played: each shot's location in NBA.com's live play-by-play, sorted into the same zones.
usage (from playtypes/): python zones_to_data.py [<season> <pbp_rs folder> <pbp_po folder>]"""
import glob, json, os, sys
import pandas as pd
COLS = ["ra_a", "ra_m", "mid_a", "mid_m", "fga"]


def zone(a):
    """0 restricted area, 1 mid-range, 2 anything else, from where the shot was taken (tenths of a foot from the rim): inside 4 feet,
    outside the 16-foot-wide paint. On 2025-26 this agrees with NBA.com's shot charts on 99.9% of shots; the feed's own "area" tag puts
    12% more shots in mid-range than the charts do, so it's only used for a shot without a location."""
    if a.get("actionType") == "3pt": return 2
    x, y = a.get("xLegacy"), a.get("yLegacy")
    if x is None or y is None: return {"Restricted Area": 0, "Mid-Range": 1}.get(a.get("area"), 2)
    x, y = float(x), float(y)
    return 0 if x * x + y * y < 1600 else 2 if abs(x) <= 80 and y <= 138 else 1


def live(folder):
    n = {}
    for f in glob.glob(os.path.join(folder, "*.json")):
        for a in json.load(open(f))["game"]["actions"]:
            if a.get("actionType") not in ("2pt", "3pt") or not a.get("personId"): continue
            v = n.setdefault(int(a["personId"]), [0] * 5); z = zone(a); made = a.get("shotResult") == "Made"
            v[4] += 1
            if z < 2: v[2 * z] += 1; v[2 * z + 1] += made
    return n


if __name__ == "__main__":
    Z = pd.read_csv("zones.csv.xz")
    if len(sys.argv) > 1:
        cur = sys.argv[1]; Z = Z[Z.season != cur]; new = [[p, cur, t, *v] for t, d in enumerate(sys.argv[2:4]) for p, v in live(d).items()]
        if new: Z = pd.concat([Z, pd.DataFrame(new, columns=["p", "season", "t", *COLS])], ignore_index=True)
        print(f"{cur}: {len(new)} player rows, {sum(r[-1] for r in new)} shots, {100 * sum(r[3] for r in new) / max(1, sum(r[-1] for r in new)):.1f}% restricted area, {100 * sum(r[5] for r in new) / max(1, sum(r[-1] for r in new)):.1f}% mid-range")
    D = json.load(open("../site/data.json")); SI = {s: i for i, s in enumerate(D["seasons"])}; kOf = {int(p): k for k, p in enumerate(D["ids"])}
    rows = [[kOf[p], SI[s], t, *map(int, v)] for p, s, t, *v in Z[["p", "season", "t", *COLS]].itertuples(index=False) if p in kOf and s in SI]
    D["zn"] = {"cols": ["k", "s", "t", *COLS], "rows": rows}
    json.dump(D, open("../site/data.json", "w"), separators=(",", ":"), allow_nan=False); print(len(rows), "shot-zone rows")
