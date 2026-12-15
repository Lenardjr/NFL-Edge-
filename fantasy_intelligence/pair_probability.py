"""Evaluate probability of outscoring a competing starter, with historical empirical errors."""
import json
from pathlib import Path
import numpy as np
import pandas as pd

def run(root=Path("fi_audit")):
    p=pd.read_csv(root/"normalized/probability_predictions.csv")
    p=p[p.model.eq("P1")]
    rng=np.random.default_rng(2027)
    results=[]
    for season in range(2024,2027):
        for pos in ["QB","RB","WR","TE"]:
            h=p[(p.season<season)&p.position.eq(pos)].copy()
            h["error"]=h.actual-h.base
            edges=[-np.inf,5,10,15,20,np.inf]
            h["band"]=pd.cut(h.base,edges,labels=False)
            pools={i:h[h.band.eq(i)].error.to_numpy() for i in range(5)}
            allerr=h.error.to_numpy()
            if len(allerr)<100: continue
            records=[]
            for _,g in p[(p.season.eq(season))&p.position.eq(pos)].groupby("week"):
                b=g.base.to_numpy();a=g.actual.to_numpy()
                bands=np.searchsorted(edges[1:-1],b,side="left")
                draws=np.array([v+rng.choice(pools[k] if len(pools[k])>=100 else allerr,2048) for v,k in zip(b,bands)])
                i,j=np.triu_indices(len(g),1)
                floor={"QB":12,"RB":7,"WR":7,"TE":5}[pos]
                keep=(b[i]>=floor)&(b[j]>=floor)&(abs(b[i]-b[j])<=5)&(a[i]!=a[j])
                for x,y in zip(i[keep],j[keep]):
                    d=draws[x]-draws[y]
                    prob=float(np.mean(d>0)+.5*np.mean(d==0))
                    hit=float(a[x]>a[y])
                    records.append((prob,hit,b[x]-b[y],abs(a[x]-a[y])))
            z=np.array(records)
            if not len(z): continue
            prob,hit,diff,gap=z.T
            score=np.where(prob==.5,.5,( (prob>.5)==hit).astype(float))
            base=np.where(diff==0,.5,((diff>0)==hit).astype(float))
            results.append(dict(season=season,position=pos,n=len(z),brier=float(np.mean((prob-hit)**2)),accuracy=float(score.mean()),baseline_accuracy=float(base.mean()),regret=float(np.mean((1-score)*gap)),baseline_regret=float(np.mean((1-base)*gap))))
    report={"experiment":"FI-PAIR-001","results":results,"limitations":["independent empirical draws omit shared game correlations","observed performances only","synthetic same-position pairs","2023 onward residual history","not team win probabilities"]}
    (root/"normalized/pair_probability_report.json").write_text(json.dumps(report,indent=2))
    print("PAIR_PROBABILITY_REPORT",json.dumps(report))
if __name__=="__main__": run()
