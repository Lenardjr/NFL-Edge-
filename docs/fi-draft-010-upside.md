# FI-DRAFT-010 — Draft price-matched value and weekly ceiling diagnostics

**Status: exploratory development, no production model promotion.** [Cloud run 52232946659](https://github.com/Lenardjr/NFL-Edge-/actions/runs/52232946659) succeeded, pinned input replay, identical audit CSV and aggregate metrics within 1e-6, four audit tests and Streamlit audit page smoke test. Artifact 18024354026. Two targets, held separate from lineup utility. 2016–25 dated 12-team full-PPR ADP panel (1,728 complete provider entries); evaluate 2020–25 with expanding training on previous years only. The user-supplied selected-outlier case registry is NOT a data input. NFL scoring grades use all recorded same-position players, not just the ADP cohort. W1–17 only, including applicable bye weeks as absent records, never imputed zero. Full-PPR provider scoring conventions may differ by league. No dated active/injury, college, camp depth chart, O-line or role-vacancy data. Current 2026 not included. Reuse of previously investigated seasons precludes independent validation.

## Fixed protocol
- Validate all dated preseason ADP metadata, 23 source SHA receipts (10 ADP, 11 weekly, master/schedule), original/expanded manifests, exact identity and price reconstruction against archived expanded board. Source runs 49807230055/49856068945.
- Draft value event: positional ADP outside premium group (RB/WR 12, QB/TE 6), realized W1–17 finish inside that group, plus at least 6/3 positions of improvement. Repeat-30 event: at least two documented scoring weeks >=30 points. Track at least one 40-point game as diagnostic; no separate 40-point model.
- Compare direct earlier ADP vs fixed L2 logistic model per position and target: market-only (overall and positional log ADP), role (prior total/recorded weeks/opportunity rate, non-TD efficiency, late workload/scoring trend, prior two earlier years' best total/role rate), role plus prior explosive game counts and P90/max. Impute feature gaps with past-only medians and missing indicators, standardize using training only. No target labels enter predictions; mutation tests verify. No roster changes simulated, no player availability assumption.
- One selection per season/position/24-overall-pick price bucket with >=2 eligible candidates (12-pick sensitivity predeclared), same support for all methods. ADP ranges are mean-price groups, not an actual draft room or confirmed availability. Outcome labels attached after ranking; unresolved choices retained. Brier on resolved cohort, hits per scheduled slot, paired season points only for jointly resolved selections.

## Results (primary 24-pick groups)
Value cohort: 848 candidates, 811 resolved, 86 events, 163 without prior scoring history. 838 candidates in 129 groups with choice.
| Method | Value hits / 129 | Unresolved | Mean paired season PPR delta vs ADP |
|---|---:|---:|---:|
| Earlier ADP | 16 | 4 | 0 |
| Market model | 14 | 4 | -2.24 |
| Role | 18 | 1 | -1.27 |
| Role + spike history | 12 | 1 | -7.95 |

12-pick sensitivity: 203 slots, ADP 18 hits, market 17, role 25, role+spike 20. Role mean paired PPR delta -2.74. Role gained 11 and lost 9 events on common resolved primary pairs, changed 86 selections. Primary annual role vs ADP hits 0/3, 1/3, 4/2, 3/3, 6/3, 4/2. No general superiority. Value Brier: market .0931, role .1075, role+spike .1119 (lower better).

Repeated 30-point cohort 1,064 candidates, 1,025 resolved, 116 events; 1,051 candidates in groups with choice.
| Method | Repeat-30 hits / 159 | Players with documented 40+ game | Unresolved |
|---|---:|---:|---:|
| Earlier ADP | 27 | 12 | 4 |
| Market model | 27 | 12 | 4 |
| Role | 15 | 8 | 3 |
| Role + spike history | 13 | 10 | 5 |
12-pick sensitivity: 249 slots, 37 / 37 / 23 / 21 repeat-30 hits. Brier: market .0858, role .0927, role+spike .0960.

The additional historical indicators are **not sufficient** for a deployable upside forecast. Keep them as exploratory evidence; do not replace draft-day base recommendations. The draft-value role challenger identifies a few valuable reversals, but average points do not improve and probability error worsens. Prior 30/40 totals do not reliably manufacture a forward Scare Factor target. Outcome-selected winners and losses illustrate why.

## Historical audit examples (selected after grading; fixed challenger choices)
| Season | ADP choice | Role challenger | Challenger points gain (W1–17) |
|---|---|---|---:|
| 2024 | Zack Moss (RB50) | Chase Brown (RB10) | +173.1 |
| 2024 | Calvin Ridley (WR30) | Jaxon Smith-Njigba (WR7) | +58.8 |
| 2023 | Miles Sanders (RB51) | Alvin Kamara (RB9) | +147.2 |
| 2020 | Justin Jefferson (WR6) | Sammy Watkins (WR88) | -186.8 |
| 2023 | Raheem Mostert (RB3) | Cordarrelle Patterson (RB76) | -232.8 |

No statement that these players were available simultaneously at a specific pick. 2023 Kyren Williams absent from the existing ADP cohort; no prediction coverage. 2026 Hubbard/Brown comparison remains unverified in this archive.

A separate [Draft Decision Audit page](../pages/3_Draft_Research_Audit.py) exposes the full 129 paired historical decisions with both successes and misses. It contains post-season outcomes and is deliberately NOT a dependency of the draft recommendation engine. [Local validation receipt](../data/fi_draft_upside_research/local-validation.json). Next step: study time-stamped preseason role/competition vacancy features on a broad control cohort (especially low-history, late, and undrafted players), then freeze an independent prospective test rather than retuning 2020–25.

