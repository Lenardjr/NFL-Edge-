# FI-SEASON-009 — League-specific replacement value

**Exploratory, no production promotion.** [Successful corrected run 50807139515](https://github.com/Lenardjr/NFL-Edge-/actions/runs/50807139515); aggregate `data/fi_draft_research/season-league-value-run-50807139515-1.json`. Independent local execution agrees at reported precision. Initial run 50806841639 failed on 2022 12-team five-bench draft inventory; corrected deep-only legality guard checks remaining global fixed positions, non-QB FLEX demand, optional slots, QB caps and stock at each pick. All 80 deeper drafts preflight passed; all 80 shallow initial focal rosters still exactly reproduce prior archives. No future participant used to fill board or tuning to outcomes.

## Design

160 synthetic focal draft rooms: 4 seasons (2021–24), 8/12 team formats, 2/5 bench slots, every seat. Same seed and draft policy across depths, deeper draft uses more preseason board players (not same ownership). Opponents fixed deterministic mixture of recent-PPR forecast, opportunity blend, patient (>2 projected utility), periodic (alternate-week waiver participation), not actual fantasy managers. Rotating priority, up to three fallback claims per manager and one win, frozen preclaim pool. W3–4 competitive common warmup, fork W5, W5–12 transactions, W13–14 no moves, W5–14 scored. Same kickoff-aware base lineup manager; candidate top 3 per group from each of baseline/fixed/adaptive forecast, shared by all strategies. 6,400 focal roster-week rows, 24,000 paired contrasts, 66,560 manager-week claim ledger rows (incl no-transaction followthrough). No skipped cutoffs.

Four controlled arms:
- Baseline: prior + recent scoring, three-week starter forecast and 20% bench raw value.
- Opportunity: same utility, fixed 25% role proxy blend.
- Reserve surplus: fixed opportunity forecast, same starter value; reserve credit only 20% of positive surplus above positional replacement from room's preclaim eligible unowned pool. Median of up to five highest projected available players per group and horizon week, nonnegative floor. No automatic free-agent starter, no guarantee of access; equal >1 hurdle and no watch bonus.
- Adaptive surplus: same reserve-surplus utility; use prior-season per-position alpha chosen on fixed grid 0,.25,.5,.75,1 to minimize next-week recorded PPR squared error (two prior records, last week observed, weeks 5–12). Fit on seasons strictly before target year, not based on waiver results. Conditional recorded production only; not calibrated all-player/calendar expected PPR.

## Common-support realized weekly PPR vs active baseline (W5–14)

| Configuration | Common support | Opportunity | Reserve surplus | Adaptive surplus |
|---|---:|---:|---:|---:|
| 8 combined, 2 bench | 219/320 | −0.871 | +0.667 | −0.878 |
| 8 combined, 5 bench | 242/320 | +0.965 | +0.530 | +0.418 |
| 12 standard, 2 bench | 282/480 | +0.582 | +0.944 | +0.229 |
| 12 standard, 5 bench | 337/480 | −0.438 | +0.251 | −0.716 |

Recorded and inferred-bye common support and means identical; 1,080/1,600 = 67.5%. Reserve surplus vs fixed opportunity +1.538/−.435/+.362/+.689 respectively. Deeper 12-team consistent positive annual surplus-vs-opportunity means (.084,.540,1.382,.663), but baseline advantage positive only 2023 and extended assumptions −.017 vs baseline. Eight shallow surplus-vs-baseline 2021–24 −5.120,+1.984,+1.592,+2.988. Extended sensitivity (broader zero assumptions) reserve vs opportunity +1.006/−.135/−.027/+.473; reserve vs baseline +.147/+.963/+1.681/−.017. Do not promote universal rule. Adaptive vs fixed reserve −1.545/−.112/−.715/−.967 primary and negative in all four extended sensitivity tiers.

## Scarcity is room-specific

Mean fixed-opportunity projection of up to five eligible unowned positional replacements, three-week horizon, baseline rooms during transactions:

| Room | QB | RB | Receiving combined | WR | TE |
|---|---:|---:|---:|---:|---:|
| 8 combined 2 bench | 14.76 | 11.67 | 12.48 | — | — |
| 8 combined 5 bench | 13.80 | 10.28 | 11.37 | — | — |
| 12 standard 2 bench | 12.09 | 9.39 | — | 10.34 | 6.98 |
| 12 standard 5 bench | 10.36 | 7.35 | — | 8.49 | 6.09 |

Every position's projected replacement level decreases with deeper bench within its format. This is a simulated estimate, not actual waiver ownership or verified availability. Fixed projection of 12 PPR RB has +.33 vs shallow 8-team replacement and +4.65 vs deep 12-team replacement; illustrates relative value, not acquisition gain by itself.

Focal moves opportunity → reserve surplus: 195→197 (8 shallow), 184→119 (8 deep), 269→269 (12 shallow), 208→157 (12 deep). Deep reserve abstention cuts transactions in both formats, but scoring benefit only versus opportunity in 12. More moves not necessarily better.

## Forecast-vs-decision distinction

24,756 format-labeled observed panel rows across 2018–24; duplicate formats and player windows not independent. Prior-year group fits select .5 QB/RB and combined receiver each test year; standard WR .5 in 2021 then .25; TE .75 in 2022 and .5 other years. Descriptive post-analysis from score panel (for each test season fit earlier years only, test identical recorded rows): aggregate 2021–24 MSE baseline 45.59, fixed 43.93, adaptive 43.52 (8) /43.53 (12). Lower MSE ~4.5% vs baseline, <1% vs fixed, but worse roster scoring for adaptive surplus in all four settings. Forecast fit objective differs from acquisition value and samples include owned players; no causal or independent predictive superiority.

## Decision / next step

Preserve replacement-level estimation as an explainable experimental league/roster context feature. Keep fixed opportunity model and reserve surplus as separate candidates; do not promote the adaptive blend or fixed replacement rule universally. Next isolate the actual marginal backup utility: scheduled starter absences, probability that a bench player is needed, and realistic competing free-agent access; evaluate reserve-credit ablation vs fixed baseline and compare acquisition value using ranking/decision objectives rather than only PPR MSE. Separately transfer replacement context to draft value research with league depth, price/ADP, and scarcity; freeze prospective scores and collect actual fantasy market benchmarks before production promotion. Four reused historical seasons, synthetic opponent mixtures, correlated room outcomes, retrospective report timing and missing differing player scores. No actual ownership, FAAB, prospective validation or ESPN superiority. No live actions.
