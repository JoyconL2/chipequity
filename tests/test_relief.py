"""Clock relief must not depend on row order, and zero-length lineups must not lose shots."""
import os, sys
import pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "clockbuild"))
import relief


def test_zero_length_lineups_do_not_lose_shots():
    base = dict(game_id="0022600001", period=1, home_team=1, away_team=2, away_players="6-7-8-9-10")
    st = pd.DataFrame([dict(base, start_sec=720.0, end_sec=400.0, home_players="1-2-3-4-5"),
                       dict(base, start_sec=400.0, end_sec=400.0, home_players="1-2-3-4-11"),
                       dict(base, start_sec=400.0, end_sec=400.0, home_players="1-2-3-11-12"),
                       dict(base, start_sec=400.0, end_sec=0.0, home_players="1-2-11-12-13")])
    S = pd.DataFrame([dict(game_id=22600001, period=1, left=float(x), team_id=1, player_id=1, bucket=b, pts=2)
                      for x in range(1, 720) for b in ("late", "early", "hc_early", "other")])
    res = [relief.onoff(q, S) for q in (st, st.iloc[::-1], st.sample(frac=1, random_state=1))]
    assert all(n == len(S) for _, n in res)
    for a, _ in res[1:]: pd.testing.assert_frame_equal(a, res[0][0])
