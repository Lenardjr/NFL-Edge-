"""Synthetic weekly roster replay: compare mean-based and win-probability choices."""
import json
from pathlib import Path
import numpy as np
import pandas as pd

def run(root=Path("fi_audit")):
    p=pd.read_csv(root/"normalized/probability_predictions.csv")
    p=p[p.model.eq("P1")].copy()
    p["error"]=p.actual-p.base
    p["band"]=pd.cut(p.base,[-np.inf,5,10,15,20,np.inf],labels=False)
    rng=np.random.default_rng(2027)
    results=[]
    for season in range(2024,2027):
        hist=p[p.season.lt(season)]
        pools={(pos,k):g.error.to_numpy() for (pos,k),g in hist.groupby(["position","band"])}
        fallback={pos:g.error.to_numpy() for pos,g in hist.groupby("position")}
        records=[]
        for week,g in p[p.season.eq(season)].groupby("week"):
            g=g.reset_index(drop=True)
            draws=[]
            for r in g.itertuples():
                e=pools.get((r.position,r.band),np.array([]))
                if len(e)<100:e=fallback[r.position]
                draws.append(r.base+rng.choice(e,2048))
            draws=np.array(draws);actual=g.actual.to_numpy();base=g.base.to_numpy()
            # Synthetic roster slots: QB, 2 RB, 2 WR/TE, 1 RB/WR/TE flex.
            groups={pos:g.index[g.position.eq(pos)&g.base.ge(floor)].to_numpy() for pos,floor in [("QB",12),("RB",7),("WR",7),("TE",5)]}
            rec=np.concatenate([groups["WR"],groups["TE"]]);flex=np.concatenate([groups["RB"],rec])
            for _ in range(150):
                if len(groups["QB"])<2 or len(groups["RB"])<4 or len(rec)<4:continue
                q=rng.choice(groups["QB"],2,replace=False)
                rb=rng.choice(groups["RB"],4,replace=False)
                wr=rng.choice(rec,4,replace=False)
                f=np.setdiff1d(flex,np.concatenate([rb,wr]))
                if len(f)<3:continue
                f=rng.choice(f,3,replace=False)
                own=np.array([q[0],*rb[:2],*wr[:2]])
                opp=np.array([q[1],*rb[2:],*wr[2:],f[2]])
                candidates=f[:2]
                if abs(base[candidates[0]]-base[candidates[1]])>5:continue
                margin=draws[own].sum(axis=0)-draws[opp].sum(axis=0)
                probs=np.array([np.mean(margin+draws[c]>0)+.5*np.mean(margin+draws[c]==0) for c in candidates])
                meanpick=int(np.argmax(base[candidates]));winpick=int(np.argmax(probs))
                actualmargin=actual[own].sum()-actual[opp].sum()+actual[candidates]
                wins=(actualmargin>0).astype(float)+.5*(actualmargin==0)
                records.append((wins[meanpick],wins[winpick],meanpick!=winpick,probs[winpick],actualmargin[winpick]-actualmargin[meanpick]))
        z=np.array(records)
        if len(z):results.append(dict(season=season,n=len(z),mean_win_rate=float(z[:,0].mean()),prob_win_rate=float(z[:,1].mean()),changed=int(z[:,2].sum()),mean_predicted_win=float(z[:,3].mean()),points_delta=float(z[:,4].mean())))
    report={"experiment":"FI-LINEUP-001","results":results,"limitations":["synthetic rosters not actual league history","six offensive slots only","independent player residuals","observed games only","one flex decision","baseline projections","overlapping simulations"]}
    (root/"normalized/lineup_report.json").write_text(json.dumps(report,indent=2))
    print("LINEUP_REPORT",json.dumps(report))
if __name__=="__main__":run()
