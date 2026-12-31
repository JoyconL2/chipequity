import os, sys
import pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "update"))
import offball as O


def test_off_ball_types_only_and_traded_players_are_summed():
    pl = pd.DataFrame([(7, "A", 2026, "cut", 5, 10, 14), (7, "B", 2026, "cut", 3, 4, 6), (7, "B", 2026, "cut", 3, 4, 6), (7, "A", 2026, "off_screen", 5, 9, 11),
                       (7, "A", 2026, "spot", 5, 8, 9), (7, "A", 2026, "iso", 5, 50, 60)], columns=["PLAYER_ID", "Team", "year", "playtype", "GP", "Poss", "Points"])
    cs = pd.DataFrame([(7, 2026, 3, 8.0), (7, 2017, 2, 5)], columns=["PLAYER_ID", "year", "CATCH_SHOOT_FG3M", "CATCH_SHOOT_FG3A"])
    hu = pd.DataFrame([(7, 2026, 12)], columns=["PLAYER_ID", "year", "SCREEN_ASSISTS"])
    assert O.rows(pl, cs, hu, {7: 0}, ["2016-17", "2025-26"]) == [[0, 0, 0, 0, 0, 0, 2, 5, -1], [0, 1, 31, 40, 11, 20, 3, 8, 12]]
