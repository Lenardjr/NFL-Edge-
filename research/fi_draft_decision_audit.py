"""FI-DRAFT-005A: identical resolved scenarios for all five draft policies."""
import json
from pathlib import Path
import numpy as np
import pandas as pd
from fi_draft_baseline import clean
from fi_draft_decisions import STRATEGIES

ROOT=Path("fi_draft_decisions")
KEY=["season","format","seat","rep"]

def main():
    summary=json.loads((ROOT/"summary.json").read_text())
    archived=json.loads(Path("data/fi_draft_research/decisions-run-49861829163-1.json").read_text())
    if summary!=archived or summary["experiment"]!="FI-DRAFT-005":raise ValueError("Wrong artifact")
    z=pd.read_csv(ROOT/"draft_lineups.csv")
    p=pd.read_csv(ROOT/"draft_picks.csv")
    if len(z)!=summary["total_focal_drafts"] or z.duplicated(KEY+["strategy"]).any():raise ValueError("Draft row ambiguity")
    actual=z.pivot(index=KEY,columns="strategy",values="actual")
    if set(actual)!=set(STRATEGIES) or len(actual)!=summary["paired_scenarios"]:raise ValueError("Missing policy")
    for r in summary["comparisons"]:
        if r["span"]!="all":continue
        h=actual.xs(r["format"],level="format")
        d=(h[r["strategy"]]-h.adp).dropna()
        if len(d)!=r["paired"] or not np.isclose(d.mean(),r["mean_edge"],atol=1e-8):raise ValueError("Pair replay mismatch")
    common=actual.dropna()
    comparisons=[]
    for fmt,g in actual.groupby(level="format"):
        h=common.xs(fmt,level="format")
        for span,q in [("all",h),("recent_2023_25",h[h.index.get_level_values("season")>=2023]),*[(str(y),a) for y,a in h.groupby(level="season")]]:
            for strategy in STRATEGIES[1:]:
                d=q[strategy]-q.adp
                by_year=d.groupby(level="season").mean()
                comparisons.append(dict(format=fmt,span=span,strategy=strategy,n=len(d),
                    attempts=len(g) if span=="all" else int((g.index.get_level_values("season")>=2023).sum()) if span=="recent_2023_25" else int((g.index.get_level_values("season")==int(span)).sum()),
                    mean_edge=float(d.mean()),median_edge=float(d.median()),higher_score_rate=float(d.gt(1e-8).mean()),
                    tie_rate=float(d.abs().le(1e-8).mean()),equal_year_mean=float(by_year.mean()),
                    positive_years=int(by_year.gt(0).sum()),years=len(by_year)))
    if p.duplicated(KEY+["round","strategy"]).any():raise ValueError("Duplicate picks")
    wide=p.pivot(index=KEY+["round"],columns="strategy",values="realized_vor").dropna()
    rounds=[]
    for fmt,g in wide.groupby(level="format"):
        r=g.index.get_level_values("round")
        for band,q in [("1-3",g[r<=3]),("4-6",g[(r>=4)&(r<=6)]),("7+",g[r>=7])]:
            for strategy in STRATEGIES[1:]:
                d=q[strategy]-q.adp
                rounds.append(dict(format=fmt,band=band,strategy=strategy,n=len(d),mean_vor_edge=float(d.mean()),positive=float(d.gt(1e-8).mean())))
    out=clean(dict(experiment="FI-DRAFT-005A",status="COMMON_COMPLETE_CASE_SENSITIVITY",
        source_run=49861829163,paired_reproduced=True,scenarios=len(actual),resolved_all=len(common),
        comparisons=comparisons,round_comparisons=rounds,
        limitations=["Complete cases can select nonrepresentative seasons or players; unresolved outcomes remain unknown.",
           "Each simulated season shares actual player results across seats and random boards. Equal-year mean is descriptive; no independent trials.",
           "Static preseason-selected starter season totals, not weekly matchup outcomes."]))
    (ROOT/"common_summary.json").write_text(json.dumps(out,indent=2,allow_nan=False))
    print("COMMON_RESULTS",json.dumps([r for r in out["comparisons"] if r["span"]=="all"]),flush=True)

if __name__=="__main__":main()
