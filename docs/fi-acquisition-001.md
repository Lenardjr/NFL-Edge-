# FI-ACQ-001 / 002 — Acquisition value research and local roster intake

Research branch only, no production promotion or real acquisition actions.

## Historical simulation

2018–25, 85 decision weeks, 4 sampled focal seats per format per week, 680 matched scenarios, 2,720 policy decisions. All decisions use only weeks w-4 through w-1 stats. Download receipts hashed. Reconstruct synthetic room each week from prior-four-calendar-week recorded PPR plus fixed N(0,3) noise. Every league team fills required positional rounds, flex, and three bench slots. Room-level availability explicitly excludes all rostered players. These are not historical fantasy transactions or continuously managed leagues.

- 8 teams: RB2, combined WR/TE2, skill flex1, 3 skill bench.
- 12 teams: RB2, WR2, TE1, skill flex1, 3 skill bench.
- QB, kicker, DST omitted. No injury/IR/keeper/FAAB/trade cost.
- Forecast index: 50% recent two-calendar-week recorded PPR, 25% prior-four-calendar-week recorded PPR, 25% opportunity (.65 per carry +1.5 per target in preceding two calendar weeks divided by two), clipped at zero. Fixed weights exploratory, not fitted. Last recorded team and known historical schedule week labels approximate bye eligibility; not verified historical reporting timestamps.
- Available shortlist union of top four per RB/WR/TE based on recent points, opportunity and projection. Protect every existing planned starter in any of three horizon weeks; user may additionally protect owned players. Legal swaps preserve roster size and positional minima. All strategies share same pool and protected drops.
- Hold; recent-points best positive individual gain; opportunity best positive individual gain; roster value best marginal three-week utility gain >=1. Roster utility = 80% normal lineup forecast and 20% mean one-planned-starter-removed forecast. The 20% is a fixed stress weight, not injury probability. Three-week lineups selected using frozen forecast; no hindsight substitutions.
- Stress outcome evaluation: remove one fixed randomly chosen hold starter each week from every strategy, select remaining using frozen forecast. This is a synthetic absence, not observed injuries.
- Actual three-week score contrast cancels identical player-starts, and if any differing player-week is missing, edge is unresolved. No zero imputation. Empty projected lineup slots are zero for both comparisons.
- Outcome isolation, legal rosters, protected player/hold, explicit availability, and missing-record tests passed.

## Common-case results
Mean actual three-week starting-lineup points vs hold, on identical resolved scenarios *within each format and condition*:

| Strategy | 8 normal (n=202/340) | 12 normal (n=174/340) | 8 stress (n=169/340) | 12 stress (n=161/340) |
|---|---:|---:|---:|---:|
| Hold | 0 | 0 | 0 | 0 |
| Recent | +1.13 | +1.60 | +2.93 | +5.55 |
| Opportunity | +6.04 | +6.37 | +9.50 | +9.13 |
| Roster-aware | +6.87 | +3.67 | +13.61 | +10.16 |

376/680 common normal resolved, 330/680 common stress resolved; potentially nonrepresentative complete cases. Normal vs stress use different common samples. Roster-aware positive equal-year means vs hold in 7/8 (8 normal), 5/8 (12 normal), 8/8 both stress. Mean equal-year edges +7.59, +3.94, +14.47, +9.20 respectively. Pairwise available-case vs hold roster-aware +6.32 normal / +14.30 stress (8), +5.39 / +11.61 (12).

Direct common-case roster-aware vs recent: +5.73 normal/+10.68 stress (8), +2.07/+4.61 (12).
Direct common-case roster-aware vs opportunity: +0.83/+4.10 (8), -2.69/+1.03 (12).
Direct pairwise roster-aware vs opportunity: +2.11 normal/+3.47 stress (8), -1.71/+0.69 (12).

Roster-aware move rates 324/340 (8) and 322/340 (12). High rates may reflect synthetic fresh room assignment and protecting only projected starters rather than real ongoing roster construction and transaction costs. No legal move in 32 of all 680 scenarios. Average available pool 228.15, average legal swaps 35.84. Actual win/tie/loss summaries are lineup-score comparisons, not fantasy league wins. Many comparisons tie because same move or same lineup. 8-team roster-aware normal beat hold in 56.9%, ties 10.4%; under stress 66.9%, ties 8.9%.

## Research decision
Roster-aware choice is promising for eight-team format and synthetic depth stress, but simple opportunity remains stronger in 12-team normal conditions; no universal winner. Prospective real-roster evaluation and missing-outcome/roster-cost sensitivity required. Reused seasons and shared correlated outcomes not independent. Do not promote or interpret simulated absent-starter stress as calibrated injury protection.

## FI-ACQ-002: verified pregame actual-data readiness
Exact artifact 17050610010 from FI-WAIVER-003 run 49905684999 downloaded and frozen.json GIT blob 4a93df91fdcf34f522675e77710611209566cc7e matched archived file, SHA256 528e1e737a17a4733b9c8655bcbed5a4d0984199daa12599b237cfa7f9a6ad63. All required raw-source hashes and completion timing validated. Source frozen 2026-12-16 21:10:44 UTC; derivative intake readiness checked 22:12:24 UTC, before Dec 18 01:00 UTC cutoff. Full prior-history skill board 331 players, 330 uniquely matched provider ID + position/team, 1 unresolved; this is a broader cohort than prior 238-player breakout screen. No actual user roster supplied.

`research/fi_acquisition_intake.py --artifact <extracted original artifact> --league-file <local JSON> --out <local result JSON>` can handle user-reported complete RB/WR/TE roster and explicit FA vs waiver list. JSON shape uses season, week, format (8_combined or 12_standard), full_skill_roster_confirmed=true, observed_at_utc, and players array of {espn_id, status, protected?}. Statuses free_agent, on_waivers, rostered_self, rostered_other, unknown. Skill bench count derived from full reported skill roster; no QB/K/DST drops. Never infer availability from absent entry; unresolved owned ID blocks, unresolved nonowned excluded; reject stale (>2h) and future league lists, duplicates, unsupported format, incomplete roster, or stale (>36h) or post-cutoff frozen source. User-protected players cannot drop. Free agent and waiver candidate decisions separate. Outputs HOLD or REVIEW_SWAP only; no automated platform transaction, no FAAB/claim probability, and no private roster details committed. Use fresh snapshot for future weeks, only while source timing valid. The local synthetic-list test against the verified current board passed availability, protected drop, stale time, missing owned player and duplicate-ID controls; no real league data tested.

## Reproduce
- research/fi_acquisition.py (575f2977126cd44a59d0d999b0fb7ce61bbbeea6)
- .github/workflows/fi-acquisition.yml (53ddbbdae98171e3a5cbd7347ef4ee15714c2619)
- workflow https://github.com/Lenardjr/NFL-Edge-/actions/runs/49917514906 succeeded, decision/scenario CSVs in artifact
- data/fi_acquisition_research/run-49917514906-1.json
- research/fi_acquisition_intake.py (deb484aa43cde78557b0c1f3dff67cd942773698)
- data/fi_acquisition_research/readiness-49905684999-1.json (6ae7b04a7cdcb05545b1129f7e9e52b4515f4bec)
