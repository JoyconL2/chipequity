"""Monthly data check: every lineup stint the ratings are built on, 1996-97 to the season being played.

usage: python update/validate.py [live folder, e.g. live]
Finished seasons are read from base/. The season being played is built fresh from the play-by-play files the daily
update has already downloaded (<live>/<season>/), so nothing is downloaded and the site isn't touched.
Exits 1 if anything fails (.github/workflows/validate.yml runs it on the 1st of each month)."""
import glob, json, lzma, os, subprocess, sys, tempfile
import numpy as np, pandas as pd
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

MISSING = {}                                            # "<season> <rs|po>": finished games with no readable play-by-play at the source (none)
# share of periods whose possession counts are 2+ apart: normally under 2%. In these NBA.com logged some plays out of order
# (2017-18: early in the season)
UNEVEN = {"2017-18 rs": 0.06, "1997-98 po": 0.035, "2000-01 po": 0.04}
LOPSIDED = {"0049700045"}                               # one quarter logged out of order at the source (Hornets-Bulls, May 6, 1998)
GAMES = {"1998-99": 725, "2011-12": 990, "2012-13": 1229, "2019-20": 1059, "2020-21": 1080}
full_season = lambda s: GAMES.get(s, 1189 if s < "2004-05" else 1230)


def check_stints(d, uneven=0.02):
    """{check: (passed, detail)} for one season's stints"""
    out = {}; say = lambda k, ok, x: out.__setitem__(k, (bool(ok), x))
    d = d.reset_index(drop=True); H, A = d.home_players.str.split("-"), d.away_players.str.split("-")
    n = sum(len(set(h)) != 5 or len(set(a)) != 5 or bool(set(h) & set(a)) or "0" in h + a for h, a in zip(H, A))
    say("five players a side", n == 0, f"{n} bad stints")
    num = ["start_sec", "end_sec", "home_poss", "away_poss", "home_pts", "away_pts", "start_margin"]
    n = int((d[num].isna().any(axis=1) | (d[num[:-1]] < 0).any(axis=1)).sum()); say("no blank or negative numbers", n == 0, f"{n} bad stints")
    sec = d.start_sec - d.end_sec; k = [d.game_id, d.period]
    per = sec.groupby(k).sum(); want = np.where(per.index.get_level_values(1) <= 4, 720, 300)
    jump = (d.end_sec.groupby(k).shift() - d.start_sec).abs() > 0.5
    n = int((abs(per - want) > 0.5).sum() + jump.sum() + (sec < 0).sum()); say("clock adds up", n == 0, f"{n} problems in {len(per)} periods")
    dm = d.home_pts - d.away_pts; n = int((dm.groupby(d.game_id).cumsum() - dm != d.start_margin).sum()); say("running score", n == 0, f"{n} bad stints")
    g = d.groupby("game_id")[["home_pts", "away_pts"]].sum(); t = [x for x in g.index[g.home_pts == g.away_pts] ]
    say("every game has a winner", not t, f"{len(t)} tied {t[:5]}")
    q = d.groupby(["game_id", "period"])[["home_poss", "away_poss"]].sum(); gap = (q.home_poss - q.away_poss).abs()
    say("possessions alternate", (gap >= 2).mean() < uneven and gap.drop(list(LOPSIDED), level=0, errors="ignore").max() <= 5, f"{100 * (gap >= 2).mean():.2f}% of periods off by 2+, worst {int(gap.max())}")
    w = (q.home_poss - q.away_poss).groupby("game_id").sum().abs(); b = sum(x not in LOPSIDED for x in w.index[w > 7]); say("no lopsided game", b == 0, f"{b} games")
    z = d[(sec == 0) & (d.start_sec >= np.where(d.period <= 4, 720, 300))]; n = int((z.home_poss + z.away_poss).sum())
    say("no possession before the clock starts", n <= 0.001 * (d.home_poss + d.away_poss).sum(), f"{n} possessions")
    pace = (d.home_poss + d.away_poss).groupby(d.game_id).sum() / 2 / (sec.groupby(d.game_id).sum() / 2880)
    n = int(((pace < 70) | (pace > 130)).sum()); say("pace in range", n == 0, f"{pace.mean():.1f} a game, {n} outside 70-130")
    return out


