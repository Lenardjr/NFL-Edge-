"""Decision replay on matched observed players; synthetic choices, not league rosters."""
import json
from pathlib import Path
import numpy as np
import pandas as pd
from itertools import combinations

def run(root=Path("fi_audit")):
    p=pd.read_csv(root/"normalized/baseline_predictions.csv")
    models=["B0","B1","B2","B3","B4","B5"]
    # Candidate eligibility and closeness use only prior-score baseline.
    # Fixed rules, exploratory; no actual outcome used for pair selection.
    thresholds={"QB":12,"RB":7,"WR":7,"TE":5}
    results=[]
    for pos,group in p.groupby("position"):
        pairs=[]
        for week,g in group.groupby("week"):
            g=g[g.B1>=thresholds[pos]]
            for a,b in combinations(g.itertuples(index=False),2):
                if abs(a.B1-b.B1)<=5:
                    pairs.append((a,b))
        for m in models:
            wins=[]; regrets=[]; gains=[]; ties=0
            for a,b in pairs:
                if abs(a.actual-b.actual)<1e-9: continue
                x,y=getattr(a,m),getattr(b,m)
                if abs(x-y)<1e-9:
                    ties+=1
                    wins.append(.5)
                    chosen=(a.actual+b.actual)/2
                else:
                    chosen=a.actual if x>y else b.actual
                    wins.append(float(chosen==max(a.actual,b.actual)))
                regrets.append(max(a.actual,b.actual)-chosen)
                gains.append(2*chosen-a.actual-b.actual)
            results.append({"position":pos,"model":m,"pairs":len(wins),"prediction_ties":ties,
              "accuracy":float(np.mean(wins)) if wins else None,
              "mean_regret":float(np.mean(regrets)) if wins else None,
              "mean_advantage":float(np.mean(gains)) if wins else None})
    report={"experiment":"FI-DEC-001","scope":"synthetic same-position observed-player pairs within 5 prior-average points; minimum prior average by position","thresholds":thresholds,"limitations":["actual-row selection excludes absences","pairs overlap and are not independent","not actual roster or waiver availability","thresholds exploratory and not validated"],"results":results}
    (root/"normalized/decision_report.json").write_text(json.dumps(report,indent=2))
    print("DECISION_REPORT",json.dumps(report))
if __name__=="__main__":
    run()
