"""Exploratory breakout signals using strictly prior recorded games."""
import json
from pathlib import Path
import pandas as pd
import numpy as np

def run(root=Path("fi_audit")):
    d=pd.read_parquet(root/"normalized/players.parquet").sort_values(["season","week"])
    rows=[]
    for pid,g in d.groupby("player_id"):
        h=[]
        for r in g.itertuples():
            pos=r.position
            if len(h)>=4 and pos in ["RB","WR","TE"]:
                old=h[:-2]; recent=h[-2:]
                avg=np.mean([x[0] for x in h])
                prev=np.mean([x[1] for x in old]); now=np.mean([x[1] for x in recent])
                if avg<12 and prev>=1:
                    rows.append(dict(player_id=pid,week=int(r.week),position=pos,prior_ppr=avg,prior_opportunity=prev,recent_opportunity=now,ratio=now/prev,actual=float(r.fantasy_points_ppr),breakout=float(r.fantasy_points_ppr)>=15))
            h.append((float(r.fantasy_points_ppr),float(r.carries+r.targets if pos=="RB" else r.targets)))
    p=pd.DataFrame(rows)
    p.to_csv(root/"normalized/breakout_candidates.csv",index=False)
    results=[]
    for pos,g in p.groupby("position"):
        for threshold in [1.0,1.25,1.5,2.0]:
            q=g[g.ratio>=threshold]
            results.append(dict(position=pos,threshold=threshold,n=len(q),hits=int(q.breakout.sum()),hit_rate=float(q.breakout.mean()) if len(q) else None,base_rate=float(g.breakout.mean()),mean_points=float(q.actual.mean()) if len(q) else None,recall=float(q.breakout.sum()/g.breakout.sum()) if g.breakout.sum() else None))
    report={"experiment":"FI-WAIVER-001","definition":"15+ PPR next recorded game, prior average below 12, at least four prior recorded games; opportunity is carries plus targets for RB and targets for WR/TE","results":results,"limitations":["observed outcomes only","not actual free agent availability","thresholds exploratory","no independent validation","prior games not necessarily consecutive weeks"]}
    (root/"normalized/breakout_report.json").write_text(json.dumps(report,indent=2))
    print("BREAKOUT_REPORT",json.dumps(report))
if __name__=="__main__":
    run()
