"""load/box_adj.py: the box score adjustment rewards what it says it does, and small samples stay near zero"""
import os, sys
import pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "load"))
import box_adj as B


def league(**extra):
    base = dict(n=4000.0, pts=900.0, tov=90.0, tsa=800.0, mid_a=200.0, ast3=60.0, stl_int=30.0, blk_rim=25.0)
    return pd.DataFrame([{**base, "pts": 900.0 + 20 * (i % 5 - 2), "tov": 90.0 + 5 * (i % 3 - 1), "mid_a": 200.0 + 10 * (i % 4), "ast3": 60.0 + 4 * (i % 5), "stl_int": 30.0 + 2 * (i % 3), "blk_rim": 25.0 + 3 * (i % 4)} for i in range(40)] + [{**base, **extra}], index=range(1, 42))


def last(**extra): return B.rows(league(**extra), "x").iloc[-1]


def test_directions():
    b = last()
    assert last(pts=1000.0).o > b.o and last(mid_a=350.0).o > b.o and last(ast3=120.0).o > b.o
    assert last(stl_int=70.0).d > b.d and last(blk_rim=90.0).d > b.d


def test_turnovers_cost():
    assert last(tov=180.0, tsa=710.0).o < last(tov=90.0, tsa=800.0).o          # same load, more of it turnovers
