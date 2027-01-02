"""Defensive credit (load/def_credit.py): one lead per stint, and the solo-lineup part uses only the last three seasons."""
import os, sys
import numpy as np, pandas as pd, pytest
LOAD = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "load")


@pytest.fixture
def dc(tmp_path, monkeypatch):
    (tmp_path / "load").mkdir(); (tmp_path / "cepm").mkdir()
    row = lambda p, s, d: dict(player=p, window_end=s, d_rapm=d)
    pd.DataFrame([row(1, "2020-21", 9.0), row(2, "2020-21", 1.0)]).to_csv(tmp_path / "cepm/disp1.csv", index=False)
    pd.DataFrame([row(1, "2020-21", 2.0)]).to_csv(tmp_path / "cepm/disp3.csv", index=False)
    pd.DataFrame([(1, "2017-18", 9e6, 1e3), (1, "2019-20", 2000.0, 1000.0)], columns=["p", "season", "num", "den"]).to_csv(tmp_path / "load/solo_base.csv", index=False)
    pd.DataFrame([(1, "2020-21", 1000.0, 1000.0)], columns=["p", "season", "num", "den"]).to_csv(tmp_path / "load/solo.csv", index=False)
    monkeypatch.chdir(tmp_path / "load"); monkeypatch.syspath_prepend(LOAD); sys.modules.pop("def_credit", None)
    import def_credit
    return def_credit


def test_scores(dc):
    s = dc.scores()
    assert s[(1, "2020-21")] == pytest.approx(2.0 + 0.5 * 3000 / 4000)      # 3-year rating first, 2017-18 is outside the window
    assert s[(2, "2020-21")] == pytest.approx(1.0)                     # 1-year rating when there's no 3-year one


def test_one_lead(dc):
    w = dc.shares(np.array([[1, 2, 3, 4, 5], [6, 7, 2, 9, 10]]), {(1, "s"): 1.0, (2, "s"): 2.0, (3, "s"): 0.0}, "s")
    assert w.tolist() == [[0, 1, 0, 0, 0], [0, 0, 1, 0, 0]]
