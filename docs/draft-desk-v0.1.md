# Draft Desk v0.1 — Historical research prototype

[Verified CI run 50827844978](https://github.com/Lenardjr/NFL-Edge-/actions/runs/50827844978): frozen-board and legal-roster tests passed, Streamlit interaction test passed (mock to round two, filter RBs, select Chase Brown and Chuba Hubbard, record pick, undo), 516 exact pick-choice parity checks across all seats in both configurations and three historical forecast rules. Prior game engine unchanged. Research branch only; not deployed to a production host.

## Open the page

Streamlit multipage navigation: **Draft Desk** in the sidebar on a deployment of this branch. Or from a checkout of `fantasy-intelligence-v2`:

```sh
pip install -r requirements.txt
PYTHONPATH=. streamlit run pages/1_Draft_Desk.py
```

No network feed is required by the standalone draft page. [Page](../pages/1_Draft_Desk.py), [decision core](../draft_desk.py), [frozen board](../data/fi_draft_research/draft-desk-2025.csv).

## Provenance / limits

2025 historical rehearsal, 206 QB/RB/WR/TE, archived preseason ADP and prior-season features with retrospectively reconstructed prior-only predictions. Not an original forecast actually issued in 2025, not current rankings, and not validated on an independent future season. Source: verified FI-DRAFT-005 loader from FI-DRAFT-004 role artifact 17027799441/run 49859236730 and earlier ADP archives 17003184561/49807230055, 17027615967/49856068945 (Fantasy Football Calculator ADP, nflverse stats). Export allowlist excludes all target-year actual and final outcome columns. SHA-256: 5bd7453b6f297b392dfaa9aa28c371af3caa3eb33810c7fe085995a4a55ab63c. [Exporter](../research/export_draft_desk.py). Data receipt checked in page loader. No target-year actual is loaded in the draft decision core.

Two previously modeled PPR formats: 8-team combined WR/TE or 12-team separate TE, 1 QB/2 RB/2 receivers plus modeled separate TE where appropriate, one FLEX, two bench slots, max two QBs; K/DST not modeled, no keeper/auction/superflex. Manual pick log or deterministic mean-ADP mock. Legal candidate filtering, original two-round search window, replacement-level lineup utility and 2% surplus tie preference reproduce market/75-25 blend/history-ridge research rules. Forecast selector and position constraint are user-controlled; position constraint is not an independently validated policy. The role/context forecast, historical workload measurements and ADP dispersion are informational. Missing measures explicitly unknown; no fictional injury, OL, depth chart or other unsupported factor points.

Round-two example (8-team, seat 6, deterministic mock, pick 11, Gibbs already rostered): historical Brown ADP 20.1, market 214.55 and blend 224.66; Hubbard ADP 40.2, market 188.77 and blend 201.98. Under blend, marginal starting-roster utility 48.00 versus 25.32, respectively; Hubbard outside usual two-round search window. Both next-turn hypothetical outcomes use deterministic legal mean-ADP opponents, not probabilities or proof of future availability. The two-pick scenario shows utility after selecting next best eligible candidate, including virtual replacement padding; it does not alter current research score. For each side, the comparison also checks whether the other candidate remains legally available in that deterministic mock. No actual player selection is submitted to ESPN.

Next: test fixed pairwise draft decisions on genuinely independent season(s), evaluate realized starter points and whole roster strategies with comparable timestamp-qualified benchmarks. Add verified preseason workload, coaching/competition/injury context only when coverage and chronology support it; calibrate prediction uncertainty. Develop a true draft-now vs wait strategy and independently evaluate its incremental benefit over existing policy. Do not promote based on historical UI parity or cherry-picked Brown/Hubbard outcomes.
