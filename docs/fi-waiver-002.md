# FI-WAIVER-002 / 002A — First-alert and market audit

Status: research only; no production promotion. Reused FI-WAIVER-001 2018–25 outcomes. Both source archives were checked: waiver manifest matched archived JSON and original top-three choices/labels reproduced for opportunity and recent points; preseason ADP boards verified with FI-DRAFT-005's input routines. Outcome labels rebuilt from three recorded weekly scores. Decision layer uses whitelist of only ID, season/week/position, respective opportunity or recent PPR, prior quiet flag and preseason ADP. Temporal/cooldown and outcome-mutation tests passed.

## Rules
- Original: rank top 3 per position per week.
- First only: retain first original alert for each player-season; no backfill. Different counts are diagnostic, not equal budgets.
- Cooldown: rank from same candidates, exclude a player selected during the prior two NFL weeks, backfill to three when possible. Three-week nonoverlapping hold; no actual transactions.
- Quiet cooldown: additionally restrict prior-two recorded games to below starter threshold (12 RB/WR, 10 TE); same cooldown.
- Known late cooldown: restrict matched preseason mock market ADP >120; not verified free agency. Unknown ADP excluded, not assumed undrafted. No backfill outside subset. Same models and roster-proxy source screen as earlier phase.

Only 4,134/18,314 candidate rows (22.57%) matched a preseason market ID AND position; 14,180 unknown. 1,354 mapped unique preseason draft rows in the qualifying archive. A high-value or drafted player could still be underperforming and included; an unlisted player could be widely rostered. Rostered percentage/transacted date not collected.

## All positions
| Mode | Opportunity n / hits | Opportunity hit rate | Recent-score n / hits | Recent-score rate |
|---|---:|---:|---:|---:|
| Original | 765 / 184 | 24.05% | 765 / 150 | 19.61% |
| First only | 509 / 112 | 22.00% | 586 / 116 | 19.80% |
| Cooldown | 765 / 156 | 20.39% | 765 / 146 | 19.08% |
| Quiet cooldown | 765 / 143 | 18.69% | 765 / 116 | 15.16% |
| Known late cooldown | 562 / 71 | 12.63% | 560 / 70 | 12.50% |

After cooldown, original +34 hit gap drops to +10 (1.31 pp). Recorded 3-week point means: 22.55 vs 21.23 (cooldown), 21.24 vs 18.85 (quiet cooldown), 18.55 vs 18.04 (known late). Unique successful player-seasons: 149 vs 144, 137 vs 115, and 70 vs 69 respectively. In cooldown opportunity and baseline identified 89 same successful player-seasons, 60 opportunity only and 55 recent-score only. In known late subset 65 both, 5 opportunity only and 4 recent only. Player-seasons may contain multiple separate successful alerts; these are not episode-recall estimates or independent trials.

Cooldown position hits: RB 53 vs 53, WR 52 vs 57, TE 51 vs 36 (each 255). Quiet cooldown: RB 50 vs 38, WR 46 vs 39, TE 47 vs 39. Known late: RB 24/218 vs 23/219, WR 28/233 vs 28/231, TE 19/111 vs 19/110. Late pool shortages produce slightly different selection counts; rates essentially tied.

Missing-outcome sensitivity remains substantial: cooldown opportunity 187 additional possible unresolved hits; recent-score 179. In known late group 131 vs 138. Not verified failures, logical bounds overlap.

## First alert and documented clean one-week lead
Require quiet prior-two history, observed but below-threshold alert-week score, then two consecutive qualifying scores. Thus no credit for a missing alert-week record. "First" means first recommendation of player-season in evaluation, not actual first breakout or acquisition. The supplementary 002A local script reproduces archived counts and inspects the first selected alert per player-season only. Earlier means the competing method first alerts later or never during the evaluation window.

| Mode | Opportunity first clean leads | Earlier than comparator | Recent-score first clean leads | Earlier than comparator |
|---|---:|---:|---:|---:|
| Cooldown | 14 | 8 | 14 | 5 |
| Quiet cooldown | 16 | 8 | 25 | 11 |
| Known late cooldown | 5 | 0 | 9 | 3 |

The specified known-late early examples criteria yielded zero opportunity-only earlier clean successes. Timing advantage is not established. All quiet cooldown alerts, not just first, yield 27 vs 28 clean leads, despite opportunity's better overall hit rate. Total lead times cannot be interpreted as advantage over ESPN or real fantasy managers.

## Individual archived examples (illustrative, not representative)
- Mark Andrews 2019, quiet cooldown opportunity first alert W9, preseason ADP 142.1, recent 2-calendar-week recorded average 2.95, upcoming 4.1 / 23.3 / 17.5 PPR. Recent-score method never selected in quiet-cooldown window, but when screening known late ADP only, recent-score method also first selected W9. No verified waiver availability.
- Logan Thomas 2020, quiet cooldown first alert W5, unknown matched ADP, recent average 4.45, W5–7 1.4 / 13.2 / 16.0. Recent-score never selected in that policy's study window. Unknown market status.
- DeVonta Smith 2023, quiet cooldown first alert W7, ADP 23.3, recent average 5.50, W7–9 8.9 / 22.9 / 14.1; comparator first W8. Clearly illustrates why low recent rank does not imply low draft price.
- Alexander Mattison 2022, known-late opportunity cooldown alert W14; ADP 128.9 and recent average 5.45; subsequent -0.1 / 0.1 / 1.7. Deliberately selected weak example, not all misses.

## Research decision and next step
Keep opportunity as candidate ranking signal (especially quiet candidates and TE); it does not reliably outperform for genuinely low-price early identification in this study. Prioritize actual contemporaneous ownership/free-agent intake, roster-specific availability, and frozen weekly predictions with first-alert/transaction tracking. Capture actual available players before future games; benchmark production and acquisition/roster cost. Prospective validation needed. Do not tune additional scoring weights solely on reused historical seasons.

## Reproduce
- Script research/fi_waiver_alert_audit.py (606c8f8c8623ceae3b1a006e832ebb74de5a670f)
- Workflow .github/workflows/fi-waiver-alert-audit.yml (84763223e909d88e1fce12a163783fb147ab80de)
- Successful run https://github.com/Lenardjr/NFL-Edge-/actions/runs/49871121618, artifact 17033599266
- Aggregate archive data/fi_waiver_research/alerts-run-49871121618-1.json
- Supplemental research/fi_waiver_first_cases.py (b7bbd3f0be4bb047bdd25b82dc46d989cc83c155). Executed locally on downloaded artifact, aggregate checks passed. Complete post-hoc list archived at data/fi_waiver_research/first-cases-run-49871121618-1.json (cdfab850f990c7e2abfdd4c76cedd157c4f243ae).
