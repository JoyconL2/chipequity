"""Chip Equity (v3, version A): the site's one impact stat (replaces CEPM in every display).
  Offense = (0.75 x CEPM + 0.25 x LeadMargin) x (0.5 + 0.5 x CompShare), defense the same way (2.1; was 0.60 / 0.40),
  plus a small box score adjustment to each single season (2.1, load/box_adj.py)
  CEPM       = the ridge regression (cepm/disp{w}.csv), points per 100 possessions on the floor,
               with 3-point luck taken out (1.3, update/luck3.py)
  LeadMargin = offense: his team's points scored vs league per 100 in the stints where he is the lead (best player on the
               floor, load/lead_map.py), shrunk x n/(n+K); defense: points allowed vs league when he is the
               defensive lead: the best defender on the floor by 3-year defensive rating and solo lineups
               (load/def_credit.py, def_share.py), shrunk the same way, x n/(n+K). Garbage time out.
  CompShare  = his share of his team's non-garbage minutes, in games he played. Only half of its gap from 1 counts
               (tested 1997-2026: better next-season player and team prediction than the full share)
LeadMargin also counts his playoff stints (offense as the lead; defense as the defensive lead, load/po_def.py), each playoff possession worth PO_OWN (2) regular-season ones in his own season, MPO (6) in steadying later seasons, PO_WIN (1) inside windows
(1.1; was 2), with the margin adjusted for the opponent: + the opponent team's regular-season offense/defense vs league
(load/po_lead.py).
Lead margin is also adjusted for teammates, offense and defense separately: the four teammates' 3-year o (or d), centred
by season, x 0.5 when they are above average and x 2.0 when below.
Playoff-only Chip Equity (pcepm) = (0.70 x playoff-only regression + 0.30 x opponent-adjusted playoff lead margin, offense
and defense each x n/(n+2000)) x (0.5 + 0.5 x playoff competitive share) (1.1; tested on next-postseason team results).
Single seasons are steadied 40% toward the 3-season window (first full window 1996-99 for the first two seasons), and the
single-season lead margin is shrunk with K = 8000 (window: 8000 too; 2.1). Each season with playoffs then blends in playoff-only
Chip Equity: weight 0.15 x n/(n+500), n = his playoff possessions (0.2 for seasons inside a window). (1.1, tested on next-season team prediction 1997-98..2025-26.)
2-5 year windows (only for players with a rated season in every year of the window) are a weighted average of the single seasons in them (WIN_W: by possessions at 2 and 3 years, by rank within the window at 4 and 5), each steadied 20% (2-year
windows) or not at all (3-5 years).
Writes data.json rw (1-5 year rows), peak (best 2-5 year windows + decades), cerm (playoff model, regular season only)
and empties the old Chip Equity layer (ce, cepeak)."""
import json, numpy as np, pandas as pd
from decimal import Decimal, ROUND_HALF_UP
WL, B, K1, KS, MPO, KPO = 0.25, 0.4, 8000, 8000, 6.0, 2000
WLD = 0.25                   # lead-margin weight on defense (2.1; offense uses WL)
KD = 1.0                     # the defensive half of lead margin is shrunk with KD x the possessions of the offensive half
WLPO = 0.30                  # lead-margin weight in playoff-only Chip Equity
POB, POK = 0.2, 500          # playoff-only Chip Equity blended into each season with playoffs, by his playoff possessions
D = json.load(open("../site/data.json")); S = D["seasons"]; SI = {s: i for i, s in enumerate(S)}
ids = [int(x) for x in D["ids"]]; kOf = {p: k for k, p in enumerate(ids)}
M = pd.read_csv("margin_attr_od.csv")
def vs_opp(x, n, opp):
    """opponent strength in his lead stints minus the season's possession-weighted average"""
    g = x.assign(w=x[opp] * x[n]).groupby("season"); return x[opp] - x.season.map(g.w.sum() / g[n].sum())
