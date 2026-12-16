# FI-DRAFT-004 — date-qualified offseason role and rookie draft capital

[Successful final workflow](https://github.com/Lenardjr/NFL-Edge-/actions/runs/49859236730); archive `data/fi_draft_research/role-run-49859236730-1.json`. Previous attempts corrected artifact extraction and franchise alias mapping; final audit explicitly rejects traded pick rows even when linked retrospectively to the selected player. 2,737 player-linked pick rows excluded; 1,204 historical player-trade rows retained, 1,198 mapped/usable, all dates valid. These are all-source counts, not just study seasons. 798 skill-position draft picks in 2016–25, no remaining unknown-team or ambiguous-pick rows. Original and expanded source digests verified; recent baseline replicated and evaluation-season outcome perturbation did not change predictions. Results were unchanged by the final traded-pick exclusion. Research branch only.

## Strict temporal features

Trade cutoff strictly after prior regular-season end and before first date of each fantasy ADP sample; draft information availability gated at June 1 (all included NFL drafts concluded by then). Source draft pick fields restricted to season/round/pick/team/GSIS/position. Prior last recorded team + consistent dated trade chain forms a proxy, not actual current roster; free-agent signings, releases, injuries, and other personnel movement not captured. Peer departure/arrival opportunity is prior-year workload, not guaranteed future workload. Drafted competition uses prior team proxy and draft-day team only. Rookies confirmed only by same-year draft ID/position and absence of prior NFL production; undrafted/no-history candidates fall back to market. Position-specific fixed ridge from FI-DRAFT-002, separate pooled draft-capital ridge for confirmed drafted rookies. Data retrospectively revised; reused years 2018–25 are development, not independent prospective holdout.

## Results — 1,342 recorded player-seasons, 2018–25

| Model | All years MAE | 2023–25 MAE |
|---|---:|---:|
| Market | 58.36 | 57.94 |
| Fixed blend | 58.05 | 57.71 |
| Learned history | 58.05 | 57.46 |
| Trades | 58.36 | 57.22 |
| Rookie competition | 58.24 | 57.41 |
| All role signals | 58.54 | 57.20 |
| Rookie capital | 58.13 | 57.59 |
| Combined | 58.62 | 57.33 |

Veterans with trade exposure: 231 scored rows; history 58.52 MAE vs trade model 61.03. Recent 104 rows: history 60.60 vs trade model 59.88 (small recent gain), earlier 127 rows: history 56.82 vs trade 61.96. Own traded player 48 scored rows: blend 65.00 vs trade 73.05. Confirmed drafted rookies 154 scored rows: market MAE 56.34 vs rookie-capital 57.03. No robust aggregate improvement; no model promotion.

## Draft targets on common forecast market reference

Top 10 ranked predicted surpluses each season, selected independently of recorded outcomes from same eligible identity/previous-history or confirmed drafted rookie universe. Methods choose different price distributions so this is not a price-matched pick evaluation:

| Model | Resolved / 80 | Exceeded market | Mean realized surplus | Mean ADP (all selected) |
|---|---:|---:|---:|---:|
| Fixed blend | 77 | 49 | +26.84 | 41.7 |
| Learned history | 80 | 48 | +14.24 | 48.1 |
| Trade context | 80 | 41 | +6.68 | 69.7 |
| Rookie competition | 80 | 46 | +5.72 | 58.2 |
| All role | 80 | 40 | +5.31 | 73.4 |
| Rookie capital | 80 | 47 | +13.45 | 62.4 |
| Combined | 80 | 44 | +7.62 | 76.8 |

Surplus in 17-game-equivalent points for earlier shorter seasons, not league-win impacts. Three blend selections unresolved, not zero-imputed. These results do not establish an advantage over actual draft-room alternatives.

## Next

Keep fixed blend as decision research comparator and learned history as point prediction comparator. Test within identical draft-price bands, with alternative players actually projected available and position-relative replacement value, not just absolute season points. Separately formulate a future-opportunity model trained on broader prior NFL population (including undrafted players) and prospective snapshots of reliable roster/usage context. Begin waiver breakout evaluation using timestamp-qualified data rather than infer historical active free agents from later outcomes. No default/production branch change.
