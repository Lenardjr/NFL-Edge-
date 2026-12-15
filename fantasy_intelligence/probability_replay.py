"""Walk-forward empirical predictive distributions using earlier-season residuals."""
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
                rows.append(dict(season=season,week=int(r.week),player_id=pid,position=r.position,base=b,actual=r.fantasy_points_ppr))
    z=pd.DataFrame(rows)
    z["error"]=z.actual-z.base
    z["band"]=pd.cut(z.base,[-np.inf,5,10,15,20,np.inf],labels=False)
    out=[]
    for r in z[z.season.ge(2023)].itertuples():
        h=z[(z.season<r.season)&z.position.eq(r.position)]
        local=h[h.band.eq(r.band)]
        for model,e in [("P0",h.error.to_numpy()),("P1",(local if len(local)>=100 else h).error.to_numpy())]:
            if len(e)<100: continue
            draws=r.base+e
            q=np.quantile(draws,[.1,.5,.9])
            out.append(dict(season=r.season,week=r.week,player_id=r.player_id,position=r.position,model=model,actual=r.actual,base=r.base,p10=q[0],p50=q[1],p90=q[2],**{f"prob{t}":float(np.mean(draws>=t)) for t in [10,15,20,25]}))
    a=pd.DataFrame(out);results=[];cal=[]
    for (pos,model),g in a.groupby(["position","model"]):
        brier=[]
        for t in [10,15,20,25]:
            prob=g[f"prob{t}"];hit=g.actual.ge(t)
            brier.append(float(((prob-hit)**2).mean()))
            for _,v in g.assign(prob=prob,hit=hit,bin=pd.cut(prob,np.linspace(0,1,11),include_lowest=True)).groupby("bin",observed=True):
                cal.append(dict(position=pos,model=model,threshold=t,n=len(v),predicted=float(v.prob.mean()),observed=float(v.hit.mean())))
        results.append(dict(position=pos,model=model,n=len(g),coverage=float(((g.actual>=g.p10)&(g.actual<=g.p90)).mean()),width=float((g.p90-g.p10).mean()),median_mae=float((g.p50-g.actual).abs().mean()),brier=float(np.mean(brier))))
    a.to_csv(root/"normalized/probability_predictions.csv",index=False)
    report={"experiment":"FI-PROB-001","results":results,"calibration":cal,"limitations":["earlier seasons only calibration","observed games conditional distribution","no injury or availability probability","retrospective","baseline projections only"]}
    (root/"normalized/probability_report.json").write_text(json.dumps(report,indent=2))
    print("PROBABILITY_REPORT",json.dumps({"results":results,"calibration_groups":len(cal),"groups_n100":sum(x["n"]>=100 for x in cal),"groups_n100_within_5pp":sum(x["n"]>=100 and abs(x["predicted"]-x["observed"])<=.05 for x in cal)}))
if __name__=="__main__": run()
