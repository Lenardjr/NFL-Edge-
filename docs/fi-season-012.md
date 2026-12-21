# FI-SEASON-012 — Availability-adjusted player value

Status: **completed diagnostic, no policy promotion**. [GitHub Actions run 50825043439](https://github.com/Lenardjr/NFL-Edge-/actions/runs/50825043439) succeeded (evaluation, upload, archive). [Aggregate receipt](../data/fi_draft_research/season-availability-value-run-50825043439-1.json); artifact `fi-season-availability-value` ID 17447837479. Headline metrics independently checked in local and cloud receipts.

## Method

Frozen FI-SEASON-011 artifact 17447080974; validated SHA-256 for scored panel, roster ledger, full claim ledger and summary. Reconstruction uses same seeds, drafts, W3–4 warmup, rotating priority, opponents, forecast, eligibility, dated-out/bye masks, and W5–12 transactions. Two reference policies (reserve surplus primary, recent-performance baseline sensitivity), 160 original draft rooms, 320 correlated policy-room trajectories, 3,200 focal roster-week rows and 33,280 manager claim records exactly verified against prior run including submitted claims, winners, drops, prioritization, gain tolerance 1e-9, starting lineups. No new acquisition policy or counterfactual transactions.

For each decision w (2,560 preclaim snapshots), every archived score row (5,885 unique player-week rows in 2021–24) classified as already rostered by focal manager, owned by opponent, ineligible, or eligible unowned. 470,800 candidate-room rows: 235,400 per reference; 46,080 ranking slots (including abstentions), one per NFL RB/WR/TE per room/week/model/stage. Re-rank frozen recent and role probabilities within broad, eligible unowned, and actionable sets. Actionable: best legal add/drop among **all** scored eligible free candidates beats fixed 1-point reserve-surplus projected utility hurdle; fixed three-week role forecasts, 20% bench excess over preclaim top-five positional median available replacement. No actual points or future label used in utility. Grade after all preclaim choice logs are frozen. Known blocked player recorded; same eligibility and future bye masks as 011, not confirmed active status. No automatic acquisition, no claim success assumed.

## Ranking funnel (reserve-surplus reference)

| Result | Recent model | Role model |
|---|---:|---:|
| Broad top-ranked early hits | 280 | 520 |
| Of those, free | 67 | 103 |
| Of those, positive over hurdle | 12 | 8 |
| Re-ranked free top early hits | 208 | 239 |
| Re-ranked free top sustained hits | 365 | 471 |
| Re-ranked actionable top early hits | 31 | 48 |
| Re-ranked actionable top sustained hits | 87 | 115 |
| Actionable nonempty alerts | 651 | 651 |
| Actionable unresolved | 77 | 54 |

Each row of each model/stage has 3,840 potential slots; 651 actionable alerts = 17.0% slots; 3,189 abstentions. Early defined as observed W below threshold and both W+1 and W+2 >=RB/WR12, TE10 PPR. Documented event, not imputed zeros. 48/651 vs 31/651 early hit precision (7.37% vs 4.76%), +54.8% relative count. 115/651 vs 87/651 documented sustained (17.67% vs 13.36%). Full reference candidate pool contains 4,040 repeated strict early rows, 2,446 free (60.5%), 169 with gain above hurdle (4.18% of all; 6.91% of free); 128 free early rows on original shortlist, actual focal wins 2. Not all 169 accessible simultaneously (one transaction/week), not guaranteed acquisition.

| Configuration | All strict early room-events | Eligible free | Actionable | Recent top actionable early | Role top actionable early |
|---|---:|---:|---:|---:|---:|
| 8b2 | 808 | 654 | 50 | 7 | 13 |
| 8b5 | 808 | 560 | 11 | 4 | 7 |
| 12b2 | 1212 | 728 | 98 | 19 | 27 |
| 12b5 | 1212 | 504 | 10 | 1 | 1 |

Reference sensitivity: baseline 779 nonempty actionable alerts per model; recent 55 strict early, role 75 (+36.4%); sustained 105 vs 143. Reserve yearly early ranking counts recent vs role: 2021 5 vs 22; 2022 5 vs 8; 2023 4 vs 8; 2024 17 vs 10. Do not claim general superiority; reused seasons, overlap and correlated rooms. Filtered actionable scores are not learned on this sample: use fixed prior reserve hurdle. 101 unique strict early player-weeks across broad original panel; in reserve reference, unique free in at least one room: 88,84,78,56 (8b2,8b5,12b2,12b5), actionable in at least one: 28,7,45,7. Counts across configurations cannot be added as independent players.

## Decision

Keep role model as a watchlist research candidate, separate probability/ownership/roster-value, no add/drop promotion. The diagnostic helps explain 011's failure: many broad top-ranked events were unavailable; after re-ranking free and then qualifying legal roster opportunities, role evidence improves hit counts relative to recent scoring in three of four reused years, but actual points and causal benefit remain unproved. Future tests should be frozen and independent, not retuned on 2021–24. See [proposed prospective watchlist protocol](fi-prospective-watchlist-protocol.md), and next transition to independently validated preseason draft cost/ADP evaluation. Actual ownership, real waiver success, ESPN superiority, championships, and expected fantasy point benefit of this new ranking remain unproven. No live transactions.

Source: [research/fi_season_availability_value.py](../research/fi_season_availability_value.py).
