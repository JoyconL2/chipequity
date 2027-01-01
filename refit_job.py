"""one job: every window ending <season> (or a decade) fitted on the old and the corrected stints, same code, saved penalty
usage: refit_job.py <repo> <old base dir> <season|ddec1990|ddec2000|ddec2010> <out dir>"""
import sys, os, shutil, glob, subprocess, pandas as pd
R, OLD, S, OUT = sys.argv[1:5]; R = os.path.abspath(R); OLD = os.path.abspath(OLD); OUT = os.path.abspath(OUT); sys.path.insert(0, R + "/update"); os.chdir(R); import run as U
NEW = R + "/base"; PY = sys.executable; DEC = {"ddec1990": ("1996-97", "1999-00", 4), "ddec2000": ("2000-01", "2009-10", 10), "ddec2010": ("2010-11", "2019-20", 10)}
MISSED = {"0040700161", "0041200134"}                       # playoff games the old data didn't have
ALL = [f"{y}-{str(y + 1)[-2:]}" for y in range(1996, 2026)]; end = DEC[S][1] if S in DEC else S
use = ALL[ALL.index(DEC[S][0]):ALL.index(end) + 1] if S in DEC else ALL[max(0, ALL.index(S) - 4):ALL.index(S) + 1]
def sh(a, cwd, env=None):
    r = subprocess.run(a, cwd=os.path.join(R, cwd), env=dict(os.environ, **(env or {})), capture_output=True, text=True)
    if r.returncode: print("FAIL", a, r.stdout[-800:], r.stderr[-2500:]); sys.exit(1)
def stints(mode):
    for s in use:
        for t in ("rs", "po"):
            src = next((p for b in ((OLD, NEW) if mode == "old" else (NEW,)) for x in ("stints", "stints_hist") for p in [f"{b}/{x}/stints_{s}_{t}.csv.xz"] if os.path.exists(p)), None)
            d = pd.read_csv(src, dtype={"game_id": str})
            if mode == "old" and not src.startswith(OLD): d = d[~d.game_id.str.zfill(10).isin(MISSED)]
            d.to_csv(f"stints/stints_{s}_{t}.csv", index=False)
for mode in ("old", "new"):
    out = f"{OUT}/{S}_{mode}"; os.makedirs(out, exist_ok=True); [os.remove(f) for f in glob.glob("stints/*.csv") + glob.glob("rapm_out/stints_*.pkl")]
    U.BASE = OLD; U.restore_base(); [os.remove(f) for f in glob.glob("stints/*.csv")]; U.unxz(OLD + "/luck3/delta.csv.xz", "load/luck3.csv"); shutil.copy("site/data_base.json", "site/data.json"); stints(mode)
    lam = lambda f: str(float(pd.read_csv(f"{f}.csv").query("window_end == @end")["lambda"].iloc[0])); has = lambda w: (pd.read_csv(f"cepm/disp{w}.csv").window_end == end).any()
    for s in ("box_prior", "split_priors", "box_prior1"): sh([PY, s + ".py"], "cepm", {"ONLY_END": end} if s != "split_priors" else {})
    E = "../rapm_engine.py"; c = ["--decay", "1", "--only-end", end]; A = [PY, E, "../stints/stints_*.csv", "--cache", "../rapm_out/stints_all.pkl"]
    if S in DEC:
        # decade priors need every window's box model (split_priors reads priors.csv), so the full list is built once
        sh([PY, "box_prior.py"], "cepm"); sh([PY, "split_priors.py"], "cepm")
        sh([*A, "--seasons", f"{DEC[S][0]}..{end}", "--window", str(DEC[S][2]), "--prior", f"prior_{S[1:]}.csv", "--lam", lam("cepm/" + S), "--out", f"{out}/{S}.csv", *c], "cepm"); continue
    l3 = lam("cepm/cepm3_rs")
    sh([PY, E, "../stints/stints_*_rs.csv", "--cache", "../rapm_out/stints_rs.pkl", "--window", "3", "--prior", "prior_w3.csv", "--lam", l3, "--out", out + "/cepm3_rs.csv", *c], "cepm")
    for w in (1, 2, 3, 4, 5):
        if has(w): sh([*A, "--window", str(w), "--prior", f"prior_w{w}.csv", "--lam", lam(f"cepm/disp{w}"), "--out", f"{out}/disp{w}.csv", *c], "cepm")
    f = pd.read_pickle("rapm_out/stints_all.pkl"); f[f.season == S].to_pickle("rapm_out/stints_cur.pkl"); del f
    for n in U.LOAD_FILES: sh([PY, n + ".py"], "load", {"STINTS_PKL": "../rapm_out/stints_cur.pkl", "LEADBY": "b1"}); shutil.move(f"load/{n}.csv", f"{out}/{n}.csv")
    print(S, mode, "done", flush=True)
