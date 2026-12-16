"""FI-DRAFT-001A: audit value selection on an outcome-independent cohort.

Run against the existing FI-DRAFT-001 artifact, not another source download.
No prospective historical claims: this is a retrospective replay.
"""
import json
from pathlib import Path
import numpy as np
import pandas as pd
from fi_draft_baseline import market_value, HISTORY_WEIGHT, clean

ROOT=Path("fi_draft_research")

def main():
    z=pd.read_csv(ROOT/"joined_adp_outcomes.csv")
    source=json.loads((ROOT/"summary.json").read_text())
    result=[]
    for y in (2023,2024,2025):
        train=z[z.season.lt(y)&z.actual.notna()]
        # Do not condition selection on a scored target season.
        pool=z[z.season.eq(y)&z.pid.notna()&z.previous_points.notna()].copy()
        assert train.season.max()<y
        pool["market"]=[market_value(train,p,r) for p,r in zip(pool.position,pool.position_rank)]
        pool["surplus"]=HISTORY_WEIGHT*(pool.previous_points-pool.market)
        pool=pool.sort_values(["surplus","adp","pid"],ascending=[False,True,True])
        pool["realized"]=pool.actual-pool.market
        for label,g in [("all_prior_available",pool),("top10",pool.head(10)),("bottom10",pool.tail(10))]:
            resolved=g.realized.notna()
            result.append(dict(season=y,cohort=label,selected=len(g),resolved=int(resolved.sum()),
                unresolved=int((~resolved).sum()),positive_realized=int(g.realized.gt(0).sum()),
                mean_realized_value=float(g.realized.mean()),mean_projected_value=float(g.surplus.mean())))
        # Sensitivity: all selected in the top/bottom 10 before outcome inspection.
        print("DRAFT_SELECTION",json.dumps(clean(result[-3:])),flush=True)
    out=clean(dict(experiment="FI-DRAFT-001A",source_experiment=source["experiment"],source_run=49807230055,
        selection_rule="Top/bottom ten predicted surplus among identity-matched players with prior-season points, including missing target outcomes.",
        cohorts=result,limitations=["Unknown target outcomes remain unresolved, not zero.","Prior production is unavailable for rookies or players without recorded prior stats.","Retrospective archive replay only; no independent prospective validation."]))
    (ROOT/"selection_summary.json").write_text(json.dumps(out,indent=2,allow_nan=False))

if __name__=="__main__":main()