M["lead_off"] += vs_opp(M, "lead_poss", "lead_opp").where(M.lead_poss > 0, 0.0)      # stints against better defenses count for more
LEAD = {(int(p), s): (n, o) for p, s, n, o in zip(M.p, M.season, M.lead_poss, M.lead_off)}
DSH = pd.read_csv("def_share.csv")          # defensive credit (the defensive lead on the floor): his possessions as the lead, defensive margin, teammates' 3-year defense
PO = pd.read_csv("po_lead.csv"); POL = {(int(p), s): r for p, s, r in zip(PO.p, PO.season, PO.to_dict("records"))}
# teammate adjustment: in his lead stints, subtract 0.5 x his four teammates' 3-year o and d, centred
# on the season average, so a star carrying a thin roster isn't marked down for his teammates (load/tm_sums.py)
BETA = 0.5
_TM = pd.read_csv("tm_sums.csv"); _g = _TM.assign(wo=_TM.tmo * _TM.n, wd=_TM.tmd * _TM.n).groupby(["stype", "season"])
_co = (_g.wo.sum() / _g.n.sum()).to_dict(); _cd = (_g.wd.sum() / _g.n.sum()).to_dict()
TMA = {(int(p), s_, t): (o - _co[(t, s_)], d - _cd[(t, s_)]) for p, s_, t, o, d in zip(_TM.p, _TM.season, _TM.stype, _TM.tmo, _TM.tmd)}
# per side: where his teammates were below average (offense or defense), give back two and a half times their shortfall (x2.5; was x2.0);
# where they were above average, take off half (x0.5). Tested 1997-2026: better next-season player and team prediction.
BETA_WEAK = 2.5
bet = lambda a: BETA_WEAK if a < 0 else BETA
DSH["dlead"] += vs_opp(DSH, "dposs", "dopp")      # and on defense, against better offenses
_g = DSH.assign(w=DSH.dtm * DSH.dposs).groupby("season"); _cdd = (_g.w.sum() / _g.dposs.sum()).to_dict()
DEF = {}
for p, s_, n_, d_, t_ in zip(DSH.p, DSH.season, DSH.dposs, DSH.dlead, DSH.dtm):
    ad = t_ - _cdd[s_]; DEF[(int(p), s_)] = (n_, d_ - bet(ad) * ad)
OFF = {}
for k_, (n_, o_) in LEAD.items():
    ao = TMA.get((k_[0], k_[1], "rs"), (0.0, 0.0))[0]; OFF[k_] = (n_, o_ - bet(ao) * ao)
# per player-season: (offensive lead possessions, offensive lead margin, defensive credit possessions, defensive margin)
LEAD = {k_: (*OFF.get(k_, (0.0, 0.0)), *DEF.get(k_, (0.0, 0.0))) for k_ in set(OFF) | set(DEF)}
for k_, q in POL.items():
    if q["n"] > 0:
        ao, ad = TMA.get((k_[0], k_[1], "po"), (0.0, 0.0)); bo, bd = bet(ao), bet(ad); q["lead_t"] -= bo * ao + bd * ad; q["off_t"] -= bo * ao; q["de_t"] -= bd * ad
# playoff defense: all of it to the defensive lead on the floor, like the regular season (load/po_def.py), teammate-
# adjusted the same way. dn / de_m = his playoff defensive possessions and margin. POD = the part not kept by the lead
# (2.1: all of it; was half).
POD = 1.0
# The playoff-only ratings shown on their own (leaderboards, title runs) give the defensive lead half and the lead on offense the
# other half: one postseason is too small a sample to hand one defender a whole team's defense. Season ratings use POD.
POD_LIST = 0.5
PDF = pd.read_csv("po_def.csv"); _g = PDF.assign(w=PDF.dtm * PDF.dposs).groupby("season"); _cpd = (_g.w.sum() / _g.dposs.sum()).to_dict()
PDEF = {}
for p, s_, n_, d_, t_ in zip(PDF.p, PDF.season, PDF.dposs, PDF.dlead, PDF.dtm):
    ad = t_ - _cpd[s_]; PDEF[(int(p), s_)] = (n_, d_ - bet(ad) * ad)
for k_, q in POL.items():
    na = q["n"] if q["n"] > 0 else 0.0; nb, db = PDEF.get(k_, (0.0, 0.0)); dn = (1 - POD) * na + POD * nb
    q["dn"] = dn; q["de_m"] = ((1 - POD) * na * q["de_t"] + POD * nb * db) / dn if dn > 0 else 0.0
    ds = (1 - POD_LIST) * na + POD_LIST * nb; q["dn_list"] = ds; q["de_list"] = ((1 - POD_LIST) * na * q["de_t"] + POD_LIST * nb * db) / ds if ds > 0 else 0.0
