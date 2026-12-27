"""3-point luck check: this season's single-season Chip Equity with 3-point shooting luck taken out. A test output only: the
site's ratings do not use it, and nothing it writes is served by the site.

Each 3-point attempt is worth 3 x (made - the shooter's normal 3P%) points above expectation. Normal 3P% = his makes this
season pulled toward his previous three seasons (250 attempts), those pulled toward the league (200 attempts). Summed by stint
and side, that is the points a lineup scored or allowed through hot or cold 3-point shooting. Taking it out:
  opp    opponents' threes only, in the regression's defense (offense unchanged)
  onoff  both teams' threes, in the regression
  full   both teams' threes, in the regression and the lead margin
The regression is linear, so its change is the same ridge fit on minus the luck points (no prior needed).
Regular season only; playoff stretches are unchanged. The two seasons before this one (for the 3-season window) come from
base/luck3/history.csv.xz (luck by stint) and base/luck3/delta.csv (regression changes).
usage: python update/luck3.py <folder of live play-by-play json> <season>   -> base/luck3/<season>.csv"""
import sys, os, json, glob, shutil, subprocess, tempfile, numpy as np, pandas as pd, scipy.sparse as sp
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")); sys.path.insert(0, ROOT)
import rapm_engine as E
SRC, CUR = sys.argv[1:3]; OUT = os.path.join(ROOT, "base", "luck3"); at = lambda *a: os.path.join(ROOT, *a)
D = json.load(open(at("site/data.json"))); S = D["seasons"]; SI = S.index(CUR); PREV = S[SI - 2:SI]; ids = [int(x) for x in D["ids"]]
KEY = ["game_id", "period", "start_sec", "end_sec", "home_players", "away_players"]


def stints(season):
    d = E.load([at("stints", f"stints_{season}_rs.csv")]); d["game_id"] = d.game_id.str.zfill(10); d["season"] = season
    return d


def shots(src):
    """every regular-season 3-point attempt: game, period, seconds left, team, shooter, made"""
    out = []
    for f in sorted(glob.glob(os.path.join(src, "*.json"))):
        g = json.load(open(f, encoding="utf-8")); g = g.get("game", g); gid = str(g.get("gameId") or os.path.basename(f)[:-5]).zfill(10)
        for a in g["actions"]:
            if a.get("actionType") != "3pt" or a.get("shotResult") not in ("Made", "Missed"): continue
            m, s = a["clock"][2:-1].split("M")
            out.append((gid, int(a["period"]), int(m) * 60 + float(s), int(a["teamId"]), int(a["personId"]), int(a["shotResult"] == "Made")))
    return out


def luck(st, sh):
    """points above expectation from threes, by stint: home side, away side"""
    P, H = D["P"], {}
    for p, s, t, m, a in zip(P["p"], P["s"], P["t"], P["fg3m"], P["fg3a"]):
        if t == 0 and SI - 3 <= s < SI: h = H.setdefault(ids[p], [0, 0]); h[0] += m or 0; h[1] += a or 0
    ix = {}
    for i, (g, p, a, b, h, hp, ap) in enumerate(zip(st.game_id, st.period, st.start_sec, st.end_sec, st.home_team, st.home_players, st.away_players)):
        ix.setdefault((g, p), []).append((a, b, i, int(h), f"-{hp}-", f"-{ap}-"))
    rows = []
    for g, p, t, tm, who, made in sh:
        k = [x for x in ix.get((g, p), []) if x[1] - 0.05 <= t <= x[0] + 0.05]
        w = [x for x in k if f"-{who}-" in (x[4] if tm == x[3] else x[5])] or k
        if not w: continue
        x = min(w, key=lambda x: (x[0] == x[1], abs(x[1] - t)))          # at a substitution, the stint that ends at that moment
        rows.append((x[2], tm == x[3], who, made))
    o = pd.DataFrame(rows, columns=["i", "home", "who", "made"]); lg = o.made.mean(); norm = {}
    for w, g in o.groupby("who").made:
        pm, pa = H.get(w, (0, 0)); prior = (pm + 200 * (lg - 0.015)) / (pa + 200); norm[w] = (g.sum() + 250 * prior) / (len(g) + 250)
    o["d"] = 3 * (o.made - o.who.map(norm)); o["d"] -= o.d.mean(); L = np.zeros((len(st), 2))
    np.add.at(L, (o.i.values, np.where(o.home, 0, 1)), o.d.values)
    print(f"{CUR}: {len(sh)} threes, {len(rows)} placed in a stint, league {lg:.4f}", flush=True)
    return L


