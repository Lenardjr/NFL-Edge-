"""Expanding-week defensive matchup challenger, matched observed player outcomes."""
import json
from pathlib import Path
import numpy as np
import pandas as pd

def run(root=Path("fi_audit")):
    p=pd.read_parquet(root/"normalized/players.parquet").sort_values(["week","player_id"])
    p=p[p.week.le(14)].copy()
    p["y"]=p.fantasy_points_ppr
    if p.y.isna().any(): raise ValueError("Missing outcomes")
    totals=p.groupby(["week","opponent_team","position"],as_index=False).y.sum()
    rows=[]
    for week in range(4,15):
        past=p[p.week.lt(week)]
        defense=totals[totals.week.lt(week)]
        for r in p[p.week.eq(week)].itertuples():
            h=past[past.player_id.eq(r.player_id)].y.to_numpy()
            if len(h)<3: continue
            league=defense[defense.position.eq(r.position)].y
            opp=defense[defense.position.eq(r.position)&defense.opponent_team.eq(r.opponent_team)].y
            if len(opp)<3 or league.mean()<=0: continue
            recent=h[-8:]
            baseline=np.average(recent,weights=.82**np.arange(len(recent)-1,-1,-1)) if r.position=="QB" else h[-8:].mean() if r.position=="TE" else h.mean()
            # Shrink opponent estimate toward league mean with five pseudo-games.
            ratio=(opp.sum()+5*league.mean())/((len(opp)+5)*league.mean())
            rows.append(dict(week=week,player_id=r.player_id,position=r.position,actual=r.y,baseline=baseline,ratio=ratio,M1=baseline*ratio,M2=baseline*(1+.5*(ratio-1))))
    z=pd.DataFrame(rows)
    if z.empty: raise ValueError("No matched outcomes")
    results=[]
    for pos,g in z.groupby("position"):
        for model in ["baseline","M1","M2"]:
            e=g[model]-g.actual
            results.append(dict(position=pos,model=model,n=len(g),mae=float(e.abs().mean()),rmse=float(np.sqrt((e**2).mean())),bias=float(e.mean())))
    z.to_csv(root/"normalized/matchup_predictions.csv",index=False)
    report={"experiment":"FI-MATCH-001","results":results,"weeks":sorted(z.week.unique().tolist()),"limitations":["observed outcomes only","raw positional points allowed confounded by opponent quality and pace","same-season retrospective","no timestamp certification","no tuning on future weeks"]}
    (root/"normalized/matchup_report.json").write_text(json.dumps(report,indent=2))
    print("MATCHUP_REPORT",json.dumps(report))
if __name__=="__main__": run()