C = pd.read_csv("comp_share.csv"); COMP = {(int(p), s): (a, b) for p, s, a, b in zip(C.p, C.season, C.comp, C.t_comp)}
def comps(p, seas, K, po_seas=None, pw=None):
    no = so = nd = sd = ca = cb = 0.0
    for s in seas:
        v = LEAD.get((p, s)); c = COMP.get((p, s))
        if v:
            if v[0] > 0: no += v[0]; so += v[0] * v[1]
            if v[2] > 0: nd += v[2]; sd += v[2] * v[3]
        if c: ca += c[0]; cb += c[1]
    if cb <= 0: return None
    for s in (seas if po_seas is None else po_seas):      # playoff stints, opponent-adjusted, x MPO: offense to the lead, defense to the defensive lead
        q = POL.get((p, s))
        m = MPO if pw is None else pw(s)                    # playoff weight for that season (see value)
        if q and q["n"] > 0: w = m * q["n"]; no += w; so += w * q["off_t"]
        if q and q["dn"] > 0: w = m * q["dn"]; nd += w; sd += w * q["de_m"]
    lo = so / (no + K) if no + K > 0 else 0.0; ld = sd / (nd + K * KD) if nd + K * KD > 0 else 0.0
    return lo + ld, lo, ld, ca / cb
disp = {w: pd.read_csv(f"../cepm/disp{w}.csv") for w in (1, 2, 3, 4, 5)}
# Taking out 3-point luck narrows the spread between players by about 4%; SCALE puts it back where it was in 1.2 (order unchanged).
# Seasons, windows and decades; the playoff-only and playoff-model numbers keep their own scale.
# 2.1: one flat multiplier on every season, window and decade, set so the spread is about 16% wider than in 1.3. Nobody's rank changes.
SCALE = 0.95
# 3-point luck (1.3): change in the 1- and 3-season regression (and decades)
# when both teams' threes are set to what the shooters normally make (update/luck3.py). Lead margin, and who counts as the lead, are unchanged.
LUCK = pd.read_csv("luck3.csv", dtype={"w": str})
def unluck(d, w):
    m = d[["player", "window_end"]].merge(LUCK[LUCK.w == str(w)], on=["player", "window_end"], how="left"); d = d.copy()
    for c, e in (("rapm", "dr"), ("o_rapm", "do"), ("d_rapm", "dd")): d[c] = d[c].values + m[e].fillna(0).values
    return d
for w in (1, 3): disp[w] = unluck(disp[w], w)
c3 = disp[3]; C3 = {(int(p), s): (r, o, d) for p, s, r, o, d in zip(c3.player, c3.window_end, c3.rapm, c3.o_rapm, c3.d_rapm)}
TOT = lambda r, d, lo, ld: (1 - WL) * r + WL * lo + WLD * ld + (WL - WLD) * d      # the total: offense at WL, defense at WLD
SOFT = lambda sh: 0.5 + 0.5 * sh          # half the minutes-share penalty
def po_lead(q, n="dn", m="de_m"):
    """playoff-only lead margin, offense and defense shrunk separately (defense with KD x the possessions)"""
    if not q: return 0.0, 0.0
    lo = q["off_t"] * q["n"] / (q["n"] + KPO) if q["n"] > 0 else 0.0
    return lo, (q[m] * q[n] / (q[n] + KPO * KD) if q[n] > 0 else 0.0)
# playoff-only Chip Equity per player-season (same formula as the pcepm rows below), for the playoff blend
PCV = {}
for k_, si_, v_, o_, d_, poss_, rank_, n_ in json.load(open("pcepm_raw.json")):
    q_ = POL.get((ids[k_], S[si_])); sh_ = q_["po_share"] if q_ and np.isfinite(q_["po_share"]) else 0.6
    lo_, ld_ = po_lead(q_); sh_ = SOFT(sh_)
    PCV[(ids[k_], si_)] = (((1 - WLPO) * v_ + WLPO * (lo_ + ld_)) * sh_, ((1 - WLPO) * o_ + WLPO * lo_) * sh_, ((1 - WLPO) * d_ + WLPO * ld_) * sh_, poss_)
