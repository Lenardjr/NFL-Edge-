# FI-EDGE-003 — Competitive waiver decision value
**Research only.** Workload-based acquisition has directional replication in the
8-team combined WR/TE format, not the 12-team standard format. Do not promote
the breakout probability bonus to product decisions. Do not claim commercial
platform superiority or net season points from incomplete samples.

## Design
2021–25 historical windows; preseason boards from receipt-verified role run
49859236730, raw weekly stats baseline 49807230055 / expanded 49856068945 and
frozen walk-forward FI-EDGE-001 scores run 52441619264 artifact 18110837588.
Previous FI-EDGE-002 independent verification succeeded (run 52443040336,
artifact 18112880094); its rejected extra transfer variables were not used.
All prior season model fits strictly precede test season. These are reused
historical seasons, not a pristine holdout or real league ownership.

100 synthetic draft scenarios, one per seat/year in 8-team combined WR/TE and
12-team standard PPR, prior seeded ADP noise and prior draft policy
(market_value in 8, starter_scarcity in 12), two bench slots; fixed 1QB (no
superflex or IDP, no kicker/DST). Four scenario worlds share identical initial
draft and recent-value competitive W3–4 warmup; fork at W5, claims W5–12,
follow lineups W5–14. Four thousand focal roster-weeks, 10,000 paired rows
(two outcome tiers × five contrasts), 41,600 evaluation claim rows including
opponents and no-claim weeks. 2,081 focal successful transactions across four
policies and scenarios; not unique players or actual user transactions.

Every manager persists roster and submits at most three distinct add/drop
alternatives simultaneously; rotating priority, one transaction per manager/week,
no same-round dropped player reclaims, automatically checked unique ownership,
legal roster, and starter rules. Identical seeded priority and lineup forecast.
Opponents always use recent-value utility and same eligibility, costs, shortlist,
not a market-specific fantasy app. Earlier completed weeks only; schedule
allowance for bye, prior two game records, last-known stat team proxy.
No retrospective injury/depth/current-roster news even for 2021–24 since 2025
timing is not comparable. Wed noon cutoff or before first kickoff; prior week
must have completed six hours earlier. No decisions skipped. Common first-kickoff
lineup with schedule bye protection, no late swaps. Unknown injury/role changes
can cause missed starts; no player records assigned zero merely for missing.
Shared starters cancel; any different missing outcome makes delta unresolved.
Sensitivity of missing two same-team observed neighbors separated by scheduled
bye produced same results here. No forced complete-week scoring.

## Fixed policies
- recent_value: same prior preseason blend + four-game rolling PPR shrinkage
  forecast, roster utility (three calendar weeks, 20% bench credit).
- opportunity_value: existing 25% weighted two-game opportunity blend into
  the same base utility (QB attempts/rushes, RB/WR/TE carries/targets; two-game
  floor), no probability bonus.
- market_watch and role_watch: same opportunity utility plus +0.75 priority
  adjustment for top one free emerging candidate per RB, WR, TE if prior frozen
  market+recent or role probability >=15%. Score affects priority ONLY after
  transaction gain >1 and simulated projected cost (.5 and additional .75 if
  drop acquired previous week). Every policy uses same shared search pool:
  top three eligible free per group by base/role utility plus top three per
  RB/WR/TE from both frozen probability models. Benefit from common research
  candidate search is deliberately shared. Same rules for both league sizes.
  Gates and costs investigator-specified; not optimized against these results.

## Primary decision-value results
Mean incremental actual PPR points per *resolved common focal lineup-week*.
Common means all four policies' pair differences are known, including identical
lineups. Not 10-week score multipliers or head-to-head wins. Recorded-only.

| Format / period | Common / attempted | Opportunity vs recent | Market watch vs opportunity | Role watch vs opportunity | Role watch vs market |
|---|---:|---:|---:|---:|---:|
| 8 combined 2021–24 | 234/320 | +0.946 | +0.116 | -0.130 | -0.246 |
| 8 combined 2025 | 52/80 | +0.667 | 0.000 | 0.000 | 0.000 |
| 12 standard 2021–24 | 315/480 | -0.308 | -0.152 | -0.094 | +0.058 |
| 12 standard 2025 | 78/120 | -1.055 | +0.265 | -0.046 | -0.312 |

Primary comparison opportunity vs recent on pair-specific recorded coverage:
8-team older +1.086 points/239 of 320, 2025 +0.667/52 of 80; year means
2021 -2.012, 2022 +1.714, 2023 +2.962, 2024 +0.983, 2025 +0.667.
12-team older -0.202/333 of 480, 2025 -1.016/81 of 120; year means
2021 -1.046, 2022 -.516, 2023 +1.385, 2024 -.637, 2025 -1.016.
Only 5 older 8-team and 4 older 12-team full ten-week paired rooms, one each
in 2025; don't extrapolate to total season gain. Hundreds of seat/weeks share
NFL games and seasons, not independent observations. More transactions are not
automatically better: 2025 eight-team opportunity 42 wins/64 enabled weeks vs
recent 39; 12-team opportunity 58/96 vs recent 50 despite worse lineup results.

## Acquisition and opportunity cost
2025 12-team role watch bonus claim wins 16 (6 documented sustained skill
breakouts; 3 unresolved), market watch 10 (3 sustained; 4 unresolved);
yet actual common lineup delta role vs market -0.312. 2025 8-team each watch
one bonus claim and identical lineup results vs opportunity. These are
scenario-specific transactions, not unique players, and positive bonus does
not prove counterfactual change in claim (one might have happened anyway).
Research alert success does NOT imply roster or points improvement.

Examples, post-run illustrations, not independent validation:
- 2025 12-team simulated seat 12 W7, role/watch acquired Jaylen Warren for
  Trey Benson (projected gain after cost 2.609 plus priority .75); market/watch
  acquired Jordan Mason for Benson (gain 3.246, no bonus). Warren 19.8,9.3,16.9
  PPR; scored in three actual selected lineups for role world, 46.0 recorded
  points. This is a concrete actionable alternative, not causal total points.
- Seat 8 W8: all opportunity-based variants added Evan Engram and dropped
  Travis Kelce (after-cost projected gain 1.921). Engram recorded 7.6,0.0,3.2
  in W8–10; Kelce 21.9,12.6,missing. This is a two-sided drop-regret warning,
  not proof all those points would have started. No injury assumptions.
  The watch probability was not the cause; plain opportunity utility also
  made the move.
- Seat 1 W9 role/watch lineup outscored market/watch by recorded +12.2
  with Warren instead of Jordan Mason. Same simulated seat W11 role/watch
  lost 17.6 incremental points due to lineup differences. No single anecdote
  earns promotion.

## Decision and next research
Keep projected-workload acquisition as a **format-specific challenger only**:
directionally improved 8-team combined WR/TE, negative in 12-team. Freeze
watch bonus from production; retain scouting evidence and explanation.
Re-examine prior retention/backup work and quantify drop regret, opportunity
costs, bench/league depth and expected starter probability in prospective tests;
explicit protected-player/low-confidence-drop audit, not a blanket star lock.
Increase verified historical participation/availability coverage, timestamped
live forward archive and actual opt-in league ownership. Then test frozen
policies against strong comparable forecasts under actual rules. Website
unchanged pending evidence.
