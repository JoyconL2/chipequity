"""Starting fives for the team pages (update/starters.py)."""
import importlib.util, os
import pandas as pd
p = os.path.join(os.path.dirname(__file__), "..", "update", "starters.py")
spec = importlib.util.spec_from_file_location("starters", p); st = importlib.util.module_from_spec(spec); spec.loader.exec_module(st)

def test_most_used_five_and_start_counts():
    a, b = [1, 2, 3, 4, 5], [1, 2, 3, 4, 6]
    n, together, five, starts = st.summarize([("2020-01-03", "3", b), ("2020-01-01", "1", a), ("2020-01-02", "2", a)])
    assert (n, together, five) == (3, 2, a)
    assert dict(map(tuple, starts)) == {1: 3, 2: 3, 3: 3, 4: 3, 5: 2, 6: 1}

def test_tie_goes_to_the_most_recent_five():
    assert st.summarize([("2020-01-01", "1", [1, 2, 3, 4, 5]), ("2020-01-02", "2", [1, 2, 3, 4, 6])])[2] == [1, 2, 3, 4, 6]

def test_tip_is_the_first_stint_of_the_game():
    df = pd.DataFrame(dict(game_id=["1"] * 3 + ["2"], period=[1, 1, 2, 2], start_sec=[500, 720, 720, 720], home_players=["b", "a", "c", "d"]))
    t = st.tips(df); assert list(t.home_players) == ["a"]