# Playoff weight. A single season counts its own playoff stretches PO_OWN x and blends in up to POB1 of its playoff-only
# Chip Equity; earlier postseasons count the full MPO x in the three-year steadying. Seasons inside a 2-5 year window
# count their playoff stretches PO_WIN x and blend up to POB_WIN. (Tested 1997-2026 on next-season prediction.)
PO_OWN, POB1, PO_WIN, POB_WIN = 2.0, 0.15, 1.0, 0.2
# The season in progress: B_CUR of it from the three-year number (B once complete; both 40% now).
B_CUR = 0.4; INPROG = (D.get("inprog") or {}).get("season")
# Play-type scoring (1.1): points above league per 100 possessions on transition, putback, rim, mid-range and three
# attempts (league points per attempt by type, that season), standardized within the season (mean weighted by possessions,
# players with 500+). Each single season adds PTW x that z-score to its total and offense. Tested 1997-2026.
PTW = 0.05
_pt = pd.DataFrame(D["pt"]["rows"], columns=D["pt"]["cols"]); _pt = _pt[_pt.pos > 0]
_TY = ["transition", "putback", "rim", "mid", "three"]
_lgp = _pt.groupby("s")[[f"{x}_fga" for x in _TY] + [f"{x}_pts" for x in _TY]].sum()
_sc = sum(_pt[f"{x}_pts"] - _pt[f"{x}_fga"] * _pt.s.map(_lgp[f"{x}_pts"] / _lgp[f"{x}_fga"]) for x in _TY) * 100 / _pt.pos
_pt = _pt.assign(sc=_sc.values); _q = _pt[_pt.pos >= 500]
_mu = _q.groupby("s").apply(lambda x: np.average(x.sc, weights=x.pos), include_groups=False); _sd = _q.groupby("s").sc.std()
PTZ = {(ids[k], s_): (v - _mu[s_]) / _sd[s_] for k, s_, v in zip(_pt.k, _pt.s, _pt.sc) if s_ in _mu.index}
_bx = pd.read_csv("box_adj.csv"); BOX = {(int(p), s): (o, d) for p, s, o, d in zip(_bx.p, _bx.season, _bx.o, _bx.d)}
def boxed(v, p, s, poss):
    """a single season with the box score adjustment added (load/box_adj.py)"""
    bo, bd = BOX.get((p, s), (0.0, 0.0)); q = SCALE * poss / (poss + 1000); return v[0] + q * (bo + bd), v[1] + q * bo, v[2] + q * bd
def value(p, si, w, r, o, d, b=None, win=False):
    own = PO_WIN if win else PO_OWN; blend = POB_WIN if win else POB1
    steady = (lambda s: PO_WIN) if win else (lambda s: MPO if SI[s] < si else PO_OWN)
    seas = [S[x] for x in range(max(0, si - w + 1), si + 1)]; c = comps(p, seas, K1, pw=lambda s: own)
    if c is None: return None
    ln, lo, ld, sh = c
    if w == 1:
        j = max(si, 2); rr = C3.get((p, S[j]), (r, o, d)); x = comps(p, [S[t] for t in range(j - 2, j + 1)], KS, pw=steady)
        Bw = (B_CUR if S[si] == INPROG else B) if b is None else b
        r, o, d = [(1 - Bw) * a + Bw * c_ for a, c_ in zip((r, o, d), rr)]
        if x: ln, lo, ld = [(1 - Bw) * a + Bw * c_ for a, c_ in zip((ln, lo, ld), x[:3])]
    out = tuple(x * SOFT(sh) for x in (TOT(r, d, lo, ld), (1 - WL) * o + WL * lo, (1 - WLD) * d + WLD * ld))
    pc = PCV.get((p, si)) if w == 1 else None
    if pc:
        a = blend * pc[3] / (pc[3] + POK); out = tuple((1 - a) * x + a * y for x, y in zip(out, pc[:3]))
    z = PTZ.get((p, si), 0.0) if w == 1 else 0.0
    if z: out = (out[0] + PTW * z, out[1] + PTW * z, out[2])
    return tuple(SCALE * x for x in out)
