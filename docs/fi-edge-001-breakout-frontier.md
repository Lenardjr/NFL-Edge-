# FI-EDGE-001 — Emerging production and spike-week frontier

Decision: **research only; no product ranking promotion.** The product prototype is
unchanged. The priority is identifying repeatable incremental decision value.

## Design and evidence

2018–25 historical NFL weekly scoring archive. All data comes from previously
receipt-verified draft artifacts (baseline run 49807230055, expanded 49856068945,
role 49859236730). Week 5–12 decision windows, prior four-week history; Wednesday
noon ET or before first kickoff, after prior week's latest kickoff plus six hours.
Last observed team/schedule proxy must have at least two scheduled games in the
three-week target horizon. No target-week production, current status, current
depth chart, future statistics, or realized ownership used as features.
A per-decision mutation test adds arbitrary target-week observations in Week 8
for each season and asserts the features are unchanged.

Emerging: at least two prior scoring records in four calendar weeks, latest
record last week (or two weeks ago with a schedule-proxy bye), no starter-level
output in recent two calendar weeks. Spike: last week >=18 PPR RB/WR or >=15 TE,
with at least two preceding sub-starter-level records in prior four weeks.
Starter-level thresholds 12 PPR RB/WR, 10 TE, deliberately simplified fixed
research thresholds, not league-specific replacement values.
Target: at least two documented starter-level weeks in W, W+1, W+2. A strict early
signal has recorded W below threshold and W+1/W+2 above threshold. Absent
outcomes remain unresolved where they could change the classification. Primary
metrics treat unconfirmed hits as not documented; resolved-only sensitivity
also retained. Observations overlap; not independent games or individual players.

Each year 2021–25 trains solely on earlier seasons. 2021–24 have repeatedly
been used in earlier research. 2025 is a chronological replication of this
specific rule set, not a pristine untouched season. No claims about 2026/27
or superiority to a real ESPN projection feed. Market-aware baseline uses
archived preseason ADP where matched, not current market or ownership. Fixed
logistic regression and nested feature groups: recent scoring; recent + ADP;
role volume/position share/competition; efficiency/TD dependence; demographic
and draft capital. Full vs market_recent is the primary pre-specified
comparison; intermediate models are diagnostic. Standardized coefficients are
not causal or individual feature importance. All thresholds and modeling choices
are investigator-defined. No contemporary free pool, injury/snap or dated
depth-chart signals are inferred. Historical data may have been retrospectively
revised; decision time ordering is not proof of original publication time.

Equal capacity max 3 picks per position each week, three-week player cooldown,
actual selected capacity reported. Brier lower is better; AP measures retrieval
of documented positives. Paired Brier 95% descriptive cluster bootstrap samples
player-season clusters; shared week/league effects may still be correlated.

## Results

| Period | Emerging rows | Documented sustained | Unresolved | Spike rows | Spike sustained | Spike unresolved |
|---|---:|---:|---:|---:|---:|---:|
| 2021–24 | 5,885 | 428 | 1,770 | 149 | 42 | 27 |
| 2025 | 1,567 | 119 | 396 | 44 | 6 | 11 |

Total 11,958 training/evaluation rows; 7,645 scored evaluation rows.
Emerging scouting shortlist (not real acquisitions):

| Model | 2021–24 hits/288 | 2025 hits/72 | 2025 strict early | 2025 Brier | 2025 AP |
|---|---:|---:|---:|---:|---:|
| Recent points heuristic | 56 | 16 | 3 | — | — |
| Recent-only model | 90 | 25 | 7 | .05923 | .3436 |
| Market + recent (reference) | 114 | 29 | 5 | .05801 | .3564 |
| Role | 116 | 29 | 6 | .05715 | .3650 |
| Role + efficiency | 117 | 29 | 7 | .05756 | .3567 |
| Full | 122 | 28 | 9 | .05756 | .3576 |

Full vs market Brier delta older -.000735 [95% descriptive interval -.001697,
+.000217]; 2025 -.000454 [-.002460,+.001531]. Both include zero. Full's older
shortlist gain fails to reproduce in 2025; strict early counts are small.
Role is a plausible **challenger**, not a promoted model. 2025 spike full model
worsens Brier .15486 vs .14040 market/recent and .13293 prior position rate.
Of 44 isolated spikes, six sustained, 27 resolved non-durable, 11 unresolved;
small sample and near-total selection coverage mean no validated false-breakout
filter. Don't overfit new thresholds here.

### Indicator study (pooled across positions, descriptive)
| Indicator | 2021–24 | 2025 |
|---|---:|---:|
| Recent >=8 weighted carries/targets opportunities per recorded game | 202/809 (25.0%) | 60/216 (27.8%) |
| Recent <5 weighted opportunities | 90/3882 (2.3%) | 23/1076 (2.1%) |
| Opportunity change >=3 (four records required) | 22/257 (8.6%) | 7/68 (10.3%) |
| Opportunity change <=0 (four records required) | 151/1607 (9.4%) | 37/391 (9.5%) |
| Position share gain >=10 percentage points | 39/374 (10.4%) | 12/107 (11.2%) |
| Position share non-increase | 127/1468 (8.7%) | 29/339 (8.6%) |
| TD points >= half recent PPR | 14/283 (4.9%) | 1/74 (1.4%) |
| TD points < quarter recent PPR | 386/5399 (7.1%) | 114/1431 (8.0%) |

These are not controlled causal effects. The role metric is weighted
.65*carries+1.5*targets per recorded game, not raw touches; position and prior
ability confound it. Four-record trends are only supported for 637/1567
2025 emerging rows; unknown is not zero. Age and draft capital belong in
scouting evidence without extra weight unless incremental value is demonstrated.

### Post-run no-ADP audit (exploratory, NOT real free ownership)
2025 emerging: 1,080 observations lacked matched preseason ADP, 37 documented
breakouts (3.4%); on a restricted equal-capacity shortlist market+recent 10/72,
role 11/72, full 9/72. Older no-ADP: 124/4430 (2.8%); market 29/288, role 28/288,
full 29/288. We did not establish an incremental edge in this lesser-known
cohort. A player with missing ADP might have been drafted or owned, and highly
drafted stars can have low-production rebounds. 2025 strict-early illustrative
role-only no-ADP examples include Oronde Gadsden II (W5 decision: observed
2.4, 11.8, 29.4 thereafter), Kenny Gainwell (W10: 2.4, 29.5, 18.2) and Michael
Wilson (W10: 7.4, 33.5, 21.8). The same Gainwell was flagged W7 but next three
were 3.5, 3.5, 7.4. Show both hits and misses. These examples are post-run
illustrations, not proof of selection utility or actual ownership.

Next research phase: ownership-verified synthetic roster/league replay or
authorized real historical ownership; test predeclared role-only candidate
policy against market/recent and existing waiver strategy with same claim
capacity, evaluate net points added, drops, and timing. Separately test
timestamp-qualified snap/depth/injury or teammate vacated opportunity data.
No new product score until repeatable incremental results.