def delta(d, end, w, floor, lam):
    """change in the regression rating when the luck points are taken out"""
    idx, _ = E.player_index(d, floor); n = len(idx) + 1; d = d.assign(home_pts=-d.lh, away_pts=-d.la, decay=1.0)
    def solve(X, y, wt, m):
        pen = np.full(X.shape[1], 1.0); pen[:m] = lam
        for j, c in enumerate(E.COVS): pen[m + j] = E.COV_PEN[c]
        pen[m + len(E.COVS):] = 1e-6; W = sp.diags(wt / wt.mean())
        return np.linalg.solve(((X.T @ W @ X) + sp.diags(pen)).toarray(), X.T @ (W @ y))
    b = solve(E.design_net(d, idx), ((d.home_pts - d.away_pts) / d.poss * 100 * d.era).values, d.poss.values, n)
    bo = solve(*E.design_od(d, idx), 2 * n)
    return pd.DataFrame({"player": [int(p) for p in idx], "window_end": end, "w": w, "dr": b[:n - 1], "do": bo[:n - 1], "dd": bo[n:2 * n - 1]})


def main():
    st = stints(CUR); L = luck(st, shots(SRC)); st["lh"], st["la"] = L[:, 0], L[:, 1]
    h = pd.read_csv(os.path.join(OUT, "history.csv.xz"), dtype={"game_id": str}); h["game_id"] = h.game_id.str.zfill(10)
    old = pd.concat([stints(s) for s in PREV], ignore_index=True).merge(h, on=KEY, how="left"); print(f"earlier seasons: {old.lh.notna().sum()} of {len(h)} stints with threes matched")
    df = pd.concat([old, st], ignore_index=True).fillna({"lh": 0.0, "la": 0.0}); df["season_type"] = "rs"
    disp = {w: pd.read_csv(at(f"cepm/disp{w}.csv")) for w in (1, 3)}
    df = E.mark_starters_and_fatigue(df); f = E.back_to_back(df); f = f[~E.garbage_time(f)].copy(); f["era"], _ = E.era_scale(f); T = [pd.read_csv(os.path.join(OUT, "delta.csv"))]
    for w, d in ((1, f[f.season == CUR]), (3, f)):
        c = disp[w][disp[w].window_end == CUR]; T.append(delta(d, CUR, w, min(1000, int(c.poss.min())), float(c["lambda"].iloc[0])))
    T = pd.concat(T, ignore_index=True); tmp = tempfile.mkdtemp(); res = {}
    df.drop(columns=["lh", "la"]).assign(home_pts=df.home_pts - df.lh, away_pts=df.away_pts - df.la).to_pickle(f"{tmp}/adj.pkl")
    for v in ("before", "opp", "onoff", "full"):
        R = os.path.join(tmp, v)
        for d in ("cepm", "load", "site", "playtypes"): os.makedirs(os.path.join(R, d))
        shutil.copy(at("rapm_engine.py"), R); shutil.copy(at("site/data.json"), f"{R}/site"); shutil.copy(at("playtypes/pt_features.csv"), f"{R}/playtypes")
        for x in glob.glob(at("cepm/*.csv")) + glob.glob(at("load/*.*")): shutil.copy(x, os.path.join(R, os.path.relpath(os.path.dirname(x), ROOT)))
        for w in (1, 3):
            a = disp[w].copy(); m = a.merge(T[T.w == w], on=["player", "window_end"], how="left")[["dr", "do", "dd"]].fillna(0)
            if v != "before": a["d_rapm"] += m.dd; a["rapm"] += m.dd if v == "opp" else m.dr
            if v in ("onoff", "full"): a["o_rapm"] += m.do
            a.to_csv(f"{R}/cepm/disp{w}.csv", index=False)
        env = dict(os.environ, STINTS_PKL=f"{tmp}/adj.pkl", LEADBY="b1")
        def go(n):
            r = subprocess.run([sys.executable, n], cwd=f"{R}/load", env=env, capture_output=True, text=True)
            if r.returncode: sys.exit(f"{v} {n}: {r.stderr[-1500:]}")
        if v == "full":
            seas = PREV + [CUR]
            for n in ("margin_attr_od", "def_share", "tm_sums"):
                o = pd.read_csv(f"{R}/load/{n}.csv"); go(n + ".py"); new = pd.read_csv(f"{R}/load/{n}.csv"); keep = ~o.season.isin(seas)
                if "stype" in o: keep |= o.stype == "po"; new = new[new.stype == "rs"]
                pd.concat([o[keep], new[new.season.isin(seas)]], ignore_index=True).to_csv(f"{R}/load/{n}.csv", index=False)
        go("chip_build.py"); O = json.load(open(f"{R}/site/data.json"))
        for k, s, w, o, d, r, rank, poss in O["rw"]["rows"]:
            if w == 1 and s == SI: res.setdefault(k, {"season": CUR, "id": ids[k], "player": D["names"][k], "poss": poss}).update({v: r, f"{v}_off": o, f"{v}_def": d, f"{v}_rank": rank})
    shutil.rmtree(tmp); R = pd.DataFrame(res.values()).sort_values("before", ascending=False); os.makedirs(OUT, exist_ok=True)
    R.to_csv(os.path.join(OUT, f"{CUR}.csv"), index=False); print(R[["player", "before", "opp", "onoff", "full"]].head(12).to_string(index=False))


if __name__ == "__main__": main()