def split(r, o, d):
    """Offense/defense scaled to add up to the total: the gap between the total fit and the split fit is shared in
    proportion to |o| and |d|, then rounded so the 1-decimal numbers on the site add up exactly."""
    gap = r - (o + d); a, b = abs(o), abs(d); t = a + b
    o += gap * (a / t if t else 0.5); d += gap * (b / t if t else 0.5)
    O1 = round(o, 1); R1 = float(Decimal(round(r, 2)).quantize(Decimal("0.1"), ROUND_HALF_UP))   # how the site shows the stored total (JS toFixed)
    return O1, round(R1 - O1, 1)
MINP = {2: 3000, 3: 4500, 4: 6000, 5: 7500}
rw_rows, rw_n, best, bestx = [], {}, {}, {}   # bestx: (k, w, kind) -> best window by total (0) / offense (1) / defense (2)
# Multi-year windows = a weighted average of his steadied single seasons in the window (WIN_W), so a window
# can never rate higher than his best season in it (a pooled fit, unsteadied, could).
# Each season in a window is steadied less than a lone season (40%), since the window average already smooths it:
# 20% inside a 2-year window, none inside 3-5 year windows (tested 1997-2026 on next-season prediction).
WIN_B = {1: B, 2: 0.2, 3: 0.0, 4: 0.0, 5: 0.0}
# How the seasons in a window are weighted (1.1): (possession exponent g, decay dk by the season's rank in the window).
# 2 and 3 years: by possessions; 4 years: about 46/28/16/10
# from the strongest season down; 5 years: about 61/24/10/4/2. Picked by how well each window length predicts next
# season's team net rating (1997-2026, and 2012-13 on); every weighting is still an average, so a window never rates
# above the best season in it.
WIN_W = {2: (1.0, 1.0), 3: (1.0, 1.0), 4: (0.0, 0.6), 5: (0.0, 0.4)}
SVB = {b_: {} for w_, b_ in WIN_B.items() if w_ > 1}; SV = {}
d1_ = disp[1]
for p, r, o, dd, we, poss in zip(d1_.player, d1_.rapm, d1_.o_rapm, d1_.d_rapm, d1_.window_end, d1_.poss):
    si = SI.get(we)
    if si is None or kOf.get(int(p)) is None: continue
    for b_ in SVB:
        v = value(int(p), si, 1, r, o, dd, b_, win=True)
        if v is not None: SVB[b_][(int(p), si)] = (*v, float(poss))
    v = value(int(p), si, 1, r, o, dd)
    if v is not None: SV[(int(p), si)] = (*boxed(v, int(p), we, float(poss)), float(poss))
SHOWN_W = {2: (0.6, 0.4), 3: (0.6, 0.25, 0.15), 4: (0.55, 0.25, 0.12, 0.08), 5: (0.61, 0.24, 0.10, 0.04, 0.01)}
def window_value(p, si, w):
    # 2-5 year windows (Dec 2026): his single seasons as shown, weighted by rank in the window, best first
    # (2 years 60/40, 3 years 60/25/15, 4 years 55/25/12/8, 5 years 61/24/10/4/1), so a window reads off the season numbers.
    # Next-season team net 1998-99..2025-26 against the earlier recipe (re-steadied seasons, playoffs once):
    # 2 yr corr 0.749 vs 0.751, rmse 3.44 vs 3.49; 3 yr 0.688 vs 0.694, 3.87 vs 3.74; 4 yr 0.636 vs 0.645, 4.26 vs 3.97;
    # 5 yr 0.587 vs 0.590, 4.20 vs 4.19.
    if w in SHOWN_W:
        if si - w + 1 < 0: return None
        xs = [SV.get((p, t)) for t in range(si - w + 1, si + 1)]
        if any(x is None for x in xs): return None
        xs = sorted(xs, key=lambda x: -x[0]); q = SHOWN_W[w]
        return tuple(sum(x[j] * c for x, c in zip(xs, q)) for j in range(3))
    sv = SVB[WIN_B[w]]
    if si - w + 1 < 0: return None
    xs = [sv[(p, t)] for t in range(si - w + 1, si + 1) if (p, t) in sv]
    if len(xs) < w: return None          # a w-year window needs a rated season in every one of its w years
    g, dk = WIN_W[w]                     # weight = possessions^g x dk^(rank of the season by total in the window, 0 = best)
    rk = {i: r_ for r_, i in enumerate(sorted(range(len(xs)), key=lambda i: -xs[i][0]))}
    wt = [(x[3] ** g if g else (1.0 if x[3] > 0 else 0.0)) * dk ** rk[i] for i, x in enumerate(xs)]
    tot = sum(wt)
    if not xs or tot <= 0: return None
    return tuple(sum(x[j] * q for x, q in zip(xs, wt)) / tot for j in range(3))
