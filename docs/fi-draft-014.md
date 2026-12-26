# FI-DRAFT-014 — Risk-adjusted draft value
**Status: exploratory, reused seasons; no promotion.**
[Actions run 51870332290](https://github.com/Lenardjr/NFL-Edge-/actions/runs/51870332290) succeeded; artifact 17880907705 (fi-draft-risk). Local and CI summaries matched exactly, including phase-13 CSV SHA and metrics. [Verified summary](../data/fi_draft_research/risk-run-51870332290-1.json). Product context: [Corporation product direction](corporation-product-roadmap.md).

## Method
2020–21 initial residual archive; expanding 2022–25 replay. Use prior years' actual minus rolling prediction errors from phase 13, conditioned on ADP bands 1–24, 25–60, 61–124, >124. Shrink within-band residual distribution toward pooled distribution using 30 pseudo-observations. Predictions clipped at zero. Compare market-derived forecast, hybrid direct and workload-factor model on same prior-history RBs. Risk score = residual-adjusted expected points − 0.25 × expected points shortfall below market. Breakout = normalized season PPR ≥200 and surplus ≥50; bust = at least 50 below market. Outcome mutation checks for 2022 forecasts, distributions and two-pick policies passed. Full phase 13 receipt and underlying role archive verified; no later season labels in decision. Market means historical ADP-fit projection, not an ESPN forecast.

## Probabilistic performance
Discounted RBs ADP 25–124: 109 slots, 108 resolved (all prior-history RBs 195 slots, 193 resolved). Lower MAE, CRPS and Brier better; 60% interval coverage should be near 60%.
| Model | Resolved | MAE | CRPS | Central 60% coverage | Outperform Brier | Breakout Brier | Bust Brier |
|---|---:|---:|---:|---:|---:|---:|---:|
| hybrid_direct | 108 | 61.20 | 43.23 | 52.8% | 0.274 | 0.207 | 0.184 |
| hybrid_factor | 108 | 61.34 | 43.34 | 52.8% | 0.277 | 0.208 | 0.185 |
| market | 108 | 61.23 | 42.67 | 48.1% | 0.259 | 0.205 | 0.191 |
Overall all-history CRPS market 43.78 vs hybrid direct 46.35, factor 46.61. Discounted interval coverage 48.1–52.8% indicates undercoverage. Market comparison stronger on aggregate distribution quality; lack of calibration, no customer-grade percentages.

## Watchlist
Top 5 per season by expected surplus: factor 7 breakouts, 0 busts, +39.92 average surplus, mean ADP 87.53. Early-market order had 7 breakouts, 5 busts, −0.28 surplus, ADP 34.10; calibrated market surplus shortlist had 4 breakouts, 7 busts, +6.80 surplus, ADP 81.10. Not cost-matched. Risk score produced exactly the same shortlist as expected surplus in this cohort; no evidence of incremental value from penalty.

Matched comparison: equal number chosen by season within fixed 24-pick ADP bands (25–48, 49–72, 73–96, 97–124). Market selects by residual-adjusted surplus, overlap allowed, no actuals used in selection.
| Model | Policy | Breakouts | Busts | Mean surplus | Mean ADP |
|---|---|---:|---:|---:|---:|
| hybrid_direct | hybrid | 6/20 | 0/20 | 33.59 | 90.69 |
| hybrid_direct | matched_market | 5/20 | 3/20 | 29.54 | 97.63 |
| hybrid_factor | hybrid | 7/20 | 0/20 | 39.92 | 87.53 |
| hybrid_factor | matched_market | 4/20 | 2/20 | 30.30 | 94.37 |
Factor difference +9.61 points, 2/4 seasons higher surplus; mean ADPs differ by ~7 positions, approximate not exact cost match. Small, reused sample; not evidence of stable advantage.

## Pair probabilities
Compare nearby earlier and later RBs (anchor ≤60, gap ≤24) and round-2 anchors ADP 9–24 to cheaper RBs >24 within 100 ADP positions. Marginal residual distributions combined assuming independence; no direct observed joint uncertainty. Require cheaper predicted mean higher AND P(cheaper outscores early)>=(0.60) for override.
| Model | Cohort | Resolved pairs | Pair Brier | Overrides | Wins/losses | Mean gain vs always early |
|---|---|---:|---:|---:|---:|---:|
| hybrid_direct | near | 619 | 0.260 | 26 | 4/22 | -4.30 |
| hybrid_direct | round2_wide | 762 | 0.197 | 1 | 0/1 | -0.03 |
| hybrid_factor | near | 619 | 0.265 | 41 | 10/31 | -4.32 |
| hybrid_factor | round2_wide | 762 | 0.203 | 3 | 0/3 | -0.25 |
| market | near | 619 | 0.239 | 0 | 0/0 | 0.00 |
| market | round2_wide | 762 | 0.185 | 0 | 0/0 | 0.00 |
Cheaper actual win rates 39.7% near, 24.5% wide. Hybrid overrides generally lost; market pair probability more accurate. Pair rows share players, seasons and outcomes; not independent evidence.

## Two-pick package decisions (synthetic)
8-team combined WR/TE and 12-team standard WR. Common round-one ADP selection. Round two choose RB now + receiver next, or receiver now + RB next; independent 48 inner noisy ADP ranking draws, 3 realized synthetic rooms per seat per season. Select first/next within 2 league rounds on the available mean-ADP board; extend next-pick window only when required opposite position absent. No opponent roster legality, real draft availability or weekly lineup simulation. Same market input for non-RBs; hybrid only where prior-history RB forecast available. Compare common complete 2-pick outcomes, not league wins.
| Format | Policy | Common/attempted | Actual two-pick points | Gain over market-adaptive |
|---|---|---:|---:|---:|
| 12_standard | hybrid_mean | 134/144 | 405.48 | -24.24 |
| 12_standard | hybrid_risk | 134/144 | 414.66 | -15.07 |
| 12_standard | always_rb_now | 134/144 | 442.60 | 12.88 |
| 12_standard | always_rec_now | 134/144 | 429.62 | -0.10 |
| 8_combined | hybrid_mean | 89/96 | 458.37 | -27.27 |
| 8_combined | hybrid_risk | 89/96 | 446.69 | -38.95 |
| 8_combined | always_rb_now | 89/96 | 462.13 | -23.51 |
| 8_combined | always_rec_now | 89/96 | 516.70 | 31.06 |
Hybrid policies underperform market-adaptive in both formats. Always receiver now appears stronger in 8-team sample, but annual results unstable and cannot promote; no actual league evidence.

## Limits and disposition
- All years reused; initial residual sample only two seasons, no unseen validation.
- Marginal empirical residual distributions with 30 pooled pseudo-observations; clipped at zero, no injury diagnosis, no true parametric certainty.
- Outperform = points above prior-fit market, bust = at least 50 points below; not medical or actual ESPN rankings. Breakout = >=200 and >=50 above market.
- Pair probability assumes independent player residual draws; pair rows share outcomes and are not independent observations. No inferential claims.
- Synthetic round-two board from noisy 12-team archival ADP; opponent roster constraints absent, availability not validated against actual drafts. 48 inner draws; two-pick sum only, not weekly starters or league wins.
- Risk coefficient and probability threshold chosen for transparent sensitivity, not calibrated to user utility. Market uses same residual method and broad coverage; missing RB history uses market fallback; unresolved outcomes not zero-filled.
- No 2026 outcomes used, no customer/production promotion.
No production policy change. Retain factor shortlist as a hypothesis for prospective testing, not a validated recommendation. Recalibrate residual intervals and compare price-matched choices under independent seasons before customer claims. Next gate: freeze prospective player-risk/market-relative watchlist protocol, archive inputs and predictions at decision time, then grade all resolved decisions before adjusting. Investigate high-confidence false overrides before improving recommendations.
