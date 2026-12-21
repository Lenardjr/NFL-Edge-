# FI-DRAFT-008 — Detect the cheaper RB who can outperform the premium RB

Research only, no production promotion. User's example is 2026 Chase Brown vs Chuba Hubbard, not the reconstructed 2025 example in FI-DRAFT-007. The desired output is an independent assessment of likely production and upside, not just a draft-timing optimizer.

## Historical protocol
Verified archive 2018–25, expanding market-free fit on earlier seasons, evaluating 2019–25. 2018 is training-only. Two fixed price-based cohorts: near (earlier ADP 1–60, later within 24 picks); round2_wide (earlier ADP 9–24, later >24 and at most 100 picks later). Same position RB. All pair rows share season/player outcomes; no independent inference. Complete common-support outcomes and forecasts, including prior-history requirement, exclude missing data. Evaluate actual season PPR gap, direction, 50+ point upsets, costly false overrides, net points versus always picking earlier ADP. Compare archived forecasts, prior points, and market-free ridge trained on prior points, opportunity, efficiency, late usage and role context. Margins 0/20/50, no parameter selection or 2026 tuning. See summary for complete results.

| Cohort | Eligible pairs | Common complete | Cheaper RB scores more | Cheaper RB +50 or more |
| --- | ---: | ---: | ---: | ---: |
| Near | 1531 | 1215 | 508 (41.81%) | 320 |
| Round2 wide | 1574 | 1255 | 283 (22.55%) | 157 |

At zero forecast-gap threshold, existing blend detects only 7 of 157 wide 50+ point upsets, with 15 severe false overrides (cheaper pick loses by >=50). Existing role_all 2/157, 4 severe false overrides. Market-free fit detects 33/157, but 137 severe false overrides, mean -11.26 season PPR per comparison versus earlier ADP. All wide models nonpositive mean gain. More complex or independence from ADP by itself does not solve this. No model promoted.

## User case (separate retrospective diagnostic; never fed to test)
- Aug 29, 2026 DraftKings Network dated draft board: Chase Brown ADP 14.6, Chuba Hubbard 96.1. Source: https://dknetwork.draftkings.com/2026/08/29/full-2026-fantasy-football-cheatsheet-top-200-ranks-rb-wr-profiles-sleepers-qb-te-league-winners/
- Fantasy Stat Tracker through week 14, both 13 games: Brown 173.6 PPR, Hubbard 299.5; difference 125.9. Provider scoring/coverage may differ. https://www.fantasystattracker.com/nfl/players/BrowCh10/chase-brown ; https://www.fantasystattracker.com/nfl/players/HubbCh01/chuba-hubbard
- Archived 2025 PPR totals actually favor Brown (282.6 vs Hubbard 125.4), while 2024 Brown 255 and Hubbard 241.6. The 2026 reversal is not captured simply by prior-year points.
- Aug 24 preseason reporting indicated expected Hubbard/Brooks committee, Hubbard's prior strong 2024 production and possible unresolved 2025 injury effect, plus current hamstring recovery uncertainty. https://www.draftsharks.com/fantasy-football-news/82335/dave-canales-signals-week-1-split-for-chuba-hubbard-and-jonathon-brooks
- Sept 4 preseason reporting placed Perine second to Brown but mentioned opportunity on first-team preseason drives. https://www.cbssports.com/fantasy/football/news/bengals-samaje-perine-backing-up-brown/
- These are candidate factors and contradictory information known before the season, **not proof the 2026 reversal was predictable**. 2026 is known development case. In-season performance/role changes cannot enter historical preseason forecasts.

## Next development gate
Address hypotheses: recoverable injury-discount vs deteriorating talent, concentration of backfield role, goal-line access, opponent/teammate injury and role scenarios, team opportunity/environment, prior multi-year peak with recency and regression, draft cost independently. Preserve low/base/high role scenarios and uncertainty; validate both early selection and cheaper watchlist precision, severe false positives, coverage, and actual PPR/cost. Need timestamped preseason history and untouched future snapshots; no retrospective hand-tuned Brown/Hubbard override. Draft Desk and Game Engine unchanged.

## Reproducible evidence
Actions run https://github.com/Lenardjr/NFL-Edge-/actions/runs/50844159261 (passed); artifact 17455787940 (pairs.csv, summary.json). CI summary `data/fi_draft_research/headtohead-run-50844159261-1.json`.
