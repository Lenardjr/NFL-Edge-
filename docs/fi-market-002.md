# FI-MARKET-002 — Joint market and fantasy production evaluation

Research only. No production deployment, league transactions, or actual predictions added. Original Week 15 low-ownership cohort (194), frozen comparator lists (9 per strategy), and Week 15 interim provider snapshot retained exactly. Protocol defined Dec 18 after Week 15 kickoff, before a completed-week checkpoint or reading target production. Original player alerts truly pregame. Source and archive SHA checks; no re-ranking.

## Primary weekly checkpoint contract

For each week 15–17: after every game has recorded final scores and 24h after last kickoff, before earlier of 72h after last kickoff or 15 min before next week's first kickoff, take first successful paired observation; no replacement/cherry-picking. Require 16 games and 32 teams in each schedule week. Fetch same original Week 15 ESPN anonymous ownership query and next scoring-period query within 5 min with identical filter. Match original ESPN player ID, position and team. Require both ownership values agree within 0.10pp and both on same side of +5pp threshold; otherwise unresolved. No field publication timestamp or verified cache/UI semantics: cross-period agreement supports consistency, not freshness or exact market event time. Capture evidence, schedule recheck, immutable digest and append-only report. Prior Dec 18 interim snapshot is descriptive only, not part of primary checkpoint classification.

Positive market attention = at least one comparable weekly checkpoint in which original global ownership rises >=5 percentage points. No sampled rise = all three matched checkpoints below threshold. Other cases unresolved; a rise between checkpoints can be missed. Global ownership does not establish league availability.

Production grade only after all three weeks complete and 24h after last kickoff. At least two documented PPR starter weeks (RB/WR >=12, TE >=10); missing rows not assumed DNP or zero. A negative label only when even missing possible scores cannot yield two hits. Link exact player/week, game ID and valid game team. Recorded points explicitly incomplete if missing. Track first and second documented qualifying-game kickoff, hours from original alert receipt, and whether market rise observed before those kickoffs. These are observational proxies (not true market crossing time or live scoring update time); do not infer causality.

Joint categories: both (market + production); production-only (documented breakout + all checkpoints no sampled rise); market-only (observed rise + no documented breakout); neither; unresolved. Same fixed denominator for all groups. Report confirmed breakout rate bounds including unresolved outcomes, matched score weeks and market status. Overlapping selections and small cohorts not independently sampled trials.

## Actual readiness
GitHub Actions https://github.com/Lenardjr/NFL-Edge-/actions/runs/50323421629 completed successfully and appended data/fi_market_production/run-50323421629-1.json. Schedule receipt 2026-12-18 15:11 UTC (10:11 AM EST): Week 15 1/16 final, Weeks 16–17 0/16; 0 complete weeks; 194 tracked low-ownership players unresolved at primary checkpoint, 0 graded. No primary provider or player stats retrieved; earlier interim observation identified by SHA 9ee5b92e299eab7f5e13188d4ea760bff7f91a4cb5bd0fbba148aa7596d0b5ba.

Conditional checkpoint windows in Eastern time (opening inclusive, closing exclusive):
- W15: Dec 22 8:15 PM – Dec 24 8:00 PM.
- W16: Dec 29 8:15 PM – Dec 31 8:00 PM.
- W17: Jan 5 2027 8:15 PM – Jan 7 8:15 PM.
These are based on captured schedule and can shift. All require complete schedule scores. Run workflow_dispatch on fantasy-intelligence-v2 during each open window. Full production grade earliest after Week 17 complete + buffer; can rerun grade outside final window, but missed ownership checkpoints cannot be reconstructed. No recurring workflow enabled; readiness gate and synthetic capture/grade logic tested, real cross-period request agreement and full actual scoring path not yet exercised.

Local tests: fixed 194 denominator; missing primary checkpoint means unresolved; threshold disagreement within tolerance unresolved; positive observed despite missing future checkpoints; negative requires 3 comparable observations; synthetic all five joint labels, unknown scores, recorded-week thresholds, fixed selection counts. No real target outcomes consulted. Code eff4e49ac80f77ff319c391e1768c0f9bcb1fde3; workflow 6aff777b64c8cc51cb8193a1be5586270985bd7a.

Next: execute eligible checkpoints without modifying forecasts, and separately consolidate draft / waiver / roster / trade validation into a model evidence registry so historical simulated results cannot be confused with actual prospective performance.
