"""Title odds for every postseason since 1997, made as if the results were unknown, and where the real champion ranked.

Each season's bracket is played out exactly (every path to the title, not a simulation) with the series model:
  inputs   regular season only, with who's playing = the roster of the last 15 games ("late"); nothing from that postseason
  weights  the matchup page's (site/model.js PARAMS), one set for every year
  bracket  the real one; home court to the better record (none in 2020)
Output: the champion's rank each year and how often he was in the top 1, 3, 5 and 6.

usage: node export_series.js, then python champions.py"""
import json, math
import numpy as np

COLS = ["srs", "t3", "late", "luck"]
SITE = np.array([0.74, 0.48, 0.26, 0.26])          # site/model.js PARAMS: wNet, wTop, wAv, wLuck
HCA, SIGMA = 2.5, 12.0
cdf = lambda z: 0.5 * math.erfc(-z / math.sqrt(2))
num = lambda v: np.nan if v is None else float(v)


def series_p(m, home, need):
    """chance the first team wins; home: 1 it hosts first, -1 the other team does, 0 neutral"""
    hosts = (1, 2, 5, 7) if need == 4 else (1, 2, 5)
    win = {h: cdf((m + HCA * home * h) / SIGMA) for h in (1, -1)}
    f = {(a, b): 1.0 if a == need else 0.0 for a in range(need + 1) for b in range(need + 1) if need in (a, b)}
    for a in range(need - 1, -1, -1):
        for b in range(need - 1, -1, -1):
            p = win[1 if a + b + 1 in hosts else -1]
            f[a, b] = p * f[a + 1, b] + (1 - p) * f[a, b + 1]
    return f[0, 0]


def main():
    R = json.load(open("series2.json")); T = {}
    for r in R:
        for x, ab in (("A", r["w"]), ("B", r["l"])):
            T[r["s"], ab] = dict(f=np.array([num(r[c + x]) for c in COLS]), pace=r["pace" + x], wp=r["wp" + x], net=r["net" + x])
    REAL = {(r["s"], r["w"], r["l"]): {"A": 1, "B": -1, "N": 0}[r["home"]] for r in R}      # who really had home court in the series that were played
    row = lambda s, a, b: np.nan_to_num(T[s, a]["f"] - T[s, b]["f"]) * (T[s, a]["pace"] + T[s, b]["pace"]) / 200

    def home(s, a, b):
        if s == "2019-20": return 0
        if (s, a, b) in REAL: return REAL[s, a, b]
        if (s, b, a) in REAL: return -REAL[s, b, a]
        A, B = T[s, a], T[s, b]
        return 1 if (A["wp"], A["net"]) >= (B["wp"], B["net"]) else -1
    need = lambda s, rd: 3 if rd == 1 and int(s[:4]) <= 2001 else 4
    ranks = []
    for s in sorted({r["s"] for r in R}):
        Q = [r for r in R if r["s"] == s]

        def play(r):          # {team: chance to come out of this spot in the bracket}
            sides = [{t: 1.0} if r["round"] == 1 else play(next(q for q in Q if q["round"] == r["round"] - 1 and q["w"] == t)) for t in (r["w"], r["l"])]
            o = {}
            for a, pa in sides[0].items():
                for b, pb in sides[1].items():
                    p = series_p(SITE @ row(s, a, b), home(s, a, b), need(s, r["round"])); o[a] = o.get(a, 0) + pa * pb * p; o[b] = o.get(b, 0) + pa * pb * (1 - p)
            return o
        F = next(r for r in Q if r["round"] == 4); P = play(F); order = sorted(P, key=lambda t: -P[t]); ranks.append(order.index(F["w"]) + 1)
        print(int(s[:4]) + 1, f"champion {F['w']} ranked {ranks[-1]} ({P[F['w']]:.0%})  |", ", ".join(f"{t} {P[t]:.0%}" for t in order[:6]))
    print(f"{len(ranks)} titles: " + ", ".join(f"top {k}: {sum(x <= k for x in ranks)}" for k in (1, 3, 5, 6)))


if __name__ == "__main__":
    main()