def check_site(d, D, season, t):
    """stints against the site's own player and team rows"""
    out = {}; si = D["seasons"].index(season); T, P = D["T"], D["P"]; tid = D["teamIds"]
    g = d.groupby("game_id").agg(h=("home_team", "first"), a=("away_team", "first"), hp=("home_pts", "sum"), ap=("away_pts", "sum"))
    g = g[g.hp != g.ap]; W = pd.concat([pd.Series(np.where(g.hp > g.ap, g.h, g.a)).value_counts().rename("w"), pd.Series(np.where(g.hp > g.ap, g.a, g.h)).value_counts().rename("l")], axis=1).fillna(0)
    rows = [i for i in range(len(T["a"])) if T["s"][i] == si and T["t"][i] == t]
    miss = MISSING.get(f"{season} {'po' if t else 'rs'}", 0)
    off = {D["abbrs"][T["a"][i]]: (T["w"][i], T["l"][i]) for i in rows if int(tid[T["a"][i]]) in W.index
           and (int(W.w[int(tid[T["a"][i]])]), int(W.l[int(tid[T["a"][i]])])) != (T["w"][i], T["l"][i])}
    out["team records"] = (len(off) <= 2 * miss, f"{len(off)} teams differ ({miss} games without play-by-play) {dict(list(off.items())[:6]) if len(off) > 2 * miss else ''}")
    o, f = sum(T["op"][i] or 0 for i in rows), sum(T["dp"][i] or 0 for i in rows)
    if o and f: out["team offense = defense possessions"] = (abs(o / f - 1) < 0.0015, f"ratio {o / f:.4f}")
    pl = np.array([h.split("-") + a.split("-") for h, a in zip(d.home_players, d.away_players)]).astype(int); sec = (d.start_sec - d.end_sec).values
    L = pd.Series(np.repeat(sec, 10)).groupby(pl.ravel()).sum()
    X = pd.Series({}, dtype=float); r = [i for i in range(len(P["p"])) if P["s"][i] == si and P["t"][i] == t]
    if r: X = pd.Series([P["sec"][i] for i in r], index=[int(D["ids"][P["p"][i]]) for i in r]).groupby(level=0).sum()
    both = pd.concat([X.rename("b"), L.rename("a")], axis=1).reindex(X.index).fillna(0); pct = 100 * (both.a - both.b).abs().sum() / max(both.a.sum(), 1)
    out["player minutes"] = (pct < 0.75 + 130 * miss / max(len(g), 1), f"{pct:.2f}% apart")     # players the site lists
    return out


def current(live):
    """stints and site rows for the season being played, built the way the daily update builds them"""
    sys.path.insert(0, os.path.join(ROOT, "update")); import run as U
    D = json.load(lzma.open(os.path.join(ROOT, "base", "data.json.xz"))); cur = U.next_season(D["seasons"][-1]); wd = os.path.join(ROOT, live, cur)
    if not os.path.exists(os.path.join(wd, "games.csv")): return cur, None, {}, None
    tmp = tempfile.mkdtemp(); base = os.path.join(tmp, "base.json"); json.dump(D, open(base, "w")); S = {}
    py = lambda cwd, *a: subprocess.run([sys.executable, *a], cwd=os.path.join(ROOT, cwd), check=True)
    w = os.path.join(tmp, "wd"); os.makedirs(w)
    for f in ("games.csv", "names.json"):
        if os.path.exists(os.path.join(wd, f)): open(os.path.join(w, f), "w").write(open(os.path.join(wd, f)).read())
    for st in ("rs", "po"):
        src = os.path.join(wd, f"pbp_{st}")
        if not glob.glob(os.path.join(src, "*.json")): continue
        f = os.path.join(w, f"stints_{cur}_{st}.csv")
        py("stintbuild", "build_live_json.py", src, cur, st, f, os.path.join(tmp, f"bg_{st}.csv")); py("stintbuild", "box_from_live.py", src, cur, st, os.path.join(w, f"box_{cur}_{st}.csv"))
        S[st] = pd.read_csv(f, dtype={"game_id": str})
    py(".", "update/add_season.py", base, cur, w, os.path.join(tmp, "data.json"))
    return cur, json.load(open(os.path.join(tmp, "data.json"))), S, pd.read_csv(os.path.join(wd, "games.csv"), dtype={"gid": str})


