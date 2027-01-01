"""How much should a single season lean on the three-year number? One season per run.
Ratings are rebuilt from part of a season's regular-season games (box scores, regression, lead margin, three-year window: the
held-out games are in none of them; no playoffs of that season, no 3-point luck or play-type term) at every weight B, then
scored on lineups in (a) the held-out games, (b) that season's playoffs, (c) next regular season.
usage: steady.py <repo> <season> <raw dir> <out dir> [variants]"""
import sys, os, glob, json, shutil, subprocess, pickle, numpy as np, pandas as pd
R, S, RAW, OUT = sys.argv[1:5]; VAR = sys.argv[5].split(",") if len(sys.argv) > 5 else ["q0", "q1", "q2", "q3", "h0", "h1", "full"]
R, RAW, OUT = map(os.path.abspath, (R, RAW, OUT)); os.makedirs(OUT, exist_ok=True); sys.path[:0] = [R + "/update", R + "/stintbuild", R]; os.chdir(R)
import run as U, rapm_engine as E
ALL = [f"{y}-{str(y + 1)[-2:]}" for y in range(1996, 2026)]; I = ALL.index(S); USE = ALL[I - 2:I + 1]; PY = sys.executable; BS = [round(.1 * i, 1) for i in range(11)]; REP = -1.5
def sh(a, cwd, env=None):
    r = subprocess.run(a, cwd=os.path.join(R, cwd), env=dict(os.environ, **(env or {})), capture_output=True, text=True)
    if r.returncode: print("FAIL", a, r.stdout[-800:], r.stderr[-2500:]); sys.exit(1)
def st(s, t):
    f = next((p for x in ("stints", "stints_hist") for p in [f"base/{x}/stints_{s}_{t}.csv.xz"] if os.path.exists(p)), None); return pd.read_csv(f, dtype={"game_id": str}) if f else None
cur = st(S, "rs"); cur["g"] = cur.game_id.str.zfill(10); gs = list(cur.drop_duplicates("g").sort_values(["game_date", "g"]).g); GRP = {g: i % 4 for i, g in enumerate(gs)}
# ---- box totals by quarter of the games (they add up)
Y = S[:4]
if S < "2025":
    raw = pd.read_csv(f"{RAW}/nbastats_{Y}.csv", dtype=str, keep_default_na=False); sd = pd.read_csv(f"{RAW}/shotdetail_{Y}.csv", dtype=str, keep_default_na=False)
    a, b = raw.GAME_ID.str.zfill(10).map(GRP), sd.GAME_ID.str.zfill(10).map(GRP)
    for q in range(4):
        raw[a == q].to_csv(f"{OUT}/r.csv", index=False); sd[b == q].to_csv(f"{OUT}/s.csv", index=False); sh([PY, "box_from_pbp.py", f"{OUT}/r.csv", f"{OUT}/s.csv", S, "rs", f"{OUT}/box{q}.csv"], "stintbuild")
    del raw, sd
else:
    import build_live as L
    raw = pd.read_csv(f"{RAW}/cdnnba_{Y}.csv", dtype=str, keep_default_na=False); c = list(raw.columns)
    for g, x in raw.groupby("gameId"):
        i = str(g).zfill(10)
        if i not in GRP: continue
        os.makedirs(f"{OUT}/js{GRP[i]}", exist_ok=True); A = [{k: v for k, v in ((k, L.conv(k, v)) for k, v in zip(c, r) if k != "gameId") if v is not None} for r in x.itertuples(index=False, name=None)]
        json.dump({"game": {"gameId": i, "actions": A}}, open(f"{OUT}/js{GRP[i]}/playbyplay_{i}.json", "w"))
    for q in range(4): sh([PY, "box_from_live.py", f"{OUT}/js{q}", S, "rs", f"{OUT}/box{q}.csv"], "stintbuild"); shutil.rmtree(f"{OUT}/js{q}")
BOX = [pd.read_csv(f"{OUT}/box{q}.csv") for q in range(4)]; [os.remove(f) for f in glob.glob(f"{OUT}/*.csv")]; print("box done", flush=True)
def clean(d):
    f = f"{OUT}/t.csv"; d.drop(columns="g", errors="ignore").to_csv(f, index=False); d = E.back_to_back(E.mark_starters_and_fatigue(E.load([f]))); os.remove(f); return d[~E.garbage_time(d)]
