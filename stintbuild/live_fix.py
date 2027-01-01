"""Small repairs to NBA.com live play-by-play before pbpstats reads it (shared by build_live_json.py and
box_from_live.py):
- a rebound must point back to an earlier missed 2PT / 3PT / free throw. Since 2025-26 an end-of-quarter heave is
  its own action type ("heave"), and some 2026-27 rebounds point to a shot pbpstats can't find; pbpstats then
  crashes on the game, so those few rebounds are dropped.
- 2026-27 files leave personId out of period / game records (it was 0 before).
- plays entered late by the scorer (e.g. two free throws from 2:55 logged after plays at 1:45) are put back in game
  order: within each period, a stable sort by game clock (counting down). A file already in order is unchanged.
- a violation with no subType (seen in 2026-27) gets "unspecified": none of the special kinds pbpstats checks for
  (goaltending, lane, kicked ball...), so it's read as an ordinary violation instead of crashing the game. Same for a
  foul with no subType (one 2024-25 game): read as a foul of no special kind.
- each period opens with its "period start" record: a play logged at the same clock but before it (a 2026-27 game had
  a violation at 12:00 ahead of the start) made pbpstats treat that play as the period start and crash the game; a
  violation logged between the period start and the first play is dropped (no score or possession, and pbpstats can't
  place it).
- the "possession" tag of records that aren't plays (substitutions, timeouts, period / game ends...) follows the plays
  around them. Since 2025-26, substitutions made at a quarter break carry the team that had the ball when the last
  quarter ended, which pbpstats read as an extra zero-second possession; and the "game end" record carries no team,
  which gave both teams a defensive possession."""
import re
from itertools import groupby
_CLK = re.compile(r"PT(\d+)M([\d.]+)S")


def _secs(c):
    m = _CLK.match(c or ""); return float(m.group(1)) * 60 + float(m.group(2)) if m else None
SHOTS = {"2pt", "3pt", "freethrow"}
PLAYS = SHOTS | {"heave", "rebound", "turnover", "steal", "block", "foul", "jumpball", "violation"}


def possession_tags(actions):
    """Within each period, a stretch of records with the same possession tag and no play in it takes the tag of the plays
    before it (at the start of a period: after it). A period's opening 0 (nobody has the ball yet) is left alone."""
    for _, g in groupby(actions, key=lambda a: a.get("period")):
        runs = []                                       # [team, records]
        for a in g:
            t = a.get("possession") or 0
            if runs and (t == runs[-1][0] or not t): runs[-1][1].append(a)
            else: runs.append([t, [a]])
        play = [any(a.get("actionType") in PLAYS for a in r) for _, r in runs]
        for i, (t, r) in enumerate(runs):
            if not t: continue
            if not play[i]:
                j = next((k for k in range(i - 1, -1, -1) if play[k] and runs[k][0]), None)
                if j is None: j = next((k for k in range(i + 1, len(runs)) if play[k]), i)
                t = runs[j][0]
            for a in r: a["possession"] = t
    return actions


def fix(actions):
    # stable sort by (period, clock counting down); actions without a readable clock keep the previous one's place
    key, last = [], (0, 0.0)
    for a in actions:
        sc = _secs(a.get("clock")); last = (a.get("period", last[0]), -sc if sc is not None else last[1]); key.append(last)
    actions = [a for _, _, a in sorted(zip(key, range(len(actions)), actions), key=lambda x: (x[0], x[1]))]
    is_start = lambda a: a.get("actionType") == "period" and a.get("subType") == "start"
    for i, a in enumerate(actions):                     # move each period's start record ahead of its period's first play
        if is_start(a):
            j = i
            while j > 0 and actions[j - 1].get("period") == a.get("period") and not is_start(actions[j - 1]): j -= 1
            if j < i: actions.insert(j, actions.pop(i))
    # a violation logged right after the period start, before any play (clock not yet running), has no possession to
    # belong to and crashes pbpstats; it changes no score or possession, so it's dropped
    out0, opening = [], False
    for a in actions:
        if is_start(a): opening = True; out0.append(a); continue
        if opening and a.get("actionType") == "violation": continue
        if a.get("actionType") not in ("period", "game"): opening = False
        out0.append(a)
    actions = out0
    seen, out, dropped = set(), [], 0
    for a in actions:
        if a.get("personId") in (None, ""): a["personId"] = 0
        if a.get("actionType") in ("violation", "foul") and not a.get("subType"): a["subType"] = "unspecified"
        if a.get("actionType") == "rebound" and a.get("shotActionNumber") not in seen:
            dropped += 1; continue
        if a.get("actionType") in SHOTS and a.get("actionNumber") is not None: seen.add(a["actionNumber"])
        out.append(a)
    return possession_tags(out), dropped
