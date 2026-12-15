"""Walk-forward opportunity challengers on matched observed-player cohort."""
import json
from pathlib import Path
import numpy as np
import pandas as pd

def run(root=Path("fi_audit")):
    d=pd.read_parquet(root/"normalized/players.parquet").sort_values(["season","week"])
    fields=["attempts","carries","targets","receptions","passing_yards","rushing_yards","receiving_yards","passing_tds","rushing_tds","receiving_tds"]
    rows=[]
    for pid,g in d.groupby("player_id"):
        h=[]
        for r in g.itertuples():
            if len(h)>=3:
                a=np.array(h,dtype=float)
                recent=a[-3:]
                # Fixed features use only previous recorded performances.
                rows.append({"player_id":pid,"week":int(r.week),"position":r.position,"actual":float(r.fantasy_points_ppr),
                    **{f"avg_{f}":float(a[:,i].mean()) for i,f in enumerate(fields)},
                    **{f"recent_{f}":float(recent[:,i].mean()) for i,f in enumerate(fields)}})
            h.append([getattr(r,f) for f in fields])
    f=pd.DataFrame(rows)
    p=pd.read_csv(root/"normalized/baseline_predictions.csv")
    z=p.merge(f.drop(columns="actual"),on=["player_id","week","position"],validate="one_to_one")
    if len(z)!=len(p): raise ValueError("Unmatched feature rows")
    out=[]
    # Fit expanding-window ridge on prior forecast rows only; fixed penalty.
    for pos,g in z.groupby("position"):
        for w in sorted(g.week.unique()):
            train=g[g.week<w]; test=g[g.week==w]
            if len(train)<30: continue
            for name,cols in [("O1",["B1"]+["avg_"+f for f in fields[:4]]),("O2",["B1"]+[prefix+f for prefix in ["avg_","recent_"] for f in fields[:4]])]:
                x=train[cols].to_numpy(float); t=test[cols].to_numpy(float)
                if not np.isfinite(x).all() or not np.isfinite(t).all(): raise ValueError("Missing opportunity inputs")
                mu=x.mean(axis=0); sd=x.std(axis=0); sd[sd==0]=1
                x=(x-mu)/sd; t=(t-mu)/sd
                y=train.actual.to_numpy(float); center=y.mean()
                beta=np.linalg.solve(x.T@x+20*np.eye(x.shape[1]),x.T@(y-center))
                pred=t@beta+center
                for row,value in zip(test.itertuples(),pred):
                    out.append(dict(position=pos,week=int(w),player_id=row.player_id,model=name,actual=row.actual,pred=float(value),B1=row.B1,B4=row.B4,B5=row.B5))
    q=pd.DataFrame(out)
    q.to_csv(root/"normalized/opportunity_predictions.csv",index=False)
    results=[]
    for (pos,m),g in q.groupby(["position","model"]):
        b={"QB":"B4","RB":"B1","WR":"B1","TE":"B5"}[pos]
        results.append(dict(position=pos,model=m,n=len(g),weeks=sorted(g.week.unique().tolist()),mae=float((g.pred-g.actual).abs().mean()),baseline=b,baseline_mae=float((g[b]-g.actual).abs().mean())))
    report={"experiment":"FI-OPP-001","results":results,"limitations":["observed outcomes only","same-season history","retrospective","no injury or snap data","baseline selected on full 2026 sample"]}
    (root/"normalized/opportunity_report.json").write_text(json.dumps(report,indent=2))
    print("OPPORTUNITY_REPORT",json.dumps(report))
if __name__=="__main__":
    run()
