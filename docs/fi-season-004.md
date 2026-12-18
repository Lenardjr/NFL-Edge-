# FI-SEASON-004 — kickoff-aware lineup benchmark

**Status: exploratory, not production eligible.** [Successful run 50357807069](https://github.com/Lenardjr/NFL-Edge-/actions/runs/50357807069) · `data/fi_draft_research/season-lineup-timing-run-50357807069-1.json`.

## Frozen-roster design
Seven historical seasons (2018–24), 8-team combined WR/TE and 12-team full-PPR formats, 140 synthetic league scenarios, two frozen roster management arms (ADP waiver and candidate-draft waiver), weeks 1–14. Exactly reproduced 3,920 original blind lineups and 6,480 prior player-week outcome evidence records; 15,680 lineup states across four policy variants and 62,720 paired contrast rows across four outcome tiers. 91.4% of roster player-week club assignments available from previous completed-week roster/record or date-qualified report; three roster-weeks with contradictory current club evidence excluded from all contrasts. 2025 excluded because archived injury report timestamps absent.

- Blind: exact prior forecast and lineup.
- Week lock: identical forecast; excludes inferred schedule byes and dated OUT report known before first weekly game (15-minute margin).
- Rolling baseline: identical forecast and availability, reoptimizes before each kickoff group; previously started players cannot move, expired bench players cannot be selected. Unknown team locks at first kickoff. Empty slots explicit (never impute a missing player's score).
- Rolling component: same roster, info, kickoff rules, 50/50 blend of prior baseline estimate and fixed FI-LINEUP-002 component model once at least three prior recorded games exist. No current-week stat or future roster information for selection.

## Paired results, pooled across frozen roster arms

Points per resolved week (n); overlapping arms/seats not independent. Coverage varies between contrasts. No zero assignment solely because a scoring record is missing.

| Outcome tier | Contrast | 8-team | 12-team |
|--|--|--:|--:|
| recorded | week_lock vs blind | 0.00 (1028) | 0.00 (1431) |
| recorded | rolling_baseline vs week_lock | 0.00 (1360) | 0.00 (1985) |
| recorded | rolling_component vs rolling_baseline | -0.07 (1515) | -0.10 (2269) |
| continuity_bye | week_lock vs blind | 4.32 (1485) | 3.75 (2211) |
| continuity_bye | rolling_baseline vs week_lock | 0.00 (1360) | 0.00 (1985) |
| continuity_bye | rolling_component vs rolling_baseline | -0.07 (1515) | -0.15 (2274) |
| dual_report_sensitivity | week_lock vs blind | 4.38 (1520) | 3.90 (2273) |
| dual_report_sensitivity | rolling_baseline vs week_lock | 0.66 (1525) | 0.57 (2278) |
| dual_report_sensitivity | rolling_component vs rolling_baseline | -0.07 (1515) | -0.16 (2276) |
| extended_sensitivity | week_lock vs blind | 4.35 (1551) | 3.91 (2329) |
| extended_sensitivity | rolling_baseline vs week_lock | 0.80 (1566) | 0.69 (2350) |
| extended_sensitivity | rolling_component vs rolling_baseline | -0.21 (1548) | -0.23 (2330) |

Common-support results (each format and roster arm separately) available in summary; components weakly negative on each roster arm under extended sensitivity. On candidate-draft rosters in continuity tier the component model actually lost 67 vs 45 changed decisions in 8 teams and 89 vs 63 in 12 teams. On pairwise primary comparison both tiers and both formats have negative component increment; do not promote this blend. Schedule-aware initial lineup appears effective only as inferred bye outcomes are resolved; later OUT adjustments show gains only in inactive-status sensitivity tiers, not verified scores. Modified timestamps are retrospective; no official game-day inactive list or independently certified first publication verified.

Availability exclusion can leave empty lineup slots (933 initial-lock, 1,327 rolling-baseline across both formats and arms). Frozen rosters cannot acquire new players midweek. A stronger active manager should plan for byes, maintain viable reserves, and avoid premature flex locks; model late swaps only with extant bench/options and legal kickoff constraints. 
## Decision
Retain the simpler availability-aware forecast as exploratory active benchmark. Reject the candidate component blend for now. Next: compare a new persistent availability-aware acquisition policy with an active baseline, using decision-time injury eligibility, forward schedule, prior-only opportunity/retention and legal ownership. Keep start/sit and acquisition increments isolated; no title/season win, ESPN or production claims.
