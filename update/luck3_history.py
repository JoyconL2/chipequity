"""History for update/luck3.py, run once: 3-point luck by stint for every finished season and the change in every 1- and
3-season window and decade. Shots: nbastatsv3_<year>.tar.xz (public NBA.com play-by-play archive, shufinskiy/nba_data).
usage: python update/luck3_history.py <folder of nbastatsv3_*.tar.xz> <pickle of all regular-season stints, or - for base/stints*>"""
import sys, os, json, tarfile, lzma, pandas as pd
import luck3 as L
src, pk = sys.argv[1:3]; at = L.at; D = json.load(open(at("site/data.json"))); S = D["seasons"]


def shots(season):
    with tarfile.open(os.path.join(src, f"nbastatsv3_{season[:4]}.tar.xz")) as t:
        c = pd.read_csv(t.extractfile(t.getmembers()[0]), usecols=["clock", "period", "teamId", "personId", "shotResult", "isFieldGoal", "description", "gameId"], low_memory=False)
    c = c[(c.isFieldGoal == 1) & c.description.astype(str).str.contains("3PT")].drop_duplicates(); q = c.clock.str.extract(r"PT(\d+)M([\d.]+)S").astype(float)
    return list(zip(c.gameId.astype(int).map("{:010d}".format), c.period.astype(int), q[0] * 60 + q[1], c.teamId.astype(int), c.personId.astype(int), (c.shotResult == "Made").astype(int)))


done = S[:S.index("2025-26") + 1]; parts = []; os.makedirs(L.BASE, exist_ok=True)
for s in done:
    f = next(f for f in (at("base", "stints", f"stints_{s}_rs.csv.xz"), at("base", "stints_hist", f"stints_{s}_rs.csv.xz")) if os.path.exists(f))
    x = pd.read_csv(f, dtype={"game_id": str}); k = L.luck(x, shots(s), D, s); parts.append(x.assign(season=s, lh=k[:, 0], la=k[:, 1]))
    if s >= "2020-21" and s[0] == "2": pd.DataFrame(k, columns=["lh", "la"]).round(2).to_csv(os.path.join(L.BASE, f"{s}.csv.xz"), index=False)
d = L.prepare(pd.concat(parts, ignore_index=True)); out = []
for w in (1, 3):
    r = pd.read_csv(at(f"cepm/disp{w}.csv")); lam = r.groupby("window_end")["lambda"].first()
    for i, s in enumerate(done):
        if s in lam.index: out.append(L.delta(d[d.season.isin(done[max(0, i - w + 1):i + 1])], s, w, float(lam[s])))
for dec, (a, b) in L.DECADES.items():
    b = b or done[-1]; out.append(L.delta(d[d.season.isin(done[done.index(a):done.index(b) + 1])], b, dec, float(pd.read_csv(at(f"cepm/d{dec}.csv"))["lambda"].iloc[0]))); print(dec, flush=True)
pd.concat(out, ignore_index=True).to_csv(os.path.join(L.BASE, "delta.csv.xz"), index=False)
