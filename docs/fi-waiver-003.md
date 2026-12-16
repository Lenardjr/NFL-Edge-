# FI-WAIVER-003 — Market ownership and league availability

Research only; no production promotion or actual roster transactions.

## Sources and policy
ESPN's official fantasy glossary distinguishes percent rostered (%ROST) from percent started, and the official availability guide distinguishes immediate Add from waiver Claim:
- https://support.espn.com/hc/en-us/articles/115003862972-Fantasy-Football-Acronyms
- https://support.espn.com/hc/en-us/articles/360058028831-How-to-add-a-Free-Agent

We reuse the public, anonymous, undocumented ESPN players JSON endpoint used in FI-BENCH-001; capture provider-reported ownership.percentOwned, percentStarted and percentChange when valid. No account, credentials, league ID or authenticated roster data. Numeric range and unique player-ID checks; strict GSIS-to-ESPN identity plus recent team/position match; missing/unmapped stays unknown, never zero. The provider field has not been compared against its displayed UI. Global roster percentage is not the player's availability in Justin's individual league.

Sleeper offers a documented read-only league roster endpoint (https://docs.sleeper.com/); integration not implemented in this phase. User's primary league is ESPN.

The prior FI-WAIVER-001 history/rank/spike screen is reused; rank by opportunity and recent two-week recorded fantasy points on identical eligible market pools. Low ownership pool <=30%; quiet high ownership >=70% is a separately labeled buy-low watch (not a trade recommendation). Thresholds assumed for research. Top 3 per position, with shortage explicitly reflected. Candidate screen excludes players without two prior recorded weeks; no claim of complete market coverage.

## Verified prospective capture
Initial attempt run 49905491106 correctly failed with incomplete Week 15; raw schedule and stats confirmed 2026 Week 14 was complete, Week 15 began Dec 17, Week 16 Dec 24. Corrected workflow inputs to Week 15–17 and obtained successful run 49905684999. Frozen Dec 16 2026 21:10:44 UTC (4:10 PM EST) before first Week 15 game, cutoff Dec 18 01:00 UTC (Dec 17 8 PM EST, 15 min before kickoff). Source receipts with SHA-256, acquisition start and completion UTC retained. No future target outcomes in candidate or rank file. Three-week horizon is the original two-of-three documented starter-level weeks (12 RB/WR, 10 TE); a static limitations string in the manifest refers to the originally contemplated two-week horizon, but frozen numeric week=15, end_week=17, horizon_weeks=3, actual selection and grader use these numeric fields. No cross-horizon comparison is made.

- 238 prior-history screened candidate player rows.
- 237 matched valid provider-reported percentOwned (99.58%); 1 unmapped.
- 194 matched <=30% global ownership.
- 10 matched >=70% and quiet.
- 34 ranking records: 18 low-ownership (9 per model), 16 buy-low watch (8 per model); selections may overlap between models.
- 0 verified league-specific free-agent/waiver observations. League intake absent; every league status unknown.
- 11,619 unique ESPN response IDs, of which 848 had valid skill-position ownership fields. Match coverage refers to screened candidates, not all NFL players.

### Frozen opportunity shortlist (market-only, illustrative)
| Position | Name | Provider global percentOwned | Prior 2-week recorded PPR avg | Opportunity index |
|---|---|---:|---:|---:|
| RB | Emanuel Wilson | 29.05 | 9.20 | 9.30 |
| RB | Jaylen Wright | 24.09 | 8.55 | 8.725 |
| RB | Kaytron Allen | 1.03 | 5.30 | 8.425 |
| WR | Mack Hollins | 14.07 | 6.30 | 10.50 |
| WR | Chris Bell | 1.02 | 8.00 | 9.225 |
| WR | Xavier Restrepo | 1.04 | 8.90 | 9.00 |
| TE | Tyler Higbee | 10.79 | 6.00 | 9.00 |
| TE | Colby Parkinson | 6.72 | 7.60 | 7.50 |
| TE | Dalton Schultz | 27.18 | 3.80 | 6.75 |

These are frozen research alerts, not current start/sit advice, verified availability or recommended drops. No injury or roster-cost adjustment. All outcomes pending.

## Actual league availability intake
Optional local JSON passed as --league-file. Use league's observed Players page or exported user-reported list, mapped to exact ESPN player ID. Shape (illustrative only, not real observations):
```json
{"season":2026,"week":15,"observed_at_utc":"2026-12-16T21:05:00Z","players":[{"espn_id":123,"status":"free_agent"},{"espn_id":456,"status":"on_waivers"}]}
```
Statuses free_agent, on_waivers, rostered_self, rostered_other, unknown. No league ID, owner names, passwords, cookies or account details needed. List must be <=2h old at actual capture, not future dated and captured pre-first kickoff. Reject duplicate IDs, invalid statuses, stale/future times. Absent=unknown. Actual reported free agents and waiver claims ranked separately irrespective of global ownership, only inside existing history-screened pool. No automatic add/claim/drop. Do not commit private user inputs or roster details without user authorization. No real league list was supplied.

## Validation
Local synthetic intake tests and successful GH run tests passed: valid low ownership vs missing, high global ownership but user-reported free agent, unknown global ownership with user-reported waiver claim, stale and future timestamps. Actual prospective frozen archive's rankings replayed exactly from candidate feature data with outcome-free whitelist. New grading script verified official schedule/stats gate on same captured sources: PENDING_FULL_HORIZON, 0 of Weeks 15–17 complete, 0 rankings graded. Synthetic grader test verified two documented hits and unresolved no-record case. No early actuals, no future ranking changes.

## Reproduce
- capture code research/fi_waiver_capture.py (d3bb18af463a7a241932114ea72601e57ef905a1)
- workflow .github/workflows/fi-waiver-capture.yml (85a374bb5db5a9d49d2928edc24be8433e286b80)
- successful workflow https://github.com/Lenardjr/NFL-Edge-/actions/runs/49905684999
- data/fi_waiver_forward/run-49905684999-1.json, exact artifact 17050610010
- grade script research/fi_waiver_grade.py (7ef02bf720f03286a3f45338b6c2476bd9372ab7)
- grade after all three target weeks finish and 12h after last scheduled kickoff: python research/fi_waiver_grade.py --archive data/fi_waiver_forward/run-49905684999-1.json --out fi_waiver_grade/result.json. This reads new source data, does not revise frozen snapshot; reports pending otherwise.

Next: gather actual league candidate lists and roster slot status, compare acquisition vs keeping a bench player, benchmark first alerts against observed market changes and use real prospective outcomes rather than repeatedly tuning 2018–25.
