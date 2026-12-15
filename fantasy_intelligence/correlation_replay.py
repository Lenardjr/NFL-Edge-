"""Historical same-game residual correlation audit, no future-week features."""
import json
from pathlib import Path
import numpy as np
import pandas as pd

def run(root=Path("fi_audit")):
    rows=[]
    for season in range(2022,2027):
        p=pd.read_csv(root/"raw"/(f"replication_{season}.csv" if season<2026 else "players_week_2026.csv"),low_memory=False)
        p=p[p.season_type.eq("REG")&p.week.le(14)&p.position.isin(["QB","RB","WR","TE"])&p.player_id.notna()].sort_values(["player_id","week"])
        for pid,g in p.groupby("player_id"):
            for k in range(3,len(g)):
                h=g.iloc[:k].fantasy_points_ppr.to_numpy();r=g.iloc[k];recent=h[-8:]
                b=np.average(recent,weights=.82**np.arange(len(recent)-1,-1,-1)) if r.position=="QB" else recent.mean() if r.position=="TE" else h.mean()
                rows.append(dict(season=season,week=int(r.week),team=r.team,opp=r.opponent_team,position=r.position,base=b,error=r.fantasy_points_ppr-b))
    z=pd.DataFrame(rows)
    z=z[z.base>=z.position.map({"QB":12,"RB":7,"WR":7,"TE":5})].copy()
    z["game"]=z.apply(lambda r:"-".join(sorted([r.team,r.opp])),axis=1)
    pairs=[]
    for (s,w,game),g in z.groupby(["season","week","game"]):
        for i in range(len(g)):
            for j in range(i+1,len(g)):
                a,b=g.iloc[i],g.iloc[j]
                if a.position>b.position:a,b=b,a
                pairs.append(dict(season=s,week=w,game=game,relation="teammates" if a.team==b.team else "opponents",pair=a.position+"-"+b.position,x=a.error,y=b.error))
    q=pd.DataFrame(pairs)
    results=[]
    for (relation,pair),g in q.groupby(["relation","pair"]):
        years=[]
        for season,h in g.groupby("season"):
            if len(h)>=20:years.append(dict(season=int(season),n=len(h),correlation=float(h.x.corr(h.y))))
        if len(g)>=100:results.append(dict(relation=relation,pair=pair,n=len(g),correlation=float(g.x.corr(g.y)),years=years))
    q.to_csv(root/"normalized/correlation_pairs.csv",index=False)
    report={"experiment":"FI-CORR-001","results":results,"limitations":["overlapping pairs not independent","observed games only","same-game residual association not causation","same-position ordering arbitrary","not yet used in simulations"]}
    (root/"normalized/correlation_report.json").write_text(json.dumps(report,indent=2))
    print("CORRELATION_REPORT",json.dumps(report))
if __name__=="__main__":run()
