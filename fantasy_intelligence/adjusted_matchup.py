"""Opponent-quality adjusted defensive residuals, strict earlier-week replay."""
import json
from pathlib import Path
import numpy as np
import pandas as pd

def run(root=Path("fi_audit")):
    p=pd.read_parquet(root/"normalized/players.parquet").sort_values(["player_id","week"])
    p=p[p.week.le(14)].copy()
    p["expected"]=p.groupby("player_id").fantasy_points_ppr.transform(lambda x:x.shift().expanding(min_periods=3).mean())
    p["residual"]=p.fantasy_points_ppr-p.expected
    b=pd.read_csv(root/"normalized/matchup_predictions.csv")
    b=b.merge(p[["player_id","week","opponent_team"]],on=["player_id","week"],validate="one_to_one")
    rows=[]
    for r in b.itertuples():
        h=p[(p.week<r.week)&p.position.eq(r.position)&p.opponent_team.eq(r.opponent_team)&p.residual.notna()]
        # Equal weight to each prior game, with five zero-residual pseudo-games.
        games=h.groupby("week").residual.mean()
        adj=games.sum()/(len(games)+5)
        rows.append(dict(position=r.position,week=r.week,player_id=r.player_id,actual=r.actual,baseline=r.baseline,M1=r.M1,M2=r.M2,R1=r.baseline+adj,R2=r.baseline+.5*adj,history_games=len(games)))
    z=pd.DataFrame(rows)
    results=[]
    for pos,g in z.groupby("position"):
        for model in ["baseline","M1","M2","R1","R2"]:
            e=g[model]-g.actual
            results.append(dict(position=pos,model=model,n=len(g),mae=float(e.abs().mean()),rmse=float(np.sqrt((e**2).mean()))))
    decisions=[]
    for pos,g in z.groupby("position"):
        for model in ["baseline","M1","M2","R1","R2"]:
            wins=0.;regret=0.;n=0
            for _,w in g.groupby("week"):
                a=w.actual.to_numpy();v=w[model].to_numpy();base=w.baseline.to_numpy()
                i,j=np.triu_indices(len(w),1)
                keep=(np.abs(base[i]-base[j])<=5)&(base[i]>={"QB":12,"RB":7,"WR":7,"TE":5}[pos])&(base[j]>={"QB":12,"RB":7,"WR":7,"TE":5}[pos])&(a[i]!=a[j])
                i,j=i[keep],j[keep]
                diff=v[i]-v[j]; actual=a[i]-a[j]
                score=np.where(diff==0,.5,(diff*actual>0).astype(float))
                wins+=score.sum();regret+=((1-score)*np.abs(actual)).sum();n+=len(i)
            decisions.append(dict(position=pos,model=model,n=n,accuracy=wins/n if n else None,regret=regret/n if n else None))
    report={"experiment":"FI-MATCH-002","results":results,"decisions":decisions,"limitations":["observed outcomes only","overlapping synthetic decisions","residual adjustment is a proxy for opponent quality not a causal effect","retrospective"]}
    (root/"normalized/adjusted_matchup_report.json").write_text(json.dumps(report,indent=2))
    print("ADJUSTED_MATCHUP_REPORT",json.dumps(report))
if __name__=="__main__": run()
