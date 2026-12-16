# FI-DRAFT-003 — expanded ten-season preseason draft research

[Successful second-attempt workflow](https://github.com/Lenardjr/NFL-Edge-/actions/runs/49856068945); aggregate archive `data/fi_draft_research/expanded-run-49856068945-2.json`. First attempt timed out retrieving nflverse 2018 weekly CSV, second succeeded. No source substitution or season dropping. Six older ADP archive windows plus six older weekly statistics files (2015–20) retrieved; original 11 files verified against receipt digests. All results archived on research branch only.

Source: [Fantasy Football Calculator](https://fantasyfootballcalculator.com), 12-team PPR mock draft ADP. Metadata confirms all samples end before first regular-season game. No current team labels used.

| Season | Mock drafts | ADP skill rows | Unique identity | Recorded outcome |
|---|---:|---:|---:|---:|
| 2016 | 956 | 163 | 156 | 155 |
| 2017 | 685 | 163 | 156 | 155 |
| 2018 | 2494 | 168 | 161 | 159 |
| 2019 | 2167 | 170 | 160 | 158 |
| 2020 | 2403 | 174 | 167 | 165 |
| 2021 | 1709 | 183 | 177 | 175 |
| 2022 | 1633 | 146 | 141 | 141 |
| 2023 | 3146 | 177 | 174 | 174 |
| 2024 | 1371 | 178 | 174 | 173 |
| 2025 | 8470 | 206 | 200 | 197 |
| Total | 25034 | 1728 | 1666 | 1652 |

1447 player-seasons with both prior and target production. 62 unmatched/ambiguous IDs and 14 mapped rows without outcomes excluded from point-error evaluation. No missing outcome zero imputation. 2016–20 season totals, cumulative opportunity and recorded-week counts normalized by 17/16 for comparability; actual raw totals preserved. Earlier late window is final six calendar weeks, not six confirmed games. Rate features unchanged. Research-era schedule and team context differ; exposure normalization is simplistic.

## Paired recent replay (2023–25, identical 544 scored rows)

All model weights, penalty and feature groups unchanged. The original recent source rows/features matched exactly; original MAE replicated and evaluation outcome perturbation did not alter forecasts.

| Model | 2022+ training MAE | 2016+ training MAE |
|---|---:|---:|
| Market | 58.60 | 57.94 |
| Fixed blend | 57.91 | 57.71 |
| Ridge history | 58.74 | 57.46 |
| + Volume | 59.23 | 57.99 |
| + Efficiency | 59.43 | 57.91 |
| + Momentum | 59.02 | 57.74 |
| All groups | 59.60 | 58.30 |

Every family gains from expanded history on this sample. Ridge-history MAE improved 2.18% versus its short-training version; it also has the lowest recent RMSE (72.03), but MAE improvement versus the expanded fixed blend is only 0.25 pts. Full model remains inferior to simpler history-only alternatives. Additional 2018–22 walk-forward (798 scored rows, 17-game-equivalent older totals): market 58.65, fixed blend 58.29, ridge history 58.45, full 59.23. Across 1,342 scored rows 2018–25, fixed blend 58.0538 MAE and ridge history 58.0469 MAE effectively tied. These are retrospective development results, not independent collected forecasts.

## Draft-target selection

Expanded fixed blend top ten per recent season: 30 selected, 29 known outcome, 17 exceeded that model's market expectation, +18.10 mean realized surplus. Ridge history: 30 resolved, 17 positive, +4.15 mean. Full model: 30 resolved, 17 positive, +3.64. Short-training blend +11.26 on 29 resolved. Short vs long surplus uses a different fitted market reference, so these surplus means must not be interpreted as a direct paired improvement in decision value. Next selection audit should use an identical market reference and matched price bands.

## Decision

Dataset expansion passed. Retain both simple fixed blend and learned-history ridge as research comparators; no winner promotion or production/default branch change. The added generic historical features did not show compelling incremental accuracy. Next research should decompose future opportunity and efficiency, add historical date-qualified preseason role signals and rookie pathways, and measure draft value with shared reference plus league format. Preserve independent prospective data rather than claim reused seasons as out-of-sample validation.
