"""3-point luck (1.3): takes hot and cold 3-point shooting out of the on/off part of Chip Equity.

Each 3-point attempt is worth 3 x (made - the shooter's normal 3P%) points above expectation. Normal 3P% = his makes that
season pulled toward his previous three seasons (250 attempts), those pulled toward the league (200 attempts, 1.5 points below
average). Summed by stint and side, that is the points a lineup scored or allowed through 3-point luck, for both teams.
The regression is linear, so the change in a rating is the same ridge fit on minus the luck points (the box prior cancels).
Regular season only; playoff stretches and lead margin are unchanged, and so are the game picks and the playoff series model.

base/luck3/delta.csv.xz        change by player and window (w = 1 or 3 seasons, or a decade), history
base/luck3/<season>.csv.xz     luck points by stint (home, away), same rows as base/stints/stints_<season>_rs.csv.xz, for the
                               windows that reach into the season being played
load/luck3.csv                 history + the season being played; load/chip_build.py adds it to the regression ratings
usage: python update/luck3.py <folder of live play-by-play json> <season>     (update/run.py; history: update/luck3_history.py)"""
import sys, os, json, glob, numpy as np, pandas as pd, scipy.sparse as sp
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")); sys.path.insert(0, ROOT)
import rapm_engine as E
BASE = os.path.join(ROOT, "base", "luck3"); at = lambda *a: os.path.join(ROOT, *a)
FLOOR = 1000                                      # possessions to get his own column, as in the rating fits
DECADES = {"dec1990": ("1996-97", "1999-00"), "dec2000": ("2000-01", "2009-10"), "dec2010": ("2010-11", "2019-20"), "dec2020": ("2020-21", None)}


def shots_live(folder):
    """every 3-point attempt in the live files: game, period, seconds left, team, shooter, made"""
    out = []
    for f in sorted(glob.glob(os.path.join(folder, "*.json"))):
        with open(f, encoding="utf-8") as fh: g = json.load(fh)["game"]
        gid = str(g.get("gameId") or os.path.basename(f)[:-5]).zfill(10)
        for a in g["actions"]:
            if a.get("actionType") != "3pt" or a.get("shotResult") not in ("Made", "Missed"): continue
            m, s = a["clock"][2:-1].split("M")
            out.append((gid, int(a["period"]), int(m) * 60 + float(s), int(a["teamId"]), int(a["personId"]), int(a["shotResult"] == "Made")))
    return out


def luck(st, sh, D, season):
    """points above expectation from threes, by stint: home side, away side"""
    P, H, si = D["P"], {}, D["seasons"].index(season)
    for p, s, t, m, a in zip(P["p"], P["s"], P["t"], P["fg3m"], P["fg3a"]):
        if t == 0 and si - 3 <= s < si: h = H.setdefault(int(D["ids"][p]), [0, 0]); h[0] += m or 0; h[1] += a or 0
    ix = {}
    for i, (g, p, a, b, h, hp, ap) in enumerate(zip(st.game_id.astype(str).str.zfill(10), st.period, st.start_sec, st.end_sec, st.home_team, st.home_players, st.away_players)):
        ix.setdefault((g, int(p)), []).append((a, b, i, int(h), f"-{hp}-", f"-{ap}-"))
    rows = []
    for g, p, t, tm, who, made in sh:
        k = [x for x in ix.get((g, p), []) if x[1] - 0.05 <= t <= x[0] + 0.05]
        w = [x for x in k if f"-{who}-" in (x[4] if tm == x[3] else x[5])] or k
        if not w: continue
        x = min(w, key=lambda x: (x[0] == x[1], abs(x[1] - t)))          # at a substitution, the stint that ends at that moment
        rows.append((x[2], tm == x[3], who, made))
    L = np.zeros((len(st), 2))
    if not rows: return L
    o = pd.DataFrame(rows, columns=["i", "home", "who", "made"]); lg = o.made.mean(); norm = {}
    for w, g in o.groupby("who").made:
        pm, pa = H.get(w, (0, 0)); prior = (pm + 200 * (lg - 0.015)) / (pa + 200); norm[w] = (g.sum() + 250 * prior) / (len(g) + 250)
    o["d"] = 3 * (o.made - o.who.map(norm)); o["d"] -= o.d.mean()
    np.add.at(L, (o.i.values, np.where(o.home, 0, 1)), o.d.values)
    print(f"{season}: {len(sh)} threes, {len(rows) / len(sh):.1%} placed in a stint, league {lg:.4f}", flush=True)
    if len(rows) < 0.95 * len(sh): sys.exit(f"{season}: too many threes without a stint")
    return L


