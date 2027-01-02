"""How strong the five opponents on the floor are: the sum of their 3-year regression ratings (1-year if none, -1 if unrated)
at each end. margin_attr_od.py and def_share.py average it over each player's stints as the lead; chip_build.py adds it back,
centred on the season, so a margin built against strong lineups counts for more than the same one against weak lineups."""
import pandas as pd
def ratings():
    """{(player, season): (offense, defense)}"""
    out = {}
    for w in (1, 3):
        d = pd.read_csv(f"../cepm/disp{w}.csv"); out.update({(int(p), s): (o, q) for p, s, o, q in zip(d.player, d.window_end, d.o_rapm, d.d_rapm)})
    return out
