"""One-off: NBA.com box-score data for 1954-55 .. 1978-79 (NBA only), for a box-score Chip Equity for the Russell / Wilt /
West / Kareem era. Uses:
  leaguegamelog (teams: every game, regular season + playoffs) -> team totals, opponents' points, margins
  playercareerstats for every player active then -> each player's season totals (regular season + playoffs)
Raw JSON answers go to hist60/raw/."""
import json, os, time, datetime as dt
import requests
FF = max(158, 140 + (dt.date.today() - dt.date(2025, 6, 24)).days // 28)
H = {"User-Agent": f"Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:{FF}.0) Gecko/20100101 Firefox/{FF}.0",
     "Accept": "application/json, text/plain, */*", "Accept-Language": "en-US,en;q=0.9",
     "Referer": "https://www.nba.com/", "Origin": "https://www.nba.com", "x-nba-stats-origin": "stats", "x-nba-stats-token": "true"}
BASE = "https://stats.nba.com/stats/"
def q(ep, **p):
    for i in range(3):
        try:
            r = requests.get(BASE + ep, params=p, headers=H, timeout=30)
            if r.status_code == 200: return r.json()
            print(ep, p, "HTTP", r.status_code, flush=True)
        except Exception as e: print(ep, p, type(e).__name__, flush=True)
        time.sleep(4 * (i + 1))
    return None
R = "hist60/raw"; os.makedirs(f"{R}/career", exist_ok=True)
rows = lambda j: j["resultSets"][0]["rowSet"] if j else []
probe = q("commonallplayers", LeagueID="00", Season="1978-79", IsOnlyCurrentSeason=0)
if not probe: print("::error::stats.nba.com did not answer"); raise SystemExit(1)
json.dump(probe, open(f"{R}/commonallplayers.json", "w"))
for y in range(1954, 1979):
    season = f"{y}-{str(y + 1)[-2:]}"
    for st, tag in (("Regular Season", "rs"), ("Playoffs", "po")):
        f = f"{R}/gamelog_T_{season}_{tag}.json"
        if os.path.exists(f) and rows(json.load(open(f))): continue
        j = q("leaguegamelog", LeagueID="00", Season=season, SeasonType=st, PlayerOrTeam="T", Direction="ASC", Sorter="DATE", Counter=0, DateFrom="", DateTo="")
        print(season, tag, "teams", len(rows(j)), "rows", flush=True)
        if j: json.dump(j, open(f, "w"))
        time.sleep(1.2)
h = probe["resultSets"][0]["headers"]; P = [dict(zip(h, r)) for r in rows(probe)]
ids = [p["PERSON_ID"] for p in P if int(p["FROM_YEAR"] or 0) <= 1978 and int(p["TO_YEAR"] or 0) >= 1954]
print("career totals for", len(ids), "players", flush=True); done = 0
for pid in ids:
    f = f"{R}/career/{pid}.json"
    if os.path.exists(f): continue
    j = q("playercareerstats", PlayerID=pid, PerMode="Totals", LeagueID="00")
    if j: json.dump({rs["name"]: rs for rs in j["resultSets"] if rs["name"] in ("SeasonTotalsRegularSeason", "SeasonTotalsPostSeason")}, open(f, "w")); done += 1
    time.sleep(0.8)
print(f"::warning::career totals saved for {done} of {len(ids)} players")
