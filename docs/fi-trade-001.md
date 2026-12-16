# FI-TRADE-001 / 002 — Trade value and retention risk

Research only; no live trades, production promotion, or verified trade prices.

## Design
2018–25, 85 historical decision weeks, 4 focal seats per format, one randomly selected different counterparty per focal seat, 680 scenarios and 3,400 policy decisions. Reuse FI-ACQ-001 prior-only player histories and blended projection, synthetic independently reconstructed roster rooms, fixed RB/WR/TE slot counts, three skill bench slots, historical schedule week labels. Same two synthetic rosters for every policy. Each legal one-for-one swap must preserve both skill roster counts and minimum starting position counts; unique ownership/player conservation enforced. Explicit protected IDs can block transactions. Unlike waiver engine, trade may release projected starter. Actual fantasy rosters, trade logs/market trade values, QB/K/DST, package trades, keepers, picks, IR, trade deadlines and vetoes are not modeled in historical simulation.

Every trade strategy shares the gate that each roster gains at least +1 projected three-week utility points (80% planned lineup, 20% mean single-starter-removed stress projection); this is a synthetic mutual-benefit proxy, not verified agreement. Policies: hold; positive recent-PPR individual gain; positive opportunity individual gain; maximize focal blended roster gain; robust retention maximizes worst focal utility change across blended, recent-only, prior-four-only and opportunity-only alternatives, with minimum +1 in all. Fixed alternatives are sensitivity scenarios, not probability estimates.

Static pre-decision blended forecast selects all future starting lineups; no hindsight substitutions. Stress removes the same randomly chosen planned hold starter each week for focal roster across methods. Actual paired score edge cancels shared player-starts; missing differing actual score remains unresolved. Relative contrast = focal score improvement minus counterparty improvement, not head-to-head league win. Tests passed for mutual gain, legal ownership, protected IDs, hold, contrasting forecast guard, and prior-only feature isolation.

## Opportunity and action count
| Format | Scenarios | Any mutual trade | Any robust trade | Roster-value trades | Robust trades |
|---|---:|---:|---:|---:|---:|
| 8 combined | 340 | 130 | 53 | 130 | 53 |
| 12 standard | 340 | 114 | 52 | 114 | 52 |

Roster-value proposes 244/680; robust proposes 105/680, a 57.0% reduction. Projected starter releases 166 vs 65. One counterparty per scenario, not search of a complete actual league.

## Actual three-week score edges on identical common samples
| Strategy | 8 normal (286/340) | 12 normal (280/340) | 8 stress (282/340) | 12 stress (276/340) |
|---|---:|---:|---:|---:|
| Hold | 0 | 0 | 0 | 0 |
| Recent scoring | +0.13 | +0.14 | -0.39 | -0.46 |
| Opportunity | +0.98 | +0.21 | +1.57 | +0.08 |
| Roster value | +1.69 | +0.93 | +2.82 | +0.66 |
| Robust retention | +0.55 | +0.34 | +1.20 | +0.21 |

All-scenario means include deliberate holds and synthetic scenarios, not per accepted trade. Normal/common resolved 566/680; stress 558/680; peer 579/680; relative 544/680. Common normal equal-year roster-value means +1.75 (8/8 positive years) and +1.01 (7/8); robust +0.63 and +0.36 (5/8 both). Repeated seats/weeks share outcomes; no independent trial inference.

Direct common normal roster-aware vs robust: roster-aware ahead +1.14 (8) and +0.58 (12). Relative edge (focal improvement minus opposing team improvement) for roster-aware +0.55 (8; n=277), -0.34 (12; n=267); robust +0.33 and -0.68. Thus a beneficial focal trade need not be advantageous relative to a counterparty.

Pairwise resolved proposed moves only, normal contrast vs hold:
| Format | Strategy | Resolved / proposed | Mean edge | Losing rate |
|---|---|---:|---:|---:|
| 8 | roster value | 88/130 | +6.96 | 26.1% |
| 8 | robust | 39/53 | +5.39 | 33.3% |
| 12 | roster value | 73/114 | +6.30 | 31.5% |
| 12 | robust | 30/52 | +6.17 | 30.0% |

Differently selected samples; not equal-budget comparisons. Guard reduces all-scenario loss counts partly by holding more often, but not reliably reduces conditional losing rate.

## Retention guard audit
Of 139 cases with roster-value proposal and robust hold, 92 had resolved normal score contrast: 28 harmful trades avoided, 57 profitable trades forgone, 7 ties, 47 unresolved. Mean foregone base gain +7.10 (8, n=51 including ties), +6.23 (12, n=41). Under stress 39 harmful avoided vs 46 profitable forgone, 1 tie, 53 unresolved. The hard robust veto sacrificed too much upside; keep alternative-model downside as a diagnostic warning, not automatic veto. Do not promote to production from this reused data; actual user trade data and calibration are required.

## Local offer review: FI-TRADE-002
`research/fi_trade_intake.py --artifact <verified extracted waiver capture> --offer <local JSON> --out <local result>` provides read-only specific one-for-one trade review using exact frozen pregame source verified via FI-ACQ-002. Inputs: season, week, observed_at_utc, format (8_combined or 12_standard), trades_allowed=true (user assertion, not verified), full_skill_rosters_confirmed=true, own_espn_ids, peer_espn_ids, give_espn_id, receive_espn_id, optional protected_own_espn_ids. It derives actual skill bench counts separately; validates both rosters, player ownership and IDs, rejects stale/future data, blocks unknown trade eligibility, protected player and invalid positional roster. Report both projected lineup and utility gains and four alternate forecasts, warnings for downside and counterparty benefit. No trade executes; user input/output stays local. Actual market/league scoring, transaction deadline, complete rosters and offer were not provided. No personal data persisted.

Local test with synthetic reported rosters made from actual verified preseason-free Week 15 source (FI-WAIVER-003 artifact 17050610010; 330 verified identities) passed four-forecast evaluation, protected player, disallowed trade, incomplete roster, duplicate ownership and stale snapshot tests. No real offer tested.

## Reproduce
- research/fi_trade.py (4572d8d5c1ce1f87e795c4ed1b6bf17a9f50ab78)
- .github/workflows/fi-trade.yml (b70efa737c350c89b9e18891d5277747ba75c413)
- successful workflow https://github.com/Lenardjr/NFL-Edge-/actions/runs/49919125708
- data/fi_trade_research/run-49919125708-1.json; per-scenario decision CSV in Actions artifact
- research/fi_trade_intake.py (273d190c0007791a54be39074f3661de0caf970c)

Next: consolidate decision forecasts and calibrated risk/uncertainty with actual prospective snapshots. Prioritize genuine out-of-sample validation and matched ESPN benchmarks rather than more post-hoc threshold optimization across the same historical seasons.
