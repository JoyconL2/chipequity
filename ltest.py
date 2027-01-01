"""How much should a single season lean on the three-year number? One season per run.
Ratings are rebuilt from part of a season's regular-season games (box scores, regression, lead margin, three-year window: the
held-out games are in none of them; no playoffs of that season, no 3-point luck or play-type term) at every weight B, then
scored on lineups in (a) the held-out games, (b) that season's playoffs, (c) next regular season.
usage: steady.py <repo> <season> <raw dir> <out dir> [variants]"""
import sys, os, glob, json, shutil, subprocess, pickle, numpy as np, pandas as pd
R, S, RAW, OUT = sys.argv[1:5]; VAR = ["x1", "x0.5", "x0.25", "x0.125", "nobox"]
R, RAW, OUT = map(os.path.abspath, (R, RAW, OUT)); os.makedirs(OUT, exist_ok=True); sys.path[:0] = [R + "/update", R + "/stintbuild", R]; os.chdir(R)
import run as U, rapm_engine as E
ALL = [f"{y}-{str(y + 1)[-2:]}" for y in range(1996, 2026)]; I = ALL.index(S); USE = ALL[I - 2:I + 1]; PY = sys.executable; BS = [0.4]; REP = -1.5
def sh(a, cwd, env=None):
    r = subprocess.run(a, cwd=os.path.join(R, cwd), env=dict(os.environ, **(env or {})), capture_output=True, text=True)
    if r.returncode: print("FAIL", a, r.stdout[-800:], r.stderr[-2500:]); sys.exit(1)
def st(s, t):
    f = next((p for x in ("stints", "stints_hist") for p in [f"base/{x}/stints_{s}_{t}.csv.xz"] if os.path.exists(p)), None); return pd.read_csv(f, dtype={"game_id": str}) if f else None
cur = st(S, "rs"); cur["g"] = cur.game_id.str.zfill(10); gs = list(cur.drop_duplicates("g").sort_values(["game_date", "g"]).g); GRP = {g: i % 4 for i, g in enumerate(gs)}
def clean(d):
    f = f"{OUT}/t.csv"; d.drop(columns="g", errors="ignore").to_csv(f, index=False); d = E.back_to_back(E.mark_starters_and_fatigue(E.load([f]))); os.remove(f); return d[~E.garbage_time(d)]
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
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dvar import patch
for n in ("box_prior", "box_prior1"): x = patch(open(f"cepm/{n}.py").read()); assert "def dfit(" in x; open(f"cepm/{n}.py", "w").write(x)
SRC = open("load/chip_build.py").read(); SRC = SRC[:SRC.index("MINP = {2")]
for var in VAR:
    tr = {0, 1, 2, 3}; os.environ["D_VAR"] = "now"; LM = 1.0 if var == "nobox" else float(var[1:])
    [os.remove(f) for f in glob.glob("stints/*.csv") + glob.glob("rapm_out/stints_*.pkl")]; U.BASE = R + "/base"; U.restore_base(); [os.remove(f) for f in glob.glob("stints/*.csv")]; shutil.copy("site/data_base.json", "site/data.json")
    l = pd.read_csv("base/luck3/delta.csv.xz", dtype={"w": str}); l[l.window_end != S].to_csv("load/luck3.csv", index=False)
    for s in USE[:2]:
        for t in ("rs", "po"): st(s, t).to_csv(f"stints/stints_{s}_{t}.csv", index=False)
    cur[cur.g.map(GRP).isin(tr)].drop(columns="g").to_csv(f"stints/stints_{S}_rs.csv", index=False)
    for s in ("box_prior", "split_priors", "box_prior1"): sh([PY, s + ".py"], "cepm", {"ONLY_END": S} if s != "split_priors" else {})
    for w in (1, 3):
        lam = pd.read_csv(f"cepm/disp{w}.csv").query("window_end == @S")["lambda"].iloc[0] * LM
        if var == "nobox": z = pd.read_csv(f"cepm/prior_w{w}.csv"); z[["prior_o", "prior_d"]] = 0.0; z.to_csv(f"cepm/prior_w{w}.csv", index=False)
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
            if v is not None: V[b_][int(p)] = v
    pickle.dump(V, open(f"{OUT}/V_{S}_{var}.pkl", "wb"))
    print(S, var, len(V[0.4]), "players", flush=True)
