# FI-PRODUCT-002 — Two-horizon waiver research

Status: research prototype — [cloud validation run 52229648844](https://github.com/Lenardjr/NFL-Edge-/actions/runs/52229648844) succeeded, including pinned-artifact replay, identical export and metrics, six waiver tests, and Streamlit ownership/horizon smoke test. Artifact 18023981851. No live roster integration or model promotion.

The weekly board and frozen FI-SEASON-011 role-watchlist now share player IDs, season/week, cutoff and position. The full research join matched 5,885/5,885 candidate player-weeks with exact position, last team and last record. 5,357 had a rankable current weekly estimate. The 2024 W12 demo includes 198 low-recent-output RB/WR/TE candidates; 158 have two subsequent scheduled games by last-team proxy (53 RB, 69 WR, 36 TE); 40 with a future schedule gap remain monitor-only. Only user-marked free agents appear. In the archive, current bye players can be monitored, not recommended to start. No stash model for QB; immediate QB comparisons remain available in Start this week. The fixed model is a research ranking, not a calibrated probability. Export has a strict feature whitelist; mutating future labels leaves it unchanged.

## Historical comparison
Existing synthetic reserve-surplus preclaim rooms from FI-SEASON-012, 2021–24. No simulated acquisitions or new policy. Rank one player per room/week/position under the same eligibility: synthetic free, not known blocked, rankable current week, both next games scheduled. Grade only after selecting. A sustained hit requires recorded W+1 and W+2 PPR at least 12 RB/WR or 10 TE; strict early additionally requires recorded W below threshold. Outcomes are historical documented events, not inferred zeros; unresolved events counted separately.

| Ranker | Slots | Strict early | Sustained | Unresolved |
| --- | ---: | ---: | ---: | ---: |
| Current weekly baseline | 3840 | 225 | 554 | 492 |
| Prior recent-only breakout model | 3840 | 250 | 425 | 360 |
| Prior role breakout model | 3840 | 244 | 461 | 379 |

Prior actionable subset (fixed prior reserve-surplus add/drop hurdle, not exposed as a real move): 619 slots each. Weekly baseline 47 early, 127 sustained; recent-only 34 early, 93 sustained; role 49 early, 108 sustained. Role neither clearly beats recent-only early detection nor broadly beats the weekly baseline. Results reuse the same four seasons; slots repeat correlated players across synthetic league rooms (321 unique selected player-weeks for role, 574 for weekly baseline, 281 for recent-only in full comparison). Not actual independent claims, win rates, ESPN superiority or evidence of causal roster value. The demo permits current-bye monitoring; comparison excludes current-bye/unrankable candidates, so comparison does not validate that subset. No real-world roster action. Future validation must freeze ranking and assess on unseen seasons.

Sources: FI-SEASON-011 run 50821380893 (artifact 17447080974), FI-SEASON-012 run 50825043439 (artifact 17447837479), FI-PRODUCT-001 run 52228450016 (artifact 18021549865). Local validation receipt: [local-validation.json](../data/fi_waiver_research/local-validation.json). CI independently reconstructs and checks identical export, headline comparison and app UI.