for w in sorted(disp):
    d = disp[w]
    out = []
    for p, r, o, dd, we, poss in zip(d.player, d.rapm, d.o_rapm, d.d_rapm, d.window_end, d.poss):
        p = int(p); k = kOf.get(p); si = SI.get(we)
        if k is None or si is None: continue
        v = SV[(p, si)][:3] if w == 1 and (p, si) in SV else window_value(p, si, w) if w > 1 else None
        if v is None: continue
        out.append((k, si, w, v[1], v[2], v[0], poss))
        if w >= 2 and poss >= MINP[w]:
            b = best.get((k, w))
            if b is None or v[0] > b[0]: best[(k, w)] = v
            O1, D1 = split(v[0], v[1], v[2])
            for kind, val in ((0, v[0]), (1, O1), (2, D1)):
                b = bestx.get((k, w, kind))
                if b is None or val > b[0]: bestx[(k, w, kind)] = (val, v[0], O1, D1, si)
    R = pd.DataFrame(out, columns=["k", "s", "w", "o", "d", "r", "poss"])
    R["rank"] = R.groupby("s").r.rank(ascending=False, method="min").astype(int)
    if w <= 5:
        for s_, gg in R.groupby("s"): rw_n[f"{s_}_{w}"] = int(len(gg))
        rw_rows += [[int(a), int(b_), int(c_), *split(r_, o, dd_), round(r_, 2), int(rk), int(round(ps))] for a, b_, c_, o, dd_, r_, ps, rk in zip(R.k, R.s, R.w, R.o, R.d, R.r, R.poss, R["rank"])]
# decades: the same recipe on one pooled fit, with the possession-weighted box score adjustment of his seasons added
NP1 = {(int(p), s): float(n) for p, s, n in zip(d1_.player, d1_.window_end, d1_.poss)}
def dec_box(p, seas):
    xs = [(NP1[(p, s)], *BOX.get((p, s), (0.0, 0.0))) for s in seas if (p, s) in NP1]; n = sum(x[0] for x in xs)
    return (sum(x[0] * x[1] for x in xs) / n, sum(x[0] * x[2] for x in xs) / n) if n else (0.0, 0.0)
DS = D["peak"]["ds"]; prow, pn = [], []
for j, name in enumerate(DS):
    if name.startswith("Peak"):
        w = int(name.split()[1][0]); items = sorted(((v[0], k, v) for (k, ww), v in best.items() if ww == w), reverse=True)
    else:
        f = {"1990s CEPM": ("ddec1990.csv", "1996-97", "1999-00"), "2000s CEPM": ("ddec2000.csv", "2000-01", "2009-10"), "2010s CEPM": ("ddec2010.csv", "2010-11", "2019-20"), "2020s CEPM": ("ddec2020.csv", "2020-21", S[-1])}[name]
        dd_ = unluck(pd.read_csv(f"../cepm/{f[0]}"), f[0][1:-4]); dd_ = dd_[dd_.poss >= 3000]; seas = [S[x] for x in range(SI[f[1]], SI[f[2]] + 1)]; items = []
        for p, r, o, de in zip(dd_.player, dd_.rapm, dd_.o_rapm, dd_.d_rapm):
            k = kOf.get(int(p)); c = comps(int(p), seas, K1) if k is not None else None
            if c: sh_ = SCALE * SOFT(c[3]); bo, bd = (SCALE * x for x in dec_box(int(p), seas)); t_ = TOT(r, de, c[1], c[2]) * sh_ + bo + bd; items.append((t_, k, (t_, ((1 - WL) * o + WL * c[1]) * sh_ + bo, ((1 - WLD) * de + WLD * c[2]) * sh_ + bd)))
        items.sort(reverse=True)
    pn.append(len(items))
    for rk, (v, k, x) in enumerate(items, 1): prow.append([k, j, *split(x[0], x[1], x[2]), round(x[0], 2), rk])
