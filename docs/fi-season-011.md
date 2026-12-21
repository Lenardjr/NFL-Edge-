# FI-SEASON-011 — Hidden upside, shortlist expansion and roster opportunity cost

**Completed, exploratory. Do not promote the new acquisition policy.** [GitHub Actions run 50821380893](https://github.com/Lenardjr/NFL-Edge-/actions/runs/50821380893) passed evaluation, artifact upload and archive. [Aggregate receipt](../data/fi_draft_research/season-hidden-upside-run-50821380893-1.json); artifact `fi-season-hidden-upside` ID 17447080974. Local and CI headline figures match to displayed precision; downloaded CI scored CSV independently checked for ranking metrics and expansion-only acquisition outcomes.

## Hypothesis and test design

A low-current-production player's future ability to enter the roster's starting lineup may be more useful than a fixed reserve value. Two factors: (1) add a forward marginal starter-upgrade premium to reserve surplus, (2) widen focal candidate search by up to three per roster group. 2x2 against reserve surplus plus baseline/opportunity/starter-only controls. No opponent changes, no forecast changes, no live claims. Same 160 simulated rooms (2021–24, all 8/12-team seats, bench depths 2/5); 11,200 focal roster-week records, 43,200 paired contrasts, 116,480 manager-week claim records including abstentions/no-move weeks. W3–4 shared warmup, W5–12 transactions, W5–14 scoring. All 6,400 control roster-week records exactly reproduce FI-SEASON-010 artifact ID 17441443759 (focal_rosters.csv SHA-256 88af250ad208d2e6d49b2ae5d88a680f816f71d9c13cd9c4ddf0c35289c15183).

## Prior-only upside panel

10,084 unique player-decision-week rows (2018–24); 4,199 initial training rows (2018–20), 5,885 rolling out-of-season evaluation rows (2021–24). Eligible RB/WR/TE with >=2 scoring records in preceding four weeks, recent records below RB/WR 12 or TE 10 PPR threshold; prior kickoff/cutoff audited. Model target: both calendar weeks W+1 and W+2 reach positional threshold (documented sustained event); strict early additionally requires observed W score below threshold. Missing records never imputed as zero fantasy points; event label is documented positive vs no documented positive, unresolved possible events separately flagged. Role features include weighted touches, own workload change, within-team/same-position scoring-row opportunity share, leader gap, and schedule. Share is a proxy for role and not depth chart or snap-based proof of promotion. Each logistic fit uses seasons strictly before evaluation year; recent-only comparator uses scoring history and position. Conditional floor is earlier-season positional mean minimum score in two documented hit weeks.

| Metric | Recent scoring model | Role model |
|---|---:|---:|
| Brier (lower better) | 0.033079 | 0.031332 |
| Average precision | 0.140433 | 0.213144 |
| Top-1 per position/week (96 each): documented hits | 20 | 28 |
| Top-1: strict early hits | 7 | 13 |
| Top-1: unresolved | 16 | 5 |

213 documented events, 101 strict early, 1,093 unresolved; 70 documented events also have each of W+1/W+2 same-team position share >=10 percentage points above prior recent share. Entire panel documented rate 3.619%; equal-sized role-score quintiles actual rates 0.085%, 0.340%, 1.274%, 2.379%, 14.019% (165/1,177 top quintile vs 213/5,885 overall). Broad candidate population includes established, potentially owned players; top-1 diagnostic not a waiver recommendation, no cooldown, repeated player observations possible.

## Utility and search mechanism

Maintain unchanged starter projection/availability masks and reserve-surplus utility. For each projected future nonstarter (W+1/W+2 only), first-order premium = documented probability times positive change in optimized legal starting lineup if candidate projection upgraded to conditional floor, averaged across horizon. Sum marginal one-player promotions; no joint-event adjustment or guaranteed retention; may overlap generic reserve value. Expanded shortlist ranks only eligible unowned candidates outside existing shared shortlist by probability x positive (conditional floor - fixed role forecast). Expansion applied only to focal expanded arms. Same fixed 1-point acquisition hurdle, one successful claim/week, three fallback claims. No changed production lineups beyond roster choices.

## Common-support results

Weekly PPR difference versus reserve surplus, recorded outcomes (1,118/1,600 common room-weeks; 224/320,255/320,301/480,338/480). Continuity-bye results identical. Extended sensitivity support 1,481/1,600.

| Comparison | 8b2 | 8b5 | 12b2 | 12b5 |
|---|---:|---:|---:|---:|
| Upside fixed - reserve surplus | -0.788 | -0.037 | -0.049 | -0.398 |
| Reserve expanded - reserve surplus | 0.000 | 0.000 | -0.017 | 0.000 |
| Upside expanded - reserve surplus | -0.788 | -0.037 | -0.009 | -0.344 |
| Upside expanded - reserve surplus (extended sensitivity) | -0.250 | -0.571 | +0.431 | -0.898 |
| Starter-only - reserve surplus | -1.135 | -0.336 | +1.103 | -0.295 |

Control common support differs from FI-SEASON-010 because new policies change joint outcome support; exact rosters reproduced, not necessarily reported common-support averages. The expanded upside policy improved over raw baseline in all four recorded configurations, but lost to reserve surplus in all four; extended sensitivity has three negative comparisons. Starter-only relative to reserve positive all four historical seasons for recorded 12b2, but no learned configuration-specific policy routing justified on these reused seasons.

| Focal policy | Winning moves | Low-prior scored candidates | Documented sustained | Strict early | Early started W+1/W+2 |
|---|---:|---:|---:|---:|---:|
| Baseline | 744 | 74 | 17 | 5 | 4 |
| Opportunity | 856 | 55 | 5 | 0 | 0 |
| Reserve surplus | 742 | 37 | 4 | 2 | 2 |
| Starter-only | 735 | 30 | 3 | 1 | 1 |
| Upside fixed | 750 | 52 | 6 | 3 | 2 |
| Reserve expanded | 743 | 39 | 4 | 2 | 2 |
| Upside expanded | 759 | 63 | 6 | 3 | 2 |

Repeated room acquisitions count separately; each early acquisition in upside expanded retained through both target weeks; 2 started at least one. 12 expansion-only acquisitions with upside-expanded, none documented sustained or unresolved, representing six distinct player-week events including seven repeated 2021 W10 Khalil Herbert acquisitions; do not interpret as 12 independent trials. Broad predictive discrimination did not translate into higher roster utility.

## Decision

Keep upside ranking as developmental watchlist evidence, not a promoted add/drop policy. Retain existing fixed reserve candidate, no guaranteed value or superiority. Next test should condition on actually unowned, preclaim candidate set and roster-specific alternatives; use occupancy-aware, prospective frozen rankings, timestamped player availability and objective evaluation of recommendation conversion. Subsequently apply upside vs cost concept to preseason ADP/draft decisions, separately validate using draft-specific inputs. Do not keep re-fitting to the same 2021–24 outcome evidence. Independent prospective season/actual league/ESPN comparison outstanding. No proof of championship gains.

Source: [research/fi_season_hidden_upside.py](../research/fi_season_hidden_upside.py).
