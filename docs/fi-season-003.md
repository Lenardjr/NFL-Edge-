# FI-SEASON-003 — bye continuity and injury-report schema repair

**Status: exploratory; not production eligible.** [Revision 1 run 50345882711](https://github.com/Lenardjr/NFL-Edge-/actions/runs/50345882711), [revision 2 successful run 50346430938](https://github.com/Lenardjr/NFL-Edge-/actions/runs/50346430938). Authoritative aggregate: `data/fi_draft_research/season-continuity-v2-run-50346430938-1.json`.

## Frozen evidence

Reproduced 11,200 roster-week states and 13,440 paired contrasts in each of the three FI-SEASON-002 outcome tiers, plus exact numeric replication of revision 1's non-injury tiers in revision 2. No draft, waiver, lineup, or weekly scoring forecast uses the new evidence. Exact archived roster/snap/injury/trade files matched their SHA-256 receipts. Revision 1 initially blocked historical injury files due to schema differences; revision 2 uses the exact captured bytes, handles 2018–24 `game_type` and 2025 `season_type`, checks agreement when both exist, and passes all eight source audits.

## Bye continuity

744/749 (99.3%) previously unresolved same-week team assignments classified as inferred bye (three blocked for adjacent team mismatch, two for uncontracted/ambiguous adjacent status). All 744 had same contracted club in both immediately adjoining roster snapshots, club absent from entire current-week roster source, scheduled bye, completed adjoining games, mapped identity and no matched participation or conflicting date-qualified trade. 252/256 bye team-weeks had no club roster rows; zero played team-weeks lacked all club roster rows. This strongly supports systematic omission, but the trade archive does not cover all cuts/signings; continuity is an inference, not official inactive confirmation. No published nonzero outcome was contradicted in any tier.

## Injury evidence

351 missing-score player-weeks have both a retrospective INA/RES/PUP/SUS roster flag and an unambiguous OUT report for a matching team. A further 59 have an OUT report and no linked participation but no inactive flag. Treat both as sensitivity, not verified NFL inactive lists or pregame features. Archived 2018–24 reports provide actual `date_modified` fields; 2025 does not.

Timing audit (2018–24 weeks 1–14, unique joined keys, margin 15 minutes):
- 29,087 joined report player-weeks; 29,063 precede their own game's cutoff, 4,039 precede first game of the week.
- 5,315 OUT report player-weeks; 5,311 (99.92%) precede own game cutoff, 604 (11.36%) precede first weekly game cutoff.
- These are historical last-modified timestamps, not independently certified first publication; timestamp audit only. A late-week report is ineligible for earlier waiver/lineup decisions.

## Frozen strategy comparisons — points per resolved common-support week

| Outcome tier | Common 8 / 896 | Common 12 / 1,344 | Draft increment 8 / 12 | Waiver after candidate draft 8 / 12 | Integrated vs static ADP 8 / 12 | Integrated vs managed ADP 8 / 12 |
|--|--:|--:|--:|--:|--:|--:|
| recorded | 152 | 189 | 3.20 / 1.30 | -1.40 / -0.60 | 1.49 / 1.03 | 1.86 / 0.56 |
| corroborated | 152 | 192 | 3.20 / 1.39 | -1.40 / -0.58 | 1.49 / 1.18 | 1.86 / 0.60 |
| status_sensitivity | 350 | 509 | 3.17 / 1.29 | 1.72 / 2.40 | 7.57 / 6.11 | 2.24 / 0.83 |
| continuity_bye | 228 | 286 | 2.82 / 1.31 | -1.58 / 1.46 | 1.30 / 2.99 | 0.24 / -0.31 |
| dual_report_sensitivity | 316 | 408 | 1.94 / 2.33 | 0.44 / 1.46 | 3.55 / 4.34 | 1.05 / 0.27 |
| extended_sensitivity | 653 | 1017 | 1.62 / 1.11 | 3.72 / 4.76 | 8.56 / 8.24 | 0.77 / 0.51 |

Common support rises from 341/2,240 (15.2%) to 514 (22.9%) with inferred byes, 724 (32.3%) with dual-report sensitivity, and 1,670 (74.6%) with extended sensitivity. These are different coverage subsets and changing outcome assumptions, not model gains. Only under broad extended sensitivity are 71/160 integrated-vs-static 14-week contrasts fully resolved (37/64 8-team, 34/96 12-team). Stronger coverage does not justify championship or production claims. Static ADP is an inferior comparator because it never substitutes injured/bye starters; managed ADP is more relevant and the inferred-bye tier advantage is near zero (+0.24/−0.31). Under extended sensitivity the managed-ADP increment is only +0.77/+0.51 on common support. No ESPN superiority claim.

## Next phase

Use timestamp-audited 2018–24 reports to build a *separate* pregame-safe weekly management replay with known schedule byes, previous-only roster teams, explicit unknowns, and injury observations strictly before each simulated transaction/lineup cutoff. Baseline must get the same availability handling. Evaluate robust retention/opportunity waiver rules against an active manager rather than static ADP. Keep 2025 and prospective availability gates separate; repair remaining player IDs and official game-day outcomes, without hindsight imputation. No trades or championship simulation yet.

Sources: nflverse weekly rosters (NFL Shield); PFR snap counts through nflverse; nflverse player stats and trades; nflverse injury reports; https://nflreadr.nflverse.com/articles/dictionary_injuries.html. 
