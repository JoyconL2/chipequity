"""Starting fives from play-by-play: for each team-season, the five that started together most often (ties: the most
recent) and how many games each player started. A game's starters are the ten players on the floor at the opening tip
(the first stint of the first period). Writes dist/starters/<season>.json: {"<team>|<0 regular season, 1 playoffs>":
[games, times together, [five site player indexes], [[player index, starts], ...]]}.
usage: python update/starters.py <stints csv or csv.xz> ... [--data site/data.json]"""
import sys, os, json, lzma, argparse, collections, pandas as pd
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")

def summarize(games):
    """games: [(date, game id, [five ids])] of one team -> [games, together, five, starts]"""
    five, starts = {}, collections.Counter()
    for i, (_, _, ids) in enumerate(sorted(games)):
        key = tuple(sorted(ids)); n, _l = five.get(key, (0, -1)); five[key] = (n + 1, i); starts.update(ids)
    top = max(five, key=lambda k: five[k])
    return [len(games), five[top][0], list(top), sorted(([k, n] for k, n in starts.items()), key=lambda x: (-x[1], x[0]))]

def tips(df):
    """the opening stint of every game"""
    d = df[df.period == 1].sort_values(["game_id", "start_sec"], ascending=[True, False], kind="stable").drop_duplicates("game_id")
    return d[d.start_sec == 720]

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("files", nargs="+"); ap.add_argument("--data", default=os.path.join(ROOT, "site/data.json"))
    ap.add_argument("--out", default=os.path.join(ROOT, "dist/starters")); a = ap.parse_args()
    D = json.load(lzma.open(a.data) if a.data.endswith(".xz") else open(a.data)); kidx = {int(p): k for k, p in enumerate(D["ids"])}; S, P = D["seasons"], D["P"]
    os.makedirs(a.out, exist_ok=True)
    for f in a.files:
        season, kind = os.path.basename(f).split(".")[0].split("_")[1:3]; typ = 1 if kind == "po" else 0; si = S.index(season)
        used = {P["tm"][j] for j in range(len(P["s"])) if P["s"][j] == si}
        tmap = {int(t): ai for ai, t in enumerate(D["teamIds"]) if ai in used}
        df = pd.read_csv(lzma.open(f) if f.endswith(".xz") else f, dtype={"game_id": str}); t = tips(df); by = collections.defaultdict(list); miss = collections.Counter()
        for r in t.itertuples():
            for tid, pl in ((r.home_team, r.home_players), (r.away_team, r.away_players)):
                ids = [int(x) for x in pl.split("-")]
                if int(tid) not in tmap or len(ids) != 5: continue
                miss.update(x for x in ids if x not in kidx)
                by[tmap[int(tid)]].append((str(r.game_date), r.game_id, [kidx.get(x, -x) for x in ids]))     # not on the site: minus his NBA id
        dst = os.path.join(a.out, f"{season}.json"); out = json.load(open(dst)) if os.path.exists(dst) else {}
        out = {k: v for k, v in out.items() if not k.endswith(f"|{typ}")}; out.update({f"{ai}|{typ}": summarize(g) for ai, g in sorted(by.items())})
        json.dump(out, open(dst, "w"), separators=(",", ":"))
        print(f"{season} {kind}: {len(t)} of {df.game_id.nunique()} games, {len(by)} teams, {sum(miss.values())} starts by players not on the site")
