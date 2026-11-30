"""Four-factor counts for every stint from the NBA.com live play-by-play (2025-26 on; pbpstats possession logs end in
2024-25, see build_factor_stints.py). The stints are rebuilt with the same parser and lineup keys as the site's stints
(stintbuild/build_live.py), and each event's counts go to its team in the stint it falls in: FGA, FGM, 3PM, offensive
rebounds, turnovers and free-throw trips (stintbuild/build_stints.factor_counts). Possessions are the stint's own.
Output matches build_factor_stints.py: one row per stint and side, sid = the row of that stint in stints_<season>_rs.csv.
usage: python live_factors.py <cdnnba csv | folder of playbyplay json> <season> <stints csv, or - to write its own> <out csv>"""
import sys, os, glob, json, time
from multiprocessing import Pool
import pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "stintbuild"))
import build_stints as B
import build_live as L

KEY = ["game_id", "period", "start_sec", "end_sec", "home_players", "away_players"]


def jobs_from(src, season):
    jobs = []
    if os.path.isdir(src):
        import build_live_json as J
        for f in sorted(glob.glob(f"{src}/*.json")):
            jobs.append((os.path.basename(f).split(".")[0][-10:], J.load(f), season, "rs", ""))
        return jobs
    df = pd.read_csv(src, dtype=str, keep_default_na=False)
    df = df[df.gameId.str.zfill(10).str[:3] == "002"]                     # regular season only
    cols = list(df.columns)
    for g, gdf in df.groupby("gameId", sort=True):
        acts = []
        for row in gdf.itertuples(index=False, name=None):
            a = {k: L.conv(k, v) for k, v in zip(cols, row) if k != "gameId"}
            acts.append({k: v for k, v in a.items() if v is not None})
        jobs.append((str(g).zfill(10), acts, season, "rs", ""))
    return jobs


def main():
    src, season, stints_csv, out = sys.argv[1:5]
    t0 = time.time(); jobs = jobs_from(src, season); rows, bad = [], []
    with Pool(2) as pool:
        for gid, r, note, err in pool.imap_unordered(L.work, jobs, chunksize=4):
            if err: bad.append(gid)
            else: rows += r
    F = pd.DataFrame(rows)
    if stints_csv == "-":                     # no stints file to align to: write this run's own (same columns as the site's)
        stints_csv = out.replace(".csv", "_stints.csv"); F[B.COLS].to_csv(stints_csv, index=False)
    st = pd.read_csv(stints_csv, dtype={"game_id": str}); st["sid"] = range(len(st))
    for d in (F, st):
        d["game_id"] = d.game_id.astype(str).str.zfill(10)
        for c in ("start_sec", "end_sec"): d[c] = d[c].astype(float).round(1)
    m = F.merge(st[KEY + ["sid", "home_team", "away_team"]], on=KEY, how="left", suffixes=("_x", ""))
    unmatched = m.sid.isna().mean(); m = m[m.sid.notna()]
    parts = []
    for sd, op in (("home", "away"), ("away", "home")):
        q = pd.DataFrame({"sid": m.sid.astype(int), "side": sd, "P": m[f"{sd}_poss"]})
        for c in B.FAC: q[c] = m[f"{sd}_{c}"]
        q["MISS"] = q.FGA - q.FGM
        for c in ("game_id", "home_team", "away_team", "home_players", "away_players"): q[c] = m[c].values
        parts.append(q[q.P > 0])
    o = pd.concat(parts).sort_values(["sid", "side"])
    o = o[["sid", "side", "P", "FGA", "FGM", "FG3M", "MISS", "OREB", "TOV", "FTT", "game_id", "home_team", "away_team", "home_players", "away_players"]]
    o.to_csv(out, index=False)
    print(f"{season}: {len(jobs)} games, failed {len(bad)}, stints {len(F)}, unmatched to {os.path.basename(stints_csv)} {unmatched:.2%},"
          f" stint-sides {len(o)}, {time.time() - t0:.0f}s", flush=True)
    for g in bad[:10]: print("  failed", g)


if __name__ == "__main__":
    main()
