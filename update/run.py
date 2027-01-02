"""Weekly update: add the season being played to the site, then rebuild the site into dist/.

History (1996-97 up to the last finished season) is frozen in base/ and never refit; only the newest season is
computed, with exactly the same scripts and settings as every earlier season:
   1  download finished games from NBA.com (update/fetch_season.py)
   2  stints and box totals from the play-by-play (stintbuild/build_live_json.py, box_from_live.py)
   3  site rows for the season: players, teams, records, league averages, playoff series (update/add_season.py)
   4  box-score features and priors for windows ending this season (update/features_season.py, cepm/box_prior*.py)
   5  regression for every window ending this season: 1-5 years, the 2020s so far, the regular-season-only
      3-year fit (rapm_engine.py --only-end)
   6  lead margin, teammate adjustment, competitive minutes (load/), then Chip Equity (load/chip_build.py)
   7  current-season model, on/off and WOWY, and the pages (cur/export_current.py, wowy/, site/, loadout/)
   8  this season's game-pick record and net error, every game replayed (update/save_games.py, model_stats.py)
When the Finals are over, the finished season is folded into base/ so the next season builds on it.

usage: python update/run.py [--season 2026-27] [--skip-fetch] [--site-url https://...]
exit code 0 with "nothing to update" when no new games have been played."""
import argparse, glob, json, lzma, os, shutil, subprocess, sys, time
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = os.path.join(ROOT, "base"); LIVE = os.path.join(ROOT, "live"); DIST = os.path.join(ROOT, "dist")
PY = sys.executable
T0 = time.time()

# base/ file -> where the pipeline scripts expect it
BASE_FILES = {
    "data.json": "site/data_base.json", "wowy.json": "wowy/wowy_base.json", "orig.html": "loadout/orig.html",
    "features_rs.csv": "mymodel/features_rs.csv", "rw3.csv": "rapm_out/rw3.csv", "player_game_last.csv": "pomodel/player_game.csv",
    **{f"{n}.csv": f"cepm/{n}.csv" for n in ("disp1", "disp2", "disp3", "disp4", "disp5", "cepm3_rs", "ddec1990", "ddec2000", "ddec2010", "ddec2020")},
    **{f"{n}.csv": f"load/{n}.csv" for n in ("margin_attr_od", "po_lead", "tm_sums", "comp_share", "solo", "def_share", "po_def", "team_srs", "box_adj")},
    "factor_cepm.csv": "factors/factor_cepm.csv",      # six factors: history (pbpstats, 2000-01..2024-25) + live seasons (live_factors.py)
}
WINDOW_FILES = ["disp1", "disp2", "disp3", "disp4", "disp5", "cepm3_rs"]
LOAD_FILES = ["margin_attr_od", "po_lead", "tm_sums", "comp_share", "solo", "def_share", "po_def", "team_srs"]   # solo / def_share / po_def: defensive credit, to the best defender on the floor (2.1: picked with solo lineups too; solo comes first); team_srs: garbage-time-filtered team net and SRS


def log(msg): print(f"[{time.time() - T0:6.0f}s] {msg}", flush=True)


def run(args, cwd=".", env=None, out=None):
    e = dict(os.environ, **(env or {}), PYTHONUNBUFFERED="1")
    log(f"$ ({cwd}) {' '.join(args)}")
    with open(out, "w") if out else open(os.devnull, "w") as f:
        r = subprocess.run(args, cwd=os.path.join(ROOT, cwd), env=e, stdout=f if out else None, stderr=subprocess.STDOUT if out else None)
    if out and os.path.exists(out):           # pass a step's warnings (e.g. games it couldn't read) up to the run page
        for ln in open(out, errors="replace"):
            if ln.startswith("::warning::"): print(ln.rstrip(), flush=True)
    if r.returncode != 0:
        if out: print(open(out).read()[-4000:])
        sys.exit(f"step failed: {' '.join(args)}")


