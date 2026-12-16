# FI-BENCH-001 — prospective weekly benchmark (v0.6.9)

## Frozen Week 15, 2026 comparison

- FI archive: `data/fi_forward_archive/run-49717840349-1.json`, frozen 2026-12-16 04:23:49 UTC (December 15 23:23:49 EST).
- Benchmark archive: `data/fi_benchmark_archive/run-49718876302-1.json`, ESPN response received 2026-12-16 04:31:22 UTC (7.55 minutes later).
- Benchmark archive SHA-256: `caf1ffbf9cad2508a6d8590ace3eb4da3456db869553f5855ec01985b8e360c0`.
- [Successful capture and initial pending grade](https://github.com/Lenardjr/NFL-Edge-/actions/runs/49718876302).
- 199 eligible FI forecasts; 172 matched (86.43%); 27 lack usable raw ESPN weekly projection stat records. They are excluded, not assumed to have zero points.
- QB 25/32, RB 44/49, WR 65/76, TE 38/42.
- Zero duplicate ESPN player IDs in the response; unique bidirectional nflverse GSIS/ESPN mapping and matching team/position required. No name-only matching.
- Archive includes original FI checksum, source checksums and capture receipts. Raw ESPN source and player master were retained as run artifacts (90-day requested retention).

## Evaluation contract

Research branch only. The anonymous, undocumented ESPN fantasy API supplied weekly projected raw statistics, not displayed fantasy totals: appliedTotal was absent for all 172 matched records. The capture converts the available raw stats into fixed full-PPR scores using community-documented stat ID mappings. This is an ESPN-derived comparator, not a verified copy of ESPN's UI or a specific league's scoring. Within a nonempty scoring projection, omitted individual stats are treated as zero; absent projection records are not. Capture requires the same season/week, source projection and weekly split, timestamps within 60 minutes of original FI capture, and both captures more than 15 minutes before kickoff.

The grader verifies original forecast checksum and paired records. It waits for a recorded final score and at least 24 hours after kickoff, then compares both forecasts against recorded actual fantasy outcomes. Published nflverse PPR and a common-components score (including total lost fumbles and special-teams TDs) are reported separately because scoring definitions can differ. Unresolved outcomes are reported, not imputed in the primary comparison. Close same-position or skill-flex pairs (ESPN gap at most 5 points) are overlapping decision tests, not independently sampled actual league matchup wins.

Initial grade: PENDING_OR_NO_RECORDED_OUTCOMES; 172 matches, 0 completed eligible rows, 0 resolved outcomes. No accuracy or superiority claim is supported yet. Re-run grading after Week 15 outcomes are available; preserve the original prediction and benchmark files unchanged. Coverage and scoring limitations must accompany any reported result. No recurring schedule or production deployment was enabled.

## Next research

Begin season-level draft intelligence while prospective weekly validation remains pending: audit historical date-stamped preseason projections and ADP sources, define preseason cutoffs and leakage controls, measure draft value versus ADP and positional replacement with walk-forward season tests; eventually connect these to waiver breakout identification. A league-specific draft board requires scoring and lineup rules, including Justin's combined WR/TE format.