def check_scores(d, G):
    """this season: every finished game is in, with NBA.com's own final score"""
    g = d.groupby("game_id")[["home_pts", "away_pts"]].sum(); G = G.set_index("gid"); no = [x for x in G.index if x not in g.index]
    j = G.join(g, how="inner"); bad = list(j.index[(j.hp != j.home_pts) | (j.ap != j.away_pts)])
    return {"every finished game is in": (not no, f"{len(g)} of {len(G)} {no[:5]}"), "final scores match NBA.com": (not bad, f"{len(bad)} differ " + ", ".join(f"{x} ({j.home_pts[x]}-{j.away_pts[x]} in our data, {j.hp[x]}-{j.ap[x]} official)" for x in bad[:5]))}


def main():
    res = []                                            # (season type, check, passed, detail)
    D = json.load(lzma.open(os.path.join(ROOT, "base", "data.json.xz"))); n_games = n_st = 0
    def add(s, st, r):
        for k, (ok, x) in r.items(): res.append((f"{s} {st}", k, ok, x))
    for s in D["seasons"]:
        for t, st in enumerate(("rs", "po")):
            f = next((p for p in (os.path.join(ROOT, "base", x, f"stints_{s}_{st}.csv.xz") for x in ("stints", "stints_hist")) if os.path.exists(p)), None)
            if not f:
                if s >= "1996-97" and st == "rs": res.append((f"{s} {st}", "stints file", False, "not found"))
                continue
            d = pd.read_csv(f, dtype={"game_id": str}); n_games += d.game_id.nunique(); n_st += len(d); add(s, st, check_stints(d, UNEVEN.get(f"{s} {st}", 0.02))); add(s, st, check_site(d, D, s, t))
            if st == "rs":
                want = full_season(s) - MISSING.get(f"{s} rs", 0); add(s, st, {"games": (d.game_id.nunique() == want, f"{d.game_id.nunique()} of {want}")})
    cur, C, S, G = current(sys.argv[1] if len(sys.argv) > 1 else "live")
    if C is None: print(f"::warning::{cur}: no downloaded games to check")
    for st, d in S.items():
        n_games += d.game_id.nunique(); n_st += len(d); add(cur, st, check_stints(d)); add(cur, st, check_site(d, C, cur, int(st == "po"))); add(cur, st, check_scores(d, G[G.stype == st]))
    bad = [r for r in res if not r[2]]
    md = [f"## Data check: {'all clear' if not bad else f'{len(bad)} problem' + 's' * (len(bad) > 1)}", "", f"{n_games:,} games and {n_st:,} stints, {res[0][0][:7]} to {cur if S else D['seasons'][-1]}. {len(res) - len(bad)} of {len(res)} checks passed.", ""]
    if bad: md += ["| Season | Check | Found |", "|---|---|---|", *[f"| {a} | {b} | {x} |" for a, b, _, x in bad], ""]
    if S: md += [f"### {cur}", "", "| Check | Result | |", "|---|---|---|", *[f"| {b} ({a[-2:]}) | {'pass' if ok else 'FAIL'} | {x} |" for a, b, ok, x in res if a.startswith(cur)]]
    print("\n".join(md))
    if os.environ.get("GITHUB_STEP_SUMMARY"): open(os.environ["GITHUB_STEP_SUMMARY"], "a").write("\n".join(md) + "\n")
    for a, b, _, x in bad: print(f"::error::{a}: {b}: {x}")
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()