full = clean(cur); full["g"] = full.game_id.astype(str).str.zfill(10); tests = {"po": clean(st(S, "po"))}
if I + 1 < len(ALL): tests["next"] = clean(st(ALL[I + 1], "rs"))
res = []; teams = []
def score(name, var, d, val):
    """weighted sums for margin per 100 ~ a + c x (home five - away five), and each team's own average"""
    P = [d[c].str.split("-", expand=True).astype(int).values for c in ("home_players", "away_players")]; y = ((d.home_pts - d.away_pts) / d.poss * 100).values; w = d.poss.values
    M = pd.DataFrame(val); ix = M.index
    for b in BS:
        v = M[b].to_dict(); f = np.vectorize(lambda p: v.get(p, REP)); x = f(P[0]).sum(1) - f(P[1]).sum(1)
        res.append((S, var, name, b, w.sum(), (w * x).sum(), (w * y).sum(), (w * x * x).sum(), (w * x * y).sum(), (w * y * y).sum()))
        t = pd.concat([pd.DataFrame(dict(t=d.home_team.values, w=w, x=x * w, y=y * w)), pd.DataFrame(dict(t=d.away_team.values, w=w, x=-x * w, y=-y * w))]).groupby("t").sum()
        teams.extend((S, var, name, b, int(k), r.w, r.x / r.w, r.y / r.w) for k, r in t.iterrows())
SRC = open("load/chip_build.py").read(); SRC = SRC[:SRC.index("MINP = {2")]
for var in VAR:
    tr = {"full": {0, 1, 2, 3}, "h0": {0, 2}, "h1": {1, 3}, **{f"q{q}": {0, 1, 2, 3} - {q} for q in range(4)}}[var]
    [os.remove(f) for f in glob.glob("stints/*.csv") + glob.glob("rapm_out/stints_*.pkl")]; U.BASE = R + "/base"; U.restore_base(); [os.remove(f) for f in glob.glob("stints/*.csv")]; shutil.copy("site/data_base.json", "site/data.json")
    l = pd.read_csv("base/luck3/delta.csv.xz", dtype={"w": str}); l[l.window_end != S].to_csv("load/luck3.csv", index=False)
    for s in USE[:2]:
        for t in ("rs", "po"): st(s, t).to_csv(f"stints/stints_{s}_{t}.csv", index=False)
    cur[cur.g.map(GRP).isin(tr)].drop(columns="g").to_csv(f"stints/stints_{S}_rs.csv", index=False)
    b = pd.concat([BOX[q] for q in tr]).fillna(0); b.groupby(["EntityId", "TeamId", "Season", "season_type"], as_index=False).sum().to_csv("box_tmp.csv", index=False)
    sh([PY, "update/features_season.py", "box_tmp.csv", S, "mymodel/features_rs.csv"], ".")
    for s in ("box_prior", "split_priors", "box_prior1"): sh([PY, s + ".py"], "cepm", {"ONLY_END": S} if s != "split_priors" else {})
    for w in (1, 3):
        lam = pd.read_csv(f"cepm/disp{w}.csv").query("window_end == @S")["lambda"].iloc[0]
        sh([PY, "../rapm_engine.py", "../stints/stints_*.csv", "--cache", "../rapm_out/stints_all.pkl", "--window", str(w), "--prior", f"prior_w{w}.csv", "--lam", str(lam), "--min-poss", "250", "--decay", "1", "--only-end", S, "--out", f"new_disp{w}.csv"], "cepm"); U.merge_rows(f"cepm/disp{w}.csv", f"cepm/new_disp{w}.csv", S, "window_end")
    f = pd.read_pickle("rapm_out/stints_all.pkl"); f[f.season == S].to_pickle("rapm_out/stints_cur.pkl"); del f
    for n in ("margin_attr_od", "tm_sums", "comp_share", "def_share"):
        old = pd.read_csv(f"load/{n}.csv"); sh([PY, n + ".py"], "load", {"STINTS_PKL": "../rapm_out/stints_cur.pkl", "LEADBY": "b1"}); new = pd.read_csv(f"load/{n}.csv"); pd.concat([old[old.season != S], new[new.season == S]]).to_csv(f"load/{n}.csv", index=False)
    for n in ("po_lead", "po_def"): x = pd.read_csv(f"load/{n}.csv"); x[x.season != S].to_csv(f"load/{n}.csv", index=False)
    os.chdir("load"); G = {}; exec(compile(SRC, "chip", "exec"), G); os.chdir(R); G["PTZ"] = {}; si = G["SI"][S]; G["PCV"] = {k: v for k, v in G["PCV"].items() if k[1] != si}
    d1 = G["disp"][1]; d1 = d1[d1.window_end == S]; V = {b_: {} for b_ in BS}
    for p, r, o, dd in zip(d1.player, d1.rapm, d1.o_rapm, d1.d_rapm):
        for b_ in BS:
            v = G["value"](int(p), si, 1, r, o, dd, b_)
            if v is not None: V[b_][int(p)] = v[0]
    pickle.dump(V, open(f"{OUT}/V_{S}_{var}.pkl", "wb"))
    if var == "full":
        for n, d in tests.items(): score(n, var, d, V)
    else: score("held", var, full[~full.g.map(GRP).isin(tr)], V)
    print(S, var, len(V[0.0]), "players", flush=True)
pd.DataFrame(res, columns=["S", "var", "test", "B", "w", "wx", "wy", "wxx", "wxy", "wyy"]).to_csv(f"{OUT}/res_{S}.csv", index=False)
pd.DataFrame(teams, columns=["S", "var", "test", "B", "team", "w", "x", "y"]).to_csv(f"{OUT}/team_{S}.csv", index=False)