def prepare(d):
    """the regression's rows: every stint with its luck points (lh, la), garbage time out"""
    d = d[(d.home_poss + d.away_poss) > 0].copy(); d["poss"] = (d.home_poss + d.away_poss) / 2; d["secs"] = (d.start_sec - d.end_sec).clip(lower=0)
    d = E.back_to_back(E.mark_starters_and_fatigue(d)); d = d[~E.garbage_time(d)].copy(); d["era"], _ = E.era_scale(d); d["decay"] = 1.0
    return d


def delta(d, end, w, lam, floor=FLOOR):
    """change in the regression rating (total, offense, defense) when the luck points are taken out"""
    idx, _ = E.player_index(d, floor); n = len(idx) + 1; d = d.assign(home_pts=-d.lh, away_pts=-d.la)
    def solve(X, y, wt, m):
        pen = np.full(X.shape[1], 1.0); pen[:m] = lam
        for j, c in enumerate(E.COVS): pen[m + j] = E.COV_PEN[c]
        pen[m + len(E.COVS):] = 1e-6; W = sp.diags(wt / wt.mean())
        return np.linalg.solve(((X.T @ W @ X) + sp.diags(pen)).toarray(), X.T @ (W @ y))
    b = solve(E.design_net(d, idx), ((d.home_pts - d.away_pts) / d.poss * 100 * d.era).values, d.poss.values, n); bo = solve(*E.design_od(d, idx), 2 * n)
    return pd.DataFrame({"player": [int(p) for p in idx], "window_end": end, "w": str(w), "dr": b[:n - 1], "do": bo[:n - 1], "dd": bo[n:2 * n - 1]}).round(4)


def main():
    src, cur = sys.argv[1:3]
    with open(at("site/data.json")) as fh: D = json.load(fh)
    S = D["seasons"]; ci = S.index(cur); first = S.index(DECADES["dec2020"][0]); parts = []
    for s in S[first:ci]:                                       # earlier seasons of the decade: saved luck points
        x = pd.read_csv(at("base", "stints", f"stints_{s}_rs.csv.xz"), dtype={"game_id": str}); k = pd.read_csv(os.path.join(BASE, f"{s}.csv.xz"))
        if len(k) != len(x): sys.exit(f"base/luck3/{s}.csv.xz does not match its stints")
        parts.append(x.assign(season=s, lh=k.lh.values, la=k.la.values))
    x = pd.read_csv(at("stints", f"stints_{cur}_rs.csv"), dtype={"game_id": str}); L = luck(x, shots_live(src), D, cur)
    pd.DataFrame(L, columns=["lh", "la"]).round(2).to_csv(at("load", "luck3_stints.csv"), index=False)       # kept in base/ when the season ends
    d = prepare(pd.concat(parts + [x.assign(season=cur, lh=L[:, 0], la=L[:, 1])], ignore_index=True)); out = []
    for w, seas in ((1, S[ci:ci + 1]), (3, S[ci - 2:ci + 1])):
        r = pd.read_csv(at(f"cepm/disp{w}.csv")); r = r[r.window_end == cur]
        out.append(delta(d[d.season.isin(seas)], cur, w, float(r["lambda"].iloc[0]), min(FLOOR, int(r.poss.min()))))
    out.append(delta(d, cur, "dec2020", float(pd.read_csv(at("cepm/ddec2020.csv"))["lambda"].iloc[0])))
    h = pd.read_csv(os.path.join(BASE, "delta.csv.xz"), dtype={"w": str}); h = h[~((h.window_end == cur) | (h.w == "dec2020"))]
    pd.concat([h] + out, ignore_index=True).to_csv(at("load", "luck3.csv"), index=False)
    print(f"{cur}: changes for {len(out[0])} players, average size {out[0].dr.abs().mean():.2f} (1 season), {out[1].dr.abs().mean():.2f} (3 seasons)")


if __name__ == "__main__": main()