# playoff model: regular-season-only 3-year CEPM in the same formula
rs3 = pd.read_csv("../cepm/cepm3_rs.csv"); cerm = []
for p, r, de, we in zip(rs3.player, rs3.rapm, rs3.d_rapm, rs3.window_end):
    k = kOf.get(int(p)); si = SI.get(we)
    if k is None or si is None: continue
    c = comps(int(p), [S[x] for x in range(max(0, si - 2), si + 1)], K1, po_seas=[S[x] for x in range(max(0, si - 2), si)])   # earlier postseasons only
    if c: cerm.append([k, si, round(TOT(r, de, c[1], c[2]) * c[3], 3)])
# playoff-only Chip Equity
pc = []
for k, si, v, o, d, poss, rank, n in json.load(open("pcepm_raw.json")):   # playoff-only regression rows, as fit
    q = POL.get((ids[k], S[si])); sh = q["po_share"] if q and np.isfinite(q["po_share"]) else 0.6
    lo, ld = po_lead(q, "dn_list", "de_list"); sh = SOFT(sh)
    pc.append([k, si, ((1 - WLPO) * v + WLPO * (lo + ld)) * sh, ((1 - WLPO) * o + WLPO * lo) * sh, ((1 - WLPO) * d + WLPO * ld) * sh, poss, n])
PC = pd.DataFrame(pc, columns=["k", "si", "v", "o", "d", "poss", "n"]); PC["rank"] = PC.groupby("si").v.rank(ascending=False, method="min").astype(int)
D["pcepm"] = [[int(a), int(b), round(c, 2), *split(c, e, f_), int(g_), int(h), int(i)] for a, b, c, e, f_, g_, h, i in zip(PC.k, PC.si, PC.v, PC.o, PC.d, PC.poss, PC["rank"], PC.n)]
D["rw"] = {"rows": rw_rows, "n": rw_n, "src": "Chip Equity: 75% CEPM ridge regression + 25% lead margin at each end, plus a small box score adjustment (each end credited to its lead on the floor), times (0.5 + 0.5 x share of competitive minutes); seasons with playoffs blend in playoff-only Chip Equity"}
D["peak"] = {"ds": DS, "n": pn, "rows": prow}
# each player's best 2- to 5-year stretch by total, by offense and by defense, with the window's last season
D["peakx"] = {"cols": ["k", "w", "kind", "r", "o", "d", "end"], "rows": [[int(k), int(w), kind, round(r, 2), o, d, int(si)] for (k, w, kind), (_, r, o, d, si) in bestx.items()]}; D["cerm"] = cerm; D["ce"] = {"rows": [], "n": {}}; D["cepeak"] = {"ds": [], "n": [], "rows": []}
# garbage-time-filtered team net rating and SRS (load/team_srs.py), one row per regular-season team row: [abbr index, season index, net, SRS, O-SRS, D-SRS]
TSR_ = pd.read_csv("team_srs.csv"); TSRK = {(int(t_), s_): (n_, r_, o_) for s_, t_, n_, r_, o_ in zip(TSR_.season, TSR_.team, TSR_.net_f, TSR_.srs_f, TSR_.osrs_f)}
D["tsrs"] = []
for a_, s_, t_ in zip(D["T"]["a"], D["T"]["s"], D["T"]["t"]):
    x_ = TSRK.get((int(D["teamIds"][a_]), S[s_])) if t_ == 0 else None
    if x_: O_ = round(float(x_[2]), 1); R_ = round(float(x_[1]), 1); D["tsrs"].append([a_, s_, round(float(x_[0]), 1), R_, O_, round(R_ - O_, 1)])   # net, SRS, offensive SRS, defensive SRS
json.dump(D, open("../site/data.json", "w"), separators=(",", ":"), allow_nan=False)
nm = D["names"]; print("rw rows", len(rw_rows), "| peaks", dict(zip(DS, pn)))
for j, name in enumerate(DS[:4]): print(name, ", ".join(f"{nm[r[0]]} {r[4]:+.2f}" for r in [x for x in prow if x[1] == j][:8]))
one = sorted([r for r in rw_rows if r[2] == 1 and r[1] > 0 and r[7] >= 1500], key=lambda r: -r[5]); seen = set(); top = []
for r in one:
    if r[0] in seen: continue
    seen.add(r[0]); top.append(f"{nm[r[0]]} {S[r[1]]} {r[5]:+.2f}")
    if len(top) == 10: break
print("best single seasons:", ", ".join(top))
