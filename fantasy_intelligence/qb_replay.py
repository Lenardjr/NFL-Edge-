"""QB component projection versus direct fantasy scoring, five-season replay."""
import json
from pathlib import Path
import numpy as np
import pandas as pd

def run(root=Path("fi_audit")):
    results=[]
    cols=["attempts","passing_yards","passing_tds","passing_interceptions","carries","rushing_yards","rushing_tds","fumbles_lost_total"]
    for season in range(2022,2027):
        p=pd.read_csv(root/"raw"/(f"replication_{season}.csv" if season<2026 else "players_week_2026.csv"),low_memory=False)
        p=p[p.season_type.eq("REG")&p.week.le(14)&p.position.eq("QB")&p.player_id.notna()].sort_values(["player_id","week"])
        if p[cols+["fantasy_points_ppr"]].isna().any().any(): raise ValueError("Missing QB components")
        rows=[]
        for pid,g in p.groupby("player_id"):
            for k in range(3,len(g)):
                h=g.iloc[:k]; r=g.iloc[k]; recent=h.tail(8)
                w=.82**np.arange(len(recent)-1,-1,-1)
                base=np.average(recent.fantasy_points_ppr,weights=w)
                # Estimate volume and efficiency separately, shrink rates toward fixed priors.
                a=np.average(recent.attempts,weights=w); c=np.average(recent.carries,weights=w)
                at=h.attempts.sum(); ca=h.carries.sum()
                yp=(h.passing_yards.sum()+100*7)/(at+100)
                td=(h.passing_tds.sum()+100*.045)/(at+100)
                it=(h.passing_interceptions.sum()+100*.025)/(at+100)
                yr=(h.rushing_yards.sum()+20*4)/(ca+20)
                rt=(h.rushing_tds.sum()+20*.035)/(ca+20)
                component=a*(yp/25+4*td-2*it)+c*(yr/10+6*rt)-2*h.fumbles_lost_total.mean()
                rows.append(dict(week=int(r.week),player_id=pid,actual=r.fantasy_points_ppr,B=base,Q1=component,Q2=(base+component)/2))
        z=pd.DataFrame(rows)
        for model in ["B","Q1","Q2"]:
            e=z[model]-z.actual
            wins=0.; regret=0.; n=0
            for _,g in z.groupby("week"):
                a=g.actual.to_numpy(); b=g.B.to_numpy(); v=g[model].to_numpy()
                i,j=np.triu_indices(len(g),1)
                keep=(b[i]>=12)&(b[j]>=12)&(np.abs(b[i]-b[j])<=5)&(a[i]!=a[j])
                i,j=i[keep],j[keep]; diff=v[i]-v[j]; act=a[i]-a[j]
                score=np.where(diff==0,.5,(diff*act>0).astype(float))
                wins+=score.sum();regret+=((1-score)*np.abs(act)).sum();n+=len(i)
            results.append(dict(season=season,model=model,n=len(z),mae=float(e.abs().mean()),pairs=n,accuracy=wins/n if n else None,regret=regret/n if n else None))
    report={"experiment":"FI-QB-001","results":results,"limitations":["fixed heuristic priors","component scoring omits receiving and two-point plays","observed games only","published PPR target","retrospective"]}
    (root/"normalized/qb_report.json").write_text(json.dumps(report,indent=2))
    print("QB_REPORT",json.dumps(report))
if __name__=="__main__": run()
