# Phase 08.5 — Draft decision simulations

Research only; no production model promotion.

## Design
2018–2025 walk-forward preseason boards, 4 perturbed opposing ADP boards per draft seat and season. 256 eight-team and 384 twelve-team scenarios, each run for five focal-team decision strategies (3,200 drafts). Each decision uses information available before that season. The source role artifact (17027799441, run 49859236730), expanded artifact (17027615967), and original ADP artifact (17003184561) were reconciled with source ADP hash and board identities. Unscored and unmatched players remain eligible on the board. Both configurations use historical 12-team PPR mock ADP and observed ADP standard deviations, not actual eight-team draft-room behavior. Perturbed scenarios are not independent seasons.

- Eight teams: QB, 2 RB, 2 combined WR/TE, skill flex, 2 bench.
- Twelve teams: QB, 2 RB, 2 WR, TE, skill flex, 2 bench.
- Skill positions only; no K or D/ST. Maximum two QB; draft must preserve ability to fill required roster slots. Focal candidate pool limited to first two league rounds of available legal players by mean ADP.
- Strategies: market ADP baseline, market-only scarcity value, fixed historical 75/25 forecast scarcity value, learned-history ridge scarcity value, historical blend with next-pick estimated urgency (fixed 0.5 weight).
- Fixed market replacement thresholds based on league starter demand plus half-flex share for RB and receiver. Marginal lineup utility applies virtual replacements. Next-pick estimates use mean ADP depletion.
- A common preseason blend chooses static starting lineups for grading regardless of drafting strategy. Actual normalized 17-game-equivalent season totals measure lineup score; no hindsight-based starters, weekly substitutions, waivers or injury replacements. This is not head-to-head league win rate.

## Preliminary pairwise (complete baseline + strategy lineup outcome)
| Strategy | 8 teams mean edge | 12 teams mean edge |
|---|---:|---:|
| Market scarcity | +31.19 | +14.11 |
| Historical blend | +16.23 | -31.59 |
| Learned ridge | -1.86 | +7.38 |
| Next pick | +19.31 | -18.08 |

Market scarcity beats ADP in 58.66% of 179 paired eight-team scenarios and 52.73% of 275 paired twelve-team scenarios.

## Common-case audit
419 / 640 scenarios have resolved scores for all five strategies (174 / 256 eight-team, 245 / 384 twelve-team). These results avoid differing complete-case samples across strategies, but may still have selection bias.

| Format | Strategy | Mean score edge vs ADP | Higher score | Equal-year mean edge | Positive years |
|---|---|---:|---:|---:|---:|
| 8 combined | Market scarcity | +29.59 | 59.2% | +21.64 | 5/8 |
| 8 combined | Historical blend | +23.47 | 51.1% | +14.90 | 2/8 |
| 8 combined | Learned ridge | +7.53 | 50.0% | +1.86 | 3/8 |
| 8 combined | Next pick | +28.39 | 52.3% | +15.70 | 3/8 |
| 12 standard | Market scarcity | +15.47 | 53.1% | +11.16 | 5/8 |
| 12 standard | Historical blend | -31.77 | 38.4% | -29.40 | 4/8 |
| 12 standard | Learned ridge | -4.28 | 48.2% | -10.68 | 5/8 |
| 12 standard | Next pick | -22.83 | 41.6% | -19.46 | 4/8 |

Market scarcity is the strongest descriptive common-case strategy in both formats, with positive equal-year means but only five of eight positive years each. Richer forecasts and look-ahead did not reliably improve on this benchmark.

### Exploratory round bands
Mean realized player VOR difference per resolved pick vs ADP, with a common fixed market replacement reference:
| Format | Rounds 1–3 | 4–6 | 7+ |
|---|---:|---:|---:|
| 8 combined | +3.42 (713) | -1.20 (713) | +11.05 (484) |
| 12 standard | +3.94 (1104) | -3.05 (1058) | -13.55 (1053) |

This includes bench picks, compares different available-player paths, and is not a starting-lineup score decomposition or causal identification of optimal round policies.

## Reproduction and validation
- Research script: research/fi_draft_decisions.py
- Workflow: .github/workflows/fi-draft-decisions.yml
- Successful run: https://github.com/Lenardjr/NFL-Edge-/actions/runs/49861829163
- Archived results: data/fi_draft_research/decisions-run-49861829163-1.json
- Audit script: research/fi_draft_decision_audit.py
- Audit workflow: .github/workflows/fi-draft-decision-audit.yml
- Successful audit: https://github.com/Lenardjr/NFL-Edge-/actions/runs/49862124246
- Archived audit: data/fi_draft_research/decision-audit-run-49862124246-1.json
- Tests verify no duplicate draft selections, roster requirements satisfied, outcome-field isolation (replacing outcomes with 9999 does not change decisions), and absence of outcome fields in decision board.

## Next
Test a round-dependent market/ADP hybrid as exploratory research, with locked rules and genuinely independent evaluation before any promotion. Verify league-specific draft room data and actual roster settings; obtain missing outcome mappings and assess selection sensitivity. Evaluate weekly lineup management and injury/waiver replacements, not just static full-season scores. Continue in-season breakout and waiver detection separately using timestamped weekly opportunity features and future-only outcomes.
