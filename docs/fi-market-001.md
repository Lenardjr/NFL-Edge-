# FI-MARKET-001 — Fixed cohort market anticipation tracker

Research branch only. No fantasy account access, league transactions, or production promotion.

## Method
Original Week 15 market snapshot data/fi_waiver_forward/run-49905684999-1.json (raw receipt Dec 16 2026 4:10 PM EST), SHA-256 checked against 528e1e737a17a4733b9c8655bcbed5a4d0984199daa12599b237cfa7f9a6ad63. Replays prior benchmark comparator selections exactly from data/fi_competitive_benchmark/run-50306764486-1.json, SHA-256 694c98faac9020a654395701c821e4c57363011e434cb6eedec71b8c07bbe383. 238 original candidates, 237 known ownership, 194 originally <=30% global ownership. Track all original candidates even if current ownership exceeds 30% or their scoring would remove them from subsequent candidate screens. No new ranking. Strict original ESPN ID, team and position; mismatch/missing unresolved rather than zero.

Repeated exact original anonymous provider query (same scoringPeriodId 15, filter and ownership parser SHA). Provider update frequency, cache semantics, later-period freshness and UI values are not independently verified. Receipt timestamps are not original provider update timestamps. Difference is current minus frozen global percentOwned, in percentage points; do not substitute provider percentChange (period unverified). Thresholds chosen before first follow-up values: +5pp, crossing above 30% from <=30%, crossing >=50% from <50%. Store first observed threshold receipt across append-only results; true first crossing may be earlier or missed between snapshots. Extra evaluation methodology is after first Week 15 kickoff, before viewing follow-up ownership. No production outcome retrieved for this study.

Primary comparison same nine fixed picks per strategy (3 per position), plus full low-ownership pool and four opportunity selections missing both market shortlists. Report full group denominator, matched/unresolved, mean/median movement, hit bounds with missing. Also descriptive mean delta relative to same-position and initial ownership band (0–1, >1–5, >5–15, >15–30) peer median, excluding focal player. Overlapping sets, small samples and baseline-dependent upside; not causal or independent trials.

## Initial actual observations
[Successful workflow run 50322341261](https://github.com/Lenardjr/NFL-Edge-/actions/runs/50322341261); archive data/fi_market_followup/observe-50322341261-1.json. Received 2026-12-18 15:05:20 UTC (10:05 AM EST), 41.91h after baseline receipt. Raw payload hash differs. 237/237 previously matched players matched again, one unresolved baseline, 194/194 original low-ownership matched. None of the 194 observed >=5pp increase, >30% or >=50% at this snapshot. Across all low-owned: 25 increased, 66 decreased, 103 unchanged. No production outcomes requested or graded.

| Group | n | Mean change pp | Median pp | Up / down / same |
|---|---:|---:|---:|---:|
| Opportunity | 9 | -0.1022 | 0 | 3 / 4 / 2 |
| Recent PPR | 9 | +0.1078 | -0.01 | 4 / 5 / 0 |
| Highest ownership | 9 | -0.5222 | -0.49 | 1 / 8 / 0 |
| Highest provider change | 9 | +0.7833 | +0.23 | 7 / 1 / 1 |
| Opportunity-only vs both market signals | 4 | -0.8075 | -0.305 | 0 / 3 / 1 |
| All low-owned | 194 | -0.0514 | 0 | 25 / 66 / 103 |

Largest observed low-ownership rise Josh Williams +2.75pp (4.51 to 7.26%), not an opportunity selection. Tyler Higbee +2.47pp (10.79 to 13.26%) is largest opportunity selection rise; Jaylen Wright -2.62pp (24.09 to 21.47%). Early observed market movement does not establish predictive edge. The market-change comparator leads on this interim popularity metric; no thresholds met; do not tune forecasts to this small early sample.

Local tests passed: exact baseline and shortlist replay; identical raw input produced 237 zero deltas; synthetic crossing above 50, missing identity, team mismatch, fixed denominator, first-observed timestamp. Code 028249aaa9c74b5131d7b4308d5844ac7ea15cb7, workflow 2aeb01823fb428fccc961719e3b87dfda3667f2c. Existing first-run source code uses original query for follow-up; when calendar week rolls, validate current-period vs original-period ownership freshness before interpreting movement. No recurring capture enabled; future run manually dispatch workflow on research branch. Preserve original observations; separately grade Weeks 15–17 production using frozen outcome evaluator after full horizon. Then distinguish popularity-only, production-only, both, and neither; do not infer actual user league availability or pickup success.