def unxz(src, dst):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    with lzma.open(src) as a, open(dst, "wb") as b: shutil.copyfileobj(a, b)


def xz(src, dst):
    with open(src, "rb") as a, lzma.open(dst + ".tmp", "wb", preset=6) as b: shutil.copyfileobj(a, b)
    os.replace(dst + ".tmp", dst)


def restore_base():
    for name, dst in BASE_FILES.items():
        unxz(os.path.join(BASE, name + ".xz"), os.path.join(ROOT, dst))
    os.makedirs(os.path.join(ROOT, "stints"), exist_ok=True)
    for f in glob.glob(os.path.join(BASE, "stints", "*.csv.xz")):
        unxz(f, os.path.join(ROOT, "stints", os.path.basename(f)[:-3]))


def merge_rows(path, new_path, season, col):
    """history rows from path (every season but this one) + this season's rows from new_path -> path"""
    old = pd.read_csv(path); new = pd.read_csv(new_path)
    new = new[new[col] == season]
    pd.concat([old[old[col] != season], new], ignore_index=True).to_csv(path, index=False)
    return len(new)


def next_season(s): y = int(s[:4]) + 1; return f"{y}-{str(y + 1)[-2:]}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--season"); ap.add_argument("--skip-fetch", action="store_true")
    ap.add_argument("--fold", action="store_true", help="fold the season into base/ even if the Finals are not over (testing)")
    ap.add_argument("--site-url", default=os.environ.get("SITE_URL", "https://YOUR-SITE.netlify.app"))
    a = ap.parse_args()
    restore_base(); log("base restored")
    base = json.load(open(os.path.join(ROOT, "site/data_base.json"))); last_done = base["seasons"][-1]
    CUR = a.season or next_season(last_done)
    if CUR != next_season(last_done): sys.exit(f"base ends {last_done}; the next season to add is {next_season(last_done)}, not {CUR}")
    wd = os.path.join(LIVE, CUR)

    # 1  games
    if not a.skip_fetch:
        r = subprocess.run([PY, "update/fetch_season.py", LIVE, CUR], cwd=ROOT, capture_output=True, text=True)
        print((r.stdout + r.stderr).strip()[-3000:])
        if r.returncode != 0:
            if "schedule is for" in r.stdout + r.stderr:
                print(f"nothing to update: NBA.com's schedule isn't on {CUR} yet"); return
            sys.exit("could not download games")
    if not os.path.exists(os.path.join(wd, "games.csv")): print("nothing to update: no", CUR, "games"); return
    G = pd.read_csv(os.path.join(wd, "games.csv"), dtype={"gid": str})
    if G.empty: print("nothing to update: no", CUR, "games played yet"); return

    # 2  stints + box totals (regular season, and playoffs once they start)
    tmp = os.path.join(ROOT, "update", "tmp"); os.makedirs(tmp, exist_ok=True)
    for st in ("rs", "po"):
        src = os.path.join(wd, f"pbp_{st}")
        if not glob.glob(os.path.join(src, "*.json")): continue
        run([PY, "build_live_json.py", src, CUR, st, f"../stints/stints_{CUR}_{st}.csv", os.path.join(tmp, f"boxgames_{st}.csv")], cwd="stintbuild", out=os.path.join(tmp, f"stints_{st}.log"))
        run([PY, "box_from_live.py", src, CUR, st, os.path.join(wd, f"box_{CUR}_{st}.csv")], cwd="stintbuild", out=os.path.join(tmp, f"box_{st}.log"))
        shutil.copy(os.path.join(ROOT, f"stints/stints_{CUR}_{st}.csv"), os.path.join(wd, f"stints_{CUR}_{st}.csv"))
    log("stints and box totals done")
    # 2b six factors for the season: four-factor counts per stint from the same live files, then a single-season fit
    if glob.glob(os.path.join(wd, "pbp_rs", "*.json")):
        fst = os.path.join(tmp, "fstints_cur.csv")
        run([PY, "live_factors.py", os.path.join(wd, "pbp_rs"), CUR, f"../stints/stints_{CUR}_rs.csv", fst], cwd="factors", out=os.path.join(tmp, "live_factors.log"))
        run([PY, "factor_rapm.py", "--season", CUR, fst], cwd="factors", out=os.path.join(tmp, "factor_rapm.log"))
        log("six factors: " + open(os.path.join(tmp, "factor_rapm.log")).read().strip().splitlines()[-1])

    # 3  site rows
    run([PY, "update/add_season.py", "site/data_base.json", CUR, wd, "site/data.json"])
    D = json.load(open(os.path.join(ROOT, "site/data.json"))); inprog = D["inprog"]

    # 3b offensive play types for the season (from the same live files; history is playtypes/playtypes.csv)
    if glob.glob(os.path.join(wd, "pbp_rs", "*.json")):
        run([PY, "build_playtypes.py", "--live", os.path.join(wd, "pbp_rs"), CUR, os.path.join(tmp, "pt_cur.csv")], cwd="playtypes", out=os.path.join(tmp, "playtypes.log"))
        hist = pd.read_csv(os.path.join(ROOT, "playtypes/playtypes.csv")); hist = hist[hist.season != CUR]
        pd.concat([hist, pd.read_csv(os.path.join(tmp, "pt_cur.csv"))], ignore_index=True).fillna(0).to_csv(os.path.join(ROOT, "playtypes/playtypes.csv"), index=False)
        rsG = G[G.stype == "rs"]; most_ = int(pd.concat([rsG.home, rsG.away]).value_counts().max()) if len(rsG) else 0
        ptmin = int(min(300, max(25, round(0.67 * most_ * 25))))          # early season: 25 possessions per game (67% of the most played), up to 300
        run([PY, "pt_features.py"], cwd="playtypes", env={"PT_CUR": f"{CUR}:{ptmin}"}, out=os.path.join(tmp, "pt_features.log"))
        run([PY, "pt_to_data.py"], cwd="playtypes", out=os.path.join(tmp, "pt_to_data.log"))
        log(f"play types: {CUR} added (players with {ptmin}+ possessions)")
    # 3c playoff play types: history in playtypes/playtypes_po.csv (build_playtypes_po.py), plus this postseason once it starts
    if os.path.exists(os.path.join(ROOT, "playtypes/playtypes_po.csv")):
        if glob.glob(os.path.join(wd, "pbp_po", "*.json")):
            run([PY, "build_playtypes.py", "--live", os.path.join(wd, "pbp_po"), CUR, os.path.join(tmp, "ptpo_cur.csv")], cwd="playtypes", out=os.path.join(tmp, "playtypes_po.log"))
            hist = pd.read_csv(os.path.join(ROOT, "playtypes/playtypes_po.csv")); hist = hist[hist.season != CUR]
            pd.concat([hist, pd.read_csv(os.path.join(tmp, "ptpo_cur.csv"))], ignore_index=True).fillna(0).to_csv(os.path.join(ROOT, "playtypes/playtypes_po.csv"), index=False)
        run([PY, "pt_features.py"], cwd="playtypes", env={"PT_TYPE": "po"}, out=os.path.join(tmp, "pt_features_po.log"))
        run([PY, "pt_to_data.py"], cwd="playtypes", env={"PT_TYPE": "po"}, out=os.path.join(tmp, "pt_to_data_po.log"))
        log("playoff play types added")
    # 3d NBA.com shot zones (restricted area, mid-range) for the rim and mid rates: history in playtypes/zones.csv.xz
    run([PY, "zones_to_data.py", CUR, os.path.join(wd, "pbp_rs"), os.path.join(wd, "pbp_po")], cwd="playtypes", out=os.path.join(tmp, "zones.log"))
    log("shot zones: " + open(os.path.join(tmp, "zones.log")).read().strip().splitlines()[0])

    # 4  features + priors for windows ending this season
    relief = os.path.join(tmp, "relief.csv")
    if glob.glob(os.path.join(wd, "pbp_rs", "*.json")):     # clock relief: team shot timing with him on vs off (clockbuild/relief.py)
        run([PY, "clockbuild/relief.py", os.path.join(wd, "pbp_rs"), CUR, f"stints/stints_{CUR}_rs.csv", relief], out=os.path.join(tmp, "relief.log"))
        log(open(os.path.join(tmp, "relief.log")).read().strip().splitlines()[-1])
    run([PY, "update/features_season.py", os.path.join(wd, f"box_{CUR}_rs.csv"), CUR, "mymodel/features_rs.csv", relief])
    env = {"ONLY_END": CUR}
    run([PY, "box_prior.py"], cwd="cepm", env=env, out=os.path.join(tmp, "box_prior.log"))
    run([PY, "split_priors.py"], cwd="cepm", out=os.path.join(tmp, "split_priors.log"))
    run([PY, "box_prior1.py"], cwd="cepm", env=env, out=os.path.join(tmp, "box_prior1.log"))

    # 5  regression, windows ending this season only
    for f in glob.glob(os.path.join(ROOT, "rapm_out", "stints_*.pkl")): os.remove(f)
    E = "../rapm_engine.py"; RS = "../stints/stints_*_rs.csv"; ALL = "../stints/stints_*.csv"
    CRS = "../rapm_out/stints_rs.pkl"; CA = "../rapm_out/stints_all.pkl"; common = ["--decay", "1", "--only-end", CUR]
    # while the regular season is being played, the ridge penalty is fixed instead of cross-validated each run: a new game
    # reshuffles the cross-validation folds, which moved players who weren't in it (Dec 2026: up to 0.4 points a game).
    # Replaying 2023-24..2025-26 a game at a time with box priors, a fixed 2,000 cut that movement for the top 20 to about
    # 0.01 a game (update/lam_replay_test.py). On 2020-21..2025-26, fitting on the first 150, 360 and 700 games, a fixed
    # 2,000 predicted the rest of the season as well as or better than cross-validation at 14 of 18 checkpoints and picked
    # 1,795 of the next 2,700 games right (cross-validation 1,789, a fixed 1,000 1,791) (update/lam_accuracy_test.py).
    # 3-season windows chose 2,000 in 29 of 30 seasons.
    # Once all 1,230 games are in, back to cross-validation, as for every finished season.
    rsG = G[G.stype == "rs"]; inseason = len(rsG) < 1230
    lam1 = ["--lam", "2000"] if inseason else []; lam3 = ["--lam", "2000"] if inseason else []
    log(f"ridge penalty: {'fixed 2000 (single season and 3 seasons), season in progress' if inseason else 'cross-validated'}")
    run([PY, E, RS, "--cache", CRS, "--window", "3", "--prior", "prior_w3.csv", "--out", "new_cepm3_rs.csv", *lam3, *common], cwd="cepm", out=os.path.join(tmp, "cepm3_rs.log"))
    merge_rows(os.path.join(ROOT, "cepm/cepm3_rs.csv"), os.path.join(ROOT, "cepm/new_cepm3_rs.csv"), CUR, "window_end")
    # single-season floor for the season being played: 50 possessions per game, counting 67% of the most games any team
    # has played (so a player who missed a game or two, or whose team is behind on its schedule, still qualifies),
    # at least 50 and up to the usual 1,000; still steadied 40% toward 3 years
    most = int(pd.concat([rsG.home, rsG.away]).value_counts().max()) if len(rsG) else 0
    tg = 0.67 * most; mp1 = int(min(1000, max(50, round(50 * tg))))
    log(f"single-season floor {mp1} possessions (67% of {most} games, the most any team has played)")
    run([PY, E, ALL, "--cache", CA, "--window", "1", "--prior", "prior_w1.csv", "--out", "new_disp1.csv", "--min-poss", str(mp1), *lam1, *common], cwd="cepm", out=os.path.join(tmp, "disp1.log"))
    jobs = []
    for w in (2, 3, 4, 5):
        args = [PY, E, ALL, "--cache", CA, "--window", str(w), "--prior", f"prior_w{w}.csv", "--lambda-from", "cepm3_rs.csv", "--out", f"new_disp{w}.csv", *common]
        jobs.append((args, f"disp{w}.log"))
    nd = len(D["seasons"]) - D["seasons"].index("2020-21")
    jobs.append(([PY, E, ALL, "--cache", CA, "--seasons", f"2020-21..{CUR}", "--window", str(nd), "--prior", "prior_dec2020.csv",
                  "--lambda-from", "cepm3_rs.csv", "--out", "new_ddec2020.csv", *common], "ddec2020.log"))
    par = max(1, min(3, (os.cpu_count() or 2) - 1)); running = []
    for args, lg in jobs:                       # a few fits at a time (each holds the stints in memory)
        while len(running) >= par:
            for p_ in running[:]:
                if p_[0].poll() is not None:
                    running.remove(p_)
                    if p_[0].returncode != 0: print(open(p_[1]).read()[-3000:]); sys.exit("regression failed")
            time.sleep(5)
        lp = os.path.join(tmp, lg); log(f"$ (cepm) {' '.join(args[1:])}")
        running.append((subprocess.Popen(args, cwd=os.path.join(ROOT, "cepm"), stdout=open(lp, "w"), stderr=subprocess.STDOUT), lp))
    for p_, lp in running:
        if p_.wait() != 0: print(open(lp).read()[-3000:]); sys.exit("regression failed")
    for w in (1, 2, 3, 4, 5):
        n = merge_rows(os.path.join(ROOT, f"cepm/disp{w}.csv"), os.path.join(ROOT, f"cepm/new_disp{w}.csv"), CUR, "window_end")
        log(f"{w}-year windows ending {CUR}: {n} players")
    shutil.copy(os.path.join(ROOT, "cepm/new_ddec2020.csv"), os.path.join(ROOT, "cepm/ddec2020.csv"))

    # 6  lead margin etc. on this season's stints only, then Chip Equity
    full = pd.read_pickle(os.path.join(ROOT, "rapm_out/stints_all.pkl"))
    full[full.season == CUR].to_pickle(os.path.join(ROOT, "rapm_out/stints_cur.pkl")); del full
    env = {"STINTS_PKL": "../rapm_out/stints_cur.pkl", "LEADBY": "b1"}   # b1 = the lead rule the site uses (load/lead_map.py)
    for n in LOAD_FILES: shutil.move(os.path.join(ROOT, f"load/{n}.csv"), os.path.join(ROOT, f"load/{n}_base.csv"))
    for n in LOAD_FILES:
        run([PY, f"{n}.py"], cwd="load", env=env, out=os.path.join(tmp, f"{n}.log"))
    for n in LOAD_FILES:
        new = pd.read_csv(os.path.join(ROOT, f"load/{n}.csv")); old = pd.read_csv(os.path.join(ROOT, f"load/{n}_base.csv"))
        pd.concat([old[old.season != CUR], new[new.season == CUR]], ignore_index=True).to_csv(os.path.join(ROOT, f"load/{n}.csv"), index=False)
    # 3-point luck (1.3): change in this season's regression ratings when both teams' threes are set to the shooters' normal rates
    run([PY, "update/luck3.py", os.path.join(wd, "pbp_rs"), CUR], cwd=ROOT, out=os.path.join(tmp, "luck3.log"))
    print(open(os.path.join(tmp, "luck3.log")).read()[-600:])
    run([PY, "box_adj.py", CUR], cwd="load", out=os.path.join(tmp, "box_adj.log"))      # box score adjustment (2.1)
    run([PY, "chip_build.py"], cwd="load", out=os.path.join(tmp, "chip_build.log"))
    print(open(os.path.join(tmp, "chip_build.log")).read()[-1500:])
    D = json.load(open(os.path.join(ROOT, "site/data.json"))); S = D["seasons"]; si = S.index(CUR); kidx = {int(p): k for k, p in enumerate(D["ids"])}
    rs3 = pd.read_csv(os.path.join(ROOT, "cepm/cepm3_rs.csv")); rs3 = rs3[rs3.window_end == CUR]
    D["rwm"] = [r for r in D["rwm"] if r[1] != si] + [[kidx[int(p)], si, round(v, 2)] for p, v in zip(rs3.player, rs3.rapm) if int(p) in kidx]
    json.dump(D, open(os.path.join(ROOT, "site/data.json"), "w"), separators=(",", ":"), allow_nan=False)

    # 7  current-season model, WOWY, pages
    run([PY, "export_current.py"], cwd="cur", out=os.path.join(tmp, "export_current.log"))
    run([PY, "wowy_build.py"], cwd="wowy", env=env, out=os.path.join(tmp, "wowy.log"))
    W = json.load(open(os.path.join(ROOT, "wowy/wowy_base.json"))); W.update(json.load(open(os.path.join(ROOT, "wowy/wowy.json"))))
    os.makedirs(DIST, exist_ok=True)
    json.dump(W, open(os.path.join(DIST, "wowy.json"), "w"), separators=(",", ":"))
    # team ratings with garbage time out, regular season and playoffs: [abbr index, season index, type, points for, against per 100]
    D = json.load(open(os.path.join(ROOT, "site/data.json")))        # export_current.py has added this season's model to it
    D["tng"] = [[int(a), int(s), int(t), round(100 * e[0][1] / e[0][0], 2), round(100 * e[0][2] / e[0][0], 2)] for (s, a, t), e in ((k.split("|"), e) for k, e in W.items()) if e[0][0] > 0]
    json.dump(D, open(os.path.join(ROOT, "site/data.json"), "w"), separators=(",", ":"), allow_nan=False)
    os.makedirs(os.path.join(DIST, "lineups"), exist_ok=True)       # history's lineup files are already in dist/lineups
    shutil.copy(os.path.join(ROOT, f"wowy/lineups/{CUR}.json"), os.path.join(DIST, "lineups", f"{CUR}.json"))
    # this season's lineup file for stretch Chip Equity (earlier seasons are already in dist/stretch)
    f = os.path.join(ROOT, f"stints/stints_{CUR}_rs.csv")
    if os.path.exists(f): run([PY, "update/stretch_pack.py", f, "--force"], cwd=ROOT, out=os.path.join(tmp, "stretch_pack.log"))
    # who started, for the team pages (earlier seasons are already in dist/starters)
    for kind in ("rs", "po"):
        f = os.path.join(ROOT, f"stints/stints_{CUR}_{kind}.csv")
        if os.path.exists(f): run([PY, "update/starters.py", f, "--out", os.path.join(DIST, "starters")], cwd=ROOT, out=os.path.join(tmp, f"starters_{kind}.log"))
    # this season's playoff games one by one, for WOWY's date slider (earlier postseasons are already in dist/po)
    f = os.path.join(ROOT, f"stints/stints_{CUR}_po.csv")
    if os.path.exists(f): run([PY, "po_games.py", f], cwd="wowy", out=os.path.join(tmp, "po_games.log"))
    run([PY, "build.py"], cwd="site")
    run([PY, "assemble.py", os.path.join(DIST, "index.html"), a.site_url], cwd="loadout")
    if os.path.exists(os.path.join(ROOT, "site/preview.png")): shutil.copy(os.path.join(ROOT, "site/preview.png"), os.path.join(DIST, "preview.png"))
    # this season's game-pick record and net error (dist/model_stats.json): save the finished games and who played,
    # then replay every game with the current model using only what was known before it. A failure here only
    # leaves the record out; the site falls back to counting saved picks.
    f = os.path.join(ROOT, f"stints/stints_{CUR}_rs.csv"); live = os.path.join(ROOT, "cur", "live")
    if os.path.exists(f):
        try:
            run([PY, "update/save_games.py", wd, CUR, f, live], out=os.path.join(tmp, "save_games.log"))
            run([PY, "update/model_stats.py", DIST, os.path.join(live, f"games_{CUR}.csv"), os.path.join(live, f"minutes_{CUR}.csv")], out=os.path.join(tmp, "model_stats.log"))
        except SystemExit as e:
            print(f"::warning::game-pick record not updated ({e})")
    # points from assists for the compare page (history is already in dist/ast_points.json)
    try:
        run([PY, "update/ast_points.py", "site/data.json", "dist", CUR, os.path.join(wd, "pbp_rs"), os.path.join(wd, "pbp_po")], cwd=ROOT, out=os.path.join(tmp, "ast_points.log"))
        log(open(os.path.join(tmp, "ast_points.log")).read().strip())
    except SystemExit as e: print(f"::warning::assist points not updated ({e})")
    # time on the ball and passing for the player pages; keeps the last saved rows if the source can't be read
    try: run([PY, "update/tracking.py", "site/data.json", "dist", CUR], cwd=ROOT, out=os.path.join(tmp, "tracking.log"))
    except SystemExit as e: print(f"::warning::tracking not updated ({e})")
    try: run([PY, "update/offball.py", "site/data.json", "dist", CUR], cwd=ROOT, out=os.path.join(tmp, "offball.log"))
    except SystemExit as e: print(f"::warning::off-ball stats not updated ({e})")
    json.dump({"season": CUR, "games": inprog["games"], "through": inprog["through"], "team_games": inprog["team_games"],
               "built": time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime())}, open(os.path.join(DIST, "update.json"), "w"), indent=1)
    log(f"site built: {CUR} through {inprog['through']} ({inprog['games']} games)")

    # season over: fold it into base/ so the next season builds on it
    if inprog.get("done") or a.fold:
        D.pop("inprog", None)
        json.dump(D, open(os.path.join(tmp, "data.json"), "w"), separators=(",", ":"), allow_nan=False)
        xz(os.path.join(tmp, "data.json"), os.path.join(BASE, "data.json.xz"))
        xz(os.path.join(DIST, "wowy.json"), os.path.join(BASE, "wowy.json.xz"))
        for name, dst in BASE_FILES.items():
            if name in ("data.json", "wowy.json", "orig.html", "rw3.csv", "player_game_last.csv"): continue
            xz(os.path.join(ROOT, dst), os.path.join(BASE, name + ".xz"))
        for st in ("rs", "po"):
            f = os.path.join(ROOT, f"stints/stints_{CUR}_{st}.csv")
            if os.path.exists(f): xz(f, os.path.join(BASE, "stints", f"stints_{CUR}_{st}.csv.xz"))
        xz(os.path.join(ROOT, "load/luck3.csv"), os.path.join(BASE, "luck3", "delta.csv.xz"))
        xz(os.path.join(ROOT, "load/luck3_stints.csv"), os.path.join(BASE, "luck3", f"{CUR}.csv.xz"))
        run([PY, "team_feats.py"], cwd="pomodel", out=os.path.join(tmp, "team_feats.log"))
        x = pd.read_csv(os.path.join(ROOT, "pomodel/player_game.csv"), dtype={"game_id": str}); x = x[(x.season == CUR) & (x.stype == "rs")]
        x.to_csv(os.path.join(tmp, "pg.csv"), index=False); xz(os.path.join(tmp, "pg.csv"), os.path.join(BASE, "player_game_last.csv.xz"))
        log(f"{CUR} is over: folded into base/")


if __name__ == "__main__":
    main()
