# Draft outlier case registry — user-supplied reference

Source: screenshot supplied by Justin Lenard, Dec 28, 2026, headed “Top-15 Best Draft Picks Since 2010,” bearing Fantasy Points branding and crediting Fantasy Football Calculator / nflverse. The original source's ranking criterion and exact scoring convention are not independently verified. The dataset is **outcome-selected and quarantined from all training, model selection, calibration, or performance claims**. It is a historical error-analysis and coverage queue only.

The [reported-case index](../data/fi_case_research/user-supplied-draft-outlier-cases.csv) transcribes 15 entries. The [archive check](../data/fi_case_research/archive-case-check.csv) independently recalculates scoring results from already archived nflverse rows: 7 scoring-matched seasons (2015–25), 5 ADP matches in the dated 2016–25 12-team PPR Fantasy Football Calculator archive, 1 absent from that cohort (Kyren Williams 2023), 1 older than ADP coverage (Devonta Freeman 2015). Six pre-2015 and two 2026 cases outside the current scoring archive are explicitly unverified; 2026 results may be in progress. A missing ADP row is not proof universally undrafted. PPR per recorded week is not necessarily games played. Source includes no complete unsuccessful-player controls.

In particular, Kyren Williams finished RB5 through Week 17 and RB7 including Week 18 in the archived scoring rows; the reported RB5 is compatible with a fantasy-season window excluding Week 18. All seven recalculated Week 17 positional ranks agree with the reported rank, but small per-game rounding or counting differences need not imply exact scoring conventions. Overall draft ADP is distinct from positional ADP. The long-run "best" ordering is not validated.

Research hypotheses (not assertions of causality or claims that these winners were predictable):
- Kamara 2017: rookie with limited NFL data. Need pre-draft college and team role evidence with matched rookie controls.
- Conner 2018: possible depth-chart vacancy/contingency. Use only contemporaneously recorded role, contract/availability information, not hindsight.
- Kupp 2021 and Gurley 2017: rebound/upside relative to draft cost; compare earlier efficiency, role, usage, and prior production with similar-priced misses.
- Kyren Williams 2023: coverage problem; extend risk-aware undrafted/late-pick scouting and waiver replay, not silently drop unpriced players.
- McCaffrey 2019 and reported Gibbs 2026: elite-anchor ceiling, not deep sleeper. Distinguish premium pick returns from inexpensive upside.
- Hubbard 2026: prospective-style historical error audit once settled, dated inputs are available; directly examine the alternative players available at the same pick without inferring availability.

Next experimental requirement: freeze a reproducible outcome definition (Week 17 fantasy-season total, weekly 30/40-point frequency, ADP-relative gain, replacement value), then include **all** comparable drafted players and late/undrafted candidates with dated field coverage. Evaluate on held-out seasons and count false positives as well as hits. These selected cases cannot establish an edge or assign weight to a feature.

Runnable local archive check: `python research/fi_draft_case_registry.py --source <existing FI-DRAFT-003 input directory>`. No web fetch, production ranking change or live transaction.
