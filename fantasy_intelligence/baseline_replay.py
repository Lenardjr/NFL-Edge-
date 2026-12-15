"""Retrospective matched-sample baseline experiment; not prospective certification."""
import argparse
import json
from pathlib import Path
import numpy as np
import pandas as pd

def run(root):
    d = pd.read_parquet(root / "normalized/players.parquet")
    d = d.sort_values(["season","week"])
    rows = []
    for pid,g in d.groupby("player_id"):
        history = []
        for r in g.itertuples():
            y = float(r.fantasy_points_ppr)
            if len(history)>=3 and r.week<=14:
                h=np.array(history,dtype=float)
                recent=h[-8:]
                rows.append(dict(player_id=pid,week=int(r.week),position=r.position,actual=y,
                    B0=h[-1],B1=h.mean(),B2=h[-3:].mean(),B3=h[-5:].mean(),
                    B4=np.average(recent,weights=.82**np.arange(len(recent)-1,-1,-1)),B5=recent.mean()))
            history.append(y)
    p=pd.DataFrame(rows)
    p.to_csv(root / "normalized/baseline_predictions.csv",index=False)
    results=[]
    for pos,g in p.groupby("position"):
        for model in ["B0","B1","B2","B3","B4","B5"]:
            e=g[model]-g.actual
            results.append(dict(position=pos,model=model,n=len(g),mae=float(e.abs().mean()),
                rmse=float(np.sqrt((e**2).mean())),bias=float(e.mean()),correlation=float(g[model].corr(g.actual))))
    report={"experiment":"FI-BASE-001","target":"published PPR","scope":"2026 same-season prior recorded performances, minimum three, matched observed outcomes","limitations":["actual-row cohort excludes absent players and cold starts","no prior-season history","not exact legacy production reproduction","retrospective not prospective"],"weeks":sorted(p.week.unique().tolist()),"results":results}
    (root / "normalized/baseline_report.json").write_text(json.dumps(report,indent=2))
    print("BASELINE_REPORT",json.dumps(report))
if __name__=="__main__":
    a=argparse.ArgumentParser()
    a.add_argument("--root",type=Path,default=Path("fi_audit"))
    run(a.parse_args().root)
