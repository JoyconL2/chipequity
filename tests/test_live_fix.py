"""Live play-by-play: substitutions at a quarter break and the "game end" record don't add possessions."""
import copy
import pytest
from live_fix import fix, possession_tags

H, A = 1, 2


def act(kind, clock, team, sub=None, period=2, **k):
    return dict(actionType=kind, subType=sub, clock=clock, period=period, possession=team, personId=5, **k)


GAME = [act("substitution", "PT12M00.00S", A, "out"), act("substitution", "PT12M00.00S", A, "in"),       # tagged with last quarter's offense
        act("period", "PT12M00.00S", H, "start"), act("2pt", "PT11M40.00S", H, actionNumber=1),
        act("timeout", "PT11M40.00S", A), act("2pt", "PT11M20.00S", A, actionNumber=2), act("period", "PT00M00.00S", H, "end"), act("game", "PT00M00.00S", 0, "end")]


def test_records_without_a_play_follow_the_plays():
    out, _ = fix(copy.deepcopy(GAME))
    assert [a["possession"] for a in out] == [H, H, H, H, A, A, A, A]
    assert out[0]["actionType"] == "period"


def test_opening_zero_and_real_plays_are_untouched():
    g = [act("period", "PT12M00.00S", 0, "start", period=1), act("jumpball", "PT11M58.00S", A, period=1), act("2pt", "PT11M40.00S", H, period=1)]
    assert [a["possession"] for a in possession_tags(copy.deepcopy(g))] == [0, A, H]


def test_a_game_corrected_after_download_is_noticed(tmp_path):
    import json, os, sys
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "update")); import fetch_season as F
    f = tmp_path / "g.json"; f.write_text(json.dumps({"game": {"actions": [{"scoreHome": "2", "scoreAway": "0"}, {"scoreHome": "119", "scoreAway": "128"}]}}))
    assert F.stale(str(f), {"hp": 120, "ap": 128}) and not F.stale(str(f), {"hp": 119, "ap": 128}) and not F.stale(str(tmp_path / "none.json"), {"hp": 1, "ap": 0})
