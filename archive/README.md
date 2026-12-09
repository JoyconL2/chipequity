# Archive

Scripts that are no longer part of the build. They are kept so that every result quoted in the README, the
patch notes and `METHOD.txt` can still be traced to the code that produced it. Nothing here is run by the daily
update, the tests or `run_pipeline.sh`.

Each file sits at its original path (`archive/load/ce_build.py` was `load/ce_build.py`), so `git log --follow`
shows its full history. The files are as they were when last used: they read their inputs from paths relative
to their old folder and may need those adjusted to run again.

## Superseded versions

The current file is in the right-hand column.

| Archived | What it was | Replaced by |
|---|---|---|
| `load/ce_build.py` | Chip Equity v1: regression x load (minutes share) | `load/chip_build.py` |
| `load/ce_build2.py` | Chip Equity v2: regression + lead margin x competitive share + on-ball term | `load/chip_build.py` |
| `load/ce_variants.py`, `load/final_ce.py` | Variants of the v1 formula and a candidate v2 formula | `load/chip_build.py` |
| `load/margin_attr.py`, `load/margin_attr_x.py` | Earlier ways to credit a lineup's margin to its players | `load/margin_attr_od.py` (offense/defense split) |
| `load/po_cerm.py` | Playoff-model inputs with earlier postseasons' lead margin | `cerm` rows written by `load/chip_build.py` |
| `pomodel/ce_playoffs.py`, `ce_playoffs_fac.py`, `ce_playoffs_min.py`, `ce_playoffs_v2.py` | Series-model tests of Chip Equity vs the regression | `pomodel/fit_playoffs.py`, `pomodel/team_feats.py` |
| `hist80/export_pre97.py` | 1980-96 page data from the original v1 estimate | `hist80/pre97_11.py` (1.1 treatment) |
| `cur/proj_priors.py` | Wrote an earlier projection's coefficients | `cur/proj_final.py` |

## Experiments

Tests of ideas that were measured and not adopted (or whose result is already in the shipped model). The
README and `METHOD.txt` quote their results.

| Archived | Question tested |
|---|---|
| `load/big_search.py` | Exhaustive search over Chip Equity's levers (on-ball bonus, usage/stint load, plain margin, era minutes, ...) |
| `load/alpha_test.py` | Lighter minutes weight (CompShare ^ alpha) |
| `load/comp_test.py` | Competitive-minutes share over different windows |
| `load/grid_t25.py` | Usage weighting of the lead-margin rule |
| `load/lead_cmp.py`, `load/lead_eval.py`, `load/lead_prop.py` | Lead-player rules, including proportional lead credit |
| `load/margin_eval.py` | Margin-crediting schemes compared |
| `load/po_test.py` | Folding opponent-adjusted playoff lead margin into Chip Equity |
| `load/tm_test.py` | Strength of the teammate adjustment (0 to 1) |
| `load/onoff.py`, `load/costar.py`, `load/ctx_onoff.py` | Raw, co-star and star-controlled on/off |
| `load/usage_single.py` | Minutes vs usage as the load term in single seasons |
| `load/gen_cerm.py` | Playoff-model input variants from the search |
| `cepm/box_prior_pt.py`, `playtypes/pt_prior_feats.py`, `playtypes/pt_test.py` | Play types in the box prior and as a next-season predictor |
| `factors/eval_ideology.py` | Checks on the six-factor ratings |
| `pomodel/style_test.py` | Style-matchup terms in the series model |
| `cur/proj_lab2.py` ... `cur/proj_lab26.py` (not 5, 7, 9-12) | Preseason projection experiments: minutes allocation, recency weighting, returning stars, rating comparisons for next-season team results |
| `cur/proj_best.py` | Most accurate preseason projection variant (not shipped) |

`cur/proj_lab.py`, `proj_lab5.py`, `proj_lab7.py`, `proj_lab9.py` to `proj_lab12.py` are **not** archived:
`cur/proj_final.py` (the shipped projection) loads code from them.

## One-off migrations

Scripts that changed the frozen history in `base/` once. Their output is already in `base/`.

| Archived | What it did |
|---|---|
| `site/add_box_extra.py` | Added 2PM, FTM, OREB, DREB and PF to the player rows |
| `load/add_load.py` | Added average stint length per player-season |
| `load/add_one_year.py` | Added 1-year windows to the rating rows |
| `load/ptm_build.py` | Added teams per player-season for traded players |
| `cepm/rerun2026.sh` | Re-ran the 2025-26 windows once |
