# FI-SEASON-008 — competitive persistent waiver decision replay

**Exploratory, no production promotion.** [Successful GitHub run 50730815505](https://github.com/Lenardjr/NFL-Edge-/actions/runs/50730815505). Aggregate: `data/fi_draft_research/season-competitive-run-50730815505-1.json`. Independent local execution matches Actions to reported precision.

## Design

80 synthetic focal draft scenarios (all seats in two formats across 2021–24), exact initial focal rosters reproduced. Common competitive baseline moves in W3–4; persistent room states forked W5, competitive waivers W5–12, no moves W13–14, focal lineup evaluation W5–14. Opponents no longer static: each manager submits up to three ranked distinct-player claims against same frozen free pool, one completed move per week, rotating predetermined priority independent of outcomes. Newly dropped players do not re-enter until next week. Identical simple baseline opponent manager across policies; homogeneous opponent behavior likely exaggerates agreement/crowding and is not actual platform competition. No real FAAB or fantasy ownership. All managers use common shortlist top three by base and opportunity per positional group plus current/previous watch candidates.

Focal arms:
- baseline: recent point/prior shrinkage forecast; candidate must clear >1 projected weekly utility gain.
- opportunity: 25% opportunity blend from 005; same gain constraint.
- cost_watch_only: same opportunity forecast, .5 projected utility-point transaction hurdle increment and .75 extra if dropping a player acquired in prior week. Watch recorded but not given priority.
- watch_now: cost_watch_only + .75 priority score for current raw-opportunity top-1 per RB/WR/TE watch with archived any-breakout probability >=30%.
- watch_delayed: same cost, .75 priority for prior-week watch still free and next immediate probability >=10%.
Bonus never makes a sub-hurdle swap legal; these values are fixed research design heuristics, not calibrated PPR or transaction prices. Three-calendar-week utility with scheduled byes/current timestamp-qualified OUT, 20% reserve credit and position constraints. Same kickoff-aware simple lineup manager for all arms. Watch 3-week cooldown, actual room unowned eligible players additionally restricted to frozen majority-free synthetic score archive; no extrapolation to no-score players. 41,600 manager-week claim ledger rows (includes no-transaction followthrough), 4,000 focal roster-week states, 14,400 paired contrasts. No cutoff skipped. Utility equivalence, competition/fallback, abstention, ownership uniqueness and draft replay checks passed. 

## Common-support realized PPR per week, W5–14

| Contrast | 8 combined (257/320) | 12 standard (329/480) |
|---|---:|---:|
| Opportunity − baseline | +0.781 | −0.027 |
| Cost/watch-only − opportunity | −0.387 | −0.309 |
| Watch now − cost/watch-only | +0.030 | +0.120 |
| Watch delayed − cost/watch-only | −0.007 | +0.218 |
| Watch now − baseline | +0.425 | −0.216 |
| Watch delayed − baseline | +0.387 | −0.118 |

Recorded and continuity-bye tiers identical in this sample. Common-support coverage 80.3% and 68.5%, 586/800 overall. Opportunity paired common-support annual means (2021–24) 8 team −2.929,+2.986,−.049,+3.091; 12 team +.065,−1.736,+.026,+1.216, practical variability, not consistent. Separate W5–12 opportunity − baseline +.422/−.164 (221/296 resolved common room-weeks); W13–14 +2.985/+1.208 (36/33), very sparse follow-through. Complete 10-week pairwise opportunity vs baseline only 7/32 and 8/48 rooms. Extended sensitivity broader assumed outcome completion gives +.825/+ .299 for opportunity vs baseline, +.473/+.002 watch-now vs baseline, +.471/+.226 watch-delayed vs baseline. Assumption-sensitive, not independent superiority.

## Claims and cost

| Focal arm | 8-team moves /256 | 12-team moves /384 | 8-team first claim lost | 12-team first claim lost |
|---|---:|---:|---:|---:|
| Baseline | 162 | 225 | 177 | 290 |
| Opportunity | 187 | 269 | 160 | 252 |
| Cost/watch-only | 172 | 244 | 157 | 249 |
| Watch now | 172 | 248 | 157 | 250 |
| Watch delayed | 174 | 247 | 157 | 251 |

Baseline top claim contested 223/245 submitting and 333/364 submitting; 94/151 fallback wins. In baseline, 83/139 submitted without successful acquisition. Competition is material, but homogeneous simulated opponents are a stress test, not actual waiver loss rates. Opponents in focal baseline arms complete 1,208/2,476 moves. No-claim opportunities: 11/20 baseline, 6/21 opportunity, 15/31 cost/watch-only. Fixed transaction cost reduces moves but reduces points vs opportunity in both formats; do not promote. Watch-now bonus-tagged wins 3/15, delayed 3/10; qualification weeks 183/168 now, 183/196 delayed, so few tagged players cleared the utility/competition filters. Bonus-tagged wins are not necessarily causally induced by bonus. Actual roster divergence and changed starter rate vary; not a strong incremental watch priority test. 

## Decision / next step

Retain opportunity forecast as exploratory, particularly shallow 8-team format, but cannot claim robust 12-team advantage or winning a league. Keep watchlist as informational research signal; no evidence to promote either arbitrary bonus or universal cost. The study tests specific rules, not whether breakout intelligence can ever help. Next evaluate league-specific adaptive forecasts and marginal value over real replacement with more diverse, predefined opponent policies, alternative bench depths and transaction/priority policies; separately freeze prospective ownership/projections and score-only predictions where accessible. Compare directly to simple baselines with matched common support and report negative/uncertain results. No actual platform data, prospective freeze or ESPN superiority; reused seasons and synthetic rooms not independent. No live changes.
