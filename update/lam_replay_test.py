"""(1.2 test, steadier ratings; needs stints/ and cepm/prior_w1.csv for the season) Replay a past season one game at a time: single-season regression with the lambda picked by cross-validation each
run (as now) vs a fixed lambda. Reports how much players who were NOT in the added game move."""
import sys, numpy as np, pandas as pd
import os; ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT); import rapm_engine as E
SEA = sys.argv[1]; N0, N1 = int(sys.argv[2]), int(sys.argv[3]); FIX = float(sys.argv[4]) if len(sys.argv) > 4 else 2000
df = E.load([f"{ROOT}/stints/stints_{SEA}_rs.csv"]); df = E.mark_starters_and_fatigue(df); df = E.back_to_back(df)
df = df[~E.garbage_time(df)].copy()
pr = pd.read_csv(os.environ.get("PRIORS", f"{ROOT}/cepm/prior_w1.csv")); pr = pr[pr.window_end == SEA]
games = list(df.drop_duplicates("game_id").sort_values(["game_date", "game_id"]).game_id)
pcols = [c for c in df.columns if c.startswith(("h", "a")) and c[1:].isdigit()] or [c for c in df.columns if "player" in c.lower()]
res = {"cv": {}, "fix": {}}; lams = []
for n in range(N0, N1 + 1):
    d = df[df.game_id.isin(games[:n])].copy(); d["era"], _ = E.era_scale(d)
    g1 = d.drop_duplicates("game_id"); most = pd.concat([g1.home_team, g1.away_team]).value_counts().max()
    mp = int(min(1000, max(50, round(50 * 0.67 * most))))
    for k, fl in (("cv", None), ("fix", FIX)):
        r = E.run(d, SEA, 1, 1, mp, [250, 500, 1000, 2000, 4000, 8000, 16000], od=False, prior_df=pr, fixed_lam=fl)
        out = r[0]; res[k][n] = out.set_index("player").rapm
        if k == "cv": lams.append(out["lambda"].iloc[0])
    print(n, "cv lambda", lams[-1], "floor", mp, flush=True)
# players in the added game
def inGame(g):
    s = df[df.game_id == g]; ids = set()
    for c in ("home_players", "away_players"):
        for v in s[c]: ids |= {int(x) for x in str(v).split("-") if x.isdigit()}
    return ids
out = []
for n in range(N0 + 1, N1 + 1):
    played = inGame(games[n - 1])
    for k in ("cv", "fix"):
        a, b = res[k][n - 1], res[k][n]; com = [p for p in a.index.intersection(b.index) if int(p) not in played]
        dlt = (b[com] - a[com]).abs()
        top = a[com].sort_values(ascending=False).index[:20]
        out.append((n, k, dlt.median(), dlt.quantile(.95), dlt.max(), dlt[top].mean()))
O = pd.DataFrame(out, columns=["n", "how", "median", "p95", "max", "top20_mean"])
print(O.groupby("how")[["median", "p95", "max", "top20_mean"]].mean().round(3)); print("worst step:", O.groupby("how")["max"].max().round(3).to_dict())
print("cv lambdas:", pd.Series(lams).value_counts().to_dict())
