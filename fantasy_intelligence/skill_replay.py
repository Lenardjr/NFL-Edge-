"""Five-season RB/WR/TE component forecasts, matched decision replay."""
import json
from pathlib import Path
import numpy as np
import pandas as pd

def run(root=Path("fi_audit")):
    results=[]
    cols=["carries","rushing_yards","rushing_tds","targets","receptions","receiving_yards","receiving_tds","fumbles_lost_total"]
    for season in range(2022,2027):
        p=pd.read_csv(root/"raw"/(f"replication_{season}.csv" if season<2026 else "players_week_2026.csv"),low_memory=False)
        p=p[p.season_type.eq("REG")&p.week.le(14)&p.position.isin(["RB","WR","TE"])&p.player_id.notna()].sort_values(["player_id","week"])
        if p[cols+["fantasy_points_ppr"]].isna().any().any(): raise ValueError("Missing skill components")
        rows=[]
        for pid,g in p.groupby("player_id"):
            for k in range(3,len(g)):
                h=g.iloc[:k];r=g.iloc[k];pos=r.position
                recent=h.tail(8); w=.82**np.arange(len(recent)-1,-1,-1)
                base=h.fantasy_points_ppr.mean() if pos!="TE" else recent.fantasy_points_ppr.mean()
                c=np.average(recent.carries,weights=w);t=np.average(recent.targets,weights=w)
                ca=h.carries.sum();ta=h.targets.sum()
                yp=(h.rushing_yards.sum()+30*4)/(ca+30)
                rt=(h.rushing_tds.sum()+30*.03)/(ca+30)
                catch=(h.receptions.sum()+30*({"RB":.75,"WR":.65,"TE":.70}[pos]))/(ta+30)
                yr=(h.receiving_yards.sum()+30*({"RB":5.5,"WR":8,"TE":7}[pos]))/(ta+30)
                td=(h.receiving_tds.sum()+30*.045)/(ta+30)
                comp=c*(yp/10+6*rt)+t*(catch+yr/10+6*td)-2*h.fumbles_lost_total.mean()
                rows.append(dict(week=int(r.week),position=pos,actual=r.fantasy_points_ppr,B=base,S1=comp,S2=(base+comp)/2))
        z=pd.DataFrame(rows)
        for pos,g in z.groupby("position"):
            for model in ["B","S1","S2"]:
                e=g[model]-g.actual; wins=0.;regret=0.;n=0
                for _,q in g.groupby("week"):
                    a=q.actual.to_numpy();b=q.B.to_numpy();v=q[model].to_numpy()
                    i,j=np.triu_indices(len(q),1);floor=5 if pos=="TE" else 7
                    keep=(b[i]>=floor)&(b[j]>=floor)&(np.abs(b[i]-b[j])<=5)&(a[i]!=a[j])
                    i,j=i[keep],j[keep];diff=v[i]-v[j];act=a[i]-a[j]
                    score=np.where(diff==0,.5,(diff*act>0).astype(float))
                    wins+=score.sum();regret+=((1-score)*np.abs(act)).sum();n+=len(i)
                results.append(dict(season=season,position=pos,model=model,n=len(g),mae=float(e.abs().mean()),pairs=n,accuracy=wins/n if n else None,regret=regret/n if n else None))
    report={"experiment":"FI-SKILL-001","results":results,"limitations":["fixed heuristic priors","omits passing and two-point scoring","observed games only","retrospective"]}
    (root/"normalized/skill_report.json").write_text(json.dumps(report,indent=2))
    print("SKILL_REPORT",json.dumps(report))
if __name__=="__main__": run()
