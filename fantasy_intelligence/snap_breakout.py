"""Retrospective snap share breakout study, matched candidate cohort."""
import json
from pathlib import Path
import pandas as pd

def run(root=Path("fi_audit")):
    p=pd.read_parquet(root/"normalized/player_snap_join.parquet").sort_values(["player_id","week"])
    if p.offense_pct.isna().any() or not p.offense_pct.between(0,1).all():
        raise ValueError("Invalid or missing snap shares")
    p["recent_snap"]=p.groupby("player_id").offense_pct.transform(lambda x:x.shift(1).rolling(2,min_periods=2).mean())
    p["older_snap"]=p.groupby("player_id").offense_pct.transform(lambda x:x.shift(3).expanding(min_periods=2).mean())
    p["snap_growth"]=p.recent_snap-p.older_snap
    b=pd.read_csv(root/"normalized/breakout_candidates.csv")
    z=b.merge(p[["player_id","week","recent_snap","older_snap","snap_growth"]],on=["player_id","week"],validate="one_to_one")
    if len(z)!=len(b) or z.recent_snap.isna().any() or z.older_snap.isna().any():
        raise ValueError("Incomplete matched candidate history")
    results=[]
    for pos,g in z.groupby("position"):
        for minimum in [.4,.6,.8]:
            for growth in [None,.1,.2]:
                q=g[g.recent_snap>=minimum]
                if growth is not None: q=q[q.snap_growth>=growth]
                results.append(dict(position=pos,minimum_snap=minimum,growth=growth,n=len(q),hits=int(q.breakout.sum()),rate=float(q.breakout.mean()) if len(q) else None,base_rate=float(g.breakout.mean())))
        minimum=12 if pos=="RB" else 5
        control=g[g.recent_opportunity>=minimum]
        for snap in [.4,.6,.8]:
            q=control[control.recent_snap>=snap]
            results.append(dict(position=pos,minimum_opportunity=minimum,minimum_snap=snap,n=len(q),hits=int(q.breakout.sum()),rate=float(q.breakout.mean()) if len(q) else None,base_rate=float(control.breakout.mean()) if len(control) else None))
    z.to_csv(root/"normalized/snap_breakout_candidates.csv",index=False)
    report={"experiment":"FI-SNAP-001","results":results,"limitations":["observed player-game cohort only","exploratory overlapping thresholds","not league free agents","historical snap publication timestamps not certified"]}
    (root/"normalized/snap_breakout_report.json").write_text(json.dumps(report,indent=2))
    print("SNAP_BREAKOUT_REPORT",json.dumps(report))
if __name__=="__main__":
    run()
