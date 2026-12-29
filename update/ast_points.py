"""Points from made shots he assisted (2 or 3 each, no free throws), for the compare page: dist/ast_points.json,
rows [k, season, type, points]. History (2000-01 on) is already in the file; a daily run replaces only the season being played,
from NBA.com's live play-by-play.
usage: python update/ast_points.py <data.json> <dist> <season> <pbp_rs folder> <pbp_po folder>"""
import glob, json, os, sys


def count(actions, n=None):
    """{player id: points}, adding to n"""
    n = {} if n is None else n
    for a in actions:
        kind, p = a.get("actionType"), a.get("assistPersonId")
        if kind in ("2pt", "3pt") and a.get("shotResult") == "Made" and p and p == p: n[int(p)] = n.get(int(p), 0) + int(kind[0])
    return n


def main():
    data, dist, cur, *folders = sys.argv[1:]
    D = json.load(open(data)); si = D["seasons"].index(cur); kidx = {int(p): k for k, p in enumerate(D["ids"])}
    f = os.path.join(dist, "ast_points.json"); rows = json.load(open(f))
    for t, folder in enumerate(folders[:2]):
        n = {}
        for g in glob.glob(os.path.join(folder, "*.json")): count(json.load(open(g))["game"]["actions"], n)
        if n: rows = [r for r in rows if not (r[1] == si and r[2] == t)] + [[kidx[p], si, t, v] for p, v in sorted(n.items()) if p in kidx]
    json.dump(rows, open(f, "w"), separators=(",", ":"))
    print(f"{cur}: assist points for {sum(r[1] == si for r in rows)} player rows, {sum(r[3] for r in rows if r[1] == si)} points")


if __name__ == "__main__":
    main()
