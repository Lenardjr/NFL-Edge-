"""2025 RB-only timestamped depth chart audit; never feeds FI-EDGE-002 model."""
import argparse, json
from pathlib import Path
import pandas as pd
import numpy as np
import fi_breakout_frontier as f

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--source",default=".");ap.add_argument("--output",default="fi_opportunity_transfer");a=ap.parse_args()
    root=Path(a.source);out=Path(a.output)
    raw=root/"fi_draft_backfield_ci/depth_raw/depth_charts_2025.csv.gz"
    assert f.sha(raw)=="5cbc4d088a05c1c7b047ebdd2bacb480c97aac5849d46fc631fa041d09dd8ef7"
    p=pd.read_csv(out/"scored.csv.gz");p=p[p.season.eq(2025)&p.position.eq("RB")].copy()
    s=pd.read_csv(root/"fi_draft_research/schedule.csv",low_memory=False);_,first=f.v2.kickoff_index(s,2025)
    z=pd.read_csv(raw,usecols=["dt","team","gsis_id","pos_grp","pos_abb","pos_rank"],low_memory=False)
    z=z[z.pos_abb.eq("RB")&z.pos_grp.eq("3WR 1TE")&z.gsis_id.notna()].copy()
    z["ts"]=pd.to_datetime(z.dt,utc=True,errors="coerce");z["team"]=z.team.map(f.team)
    def snap(t,c):
        g=z[z.team.eq(t)&z.ts.lt(c)]
        if g.empty:return pd.NaT,{}
        latest=g.ts.max()
        if c-latest>pd.Timedelta(days=7):return latest,{}
        g=g[g.ts.eq(latest)]
        # Conflicting ranks are unscorable, not silently selected.
        ranks={p:float(q.pos_rank.iloc[0]) for p,q in g.groupby("gsis_id") if q.pos_rank.nunique()==1}
        return latest,ranks
    rows=[]
    for (w,t),g in p.groupby(["week","team"]):
        c=pd.Timestamp(g.cutoff.iloc[0]);prev=f.aq.waiver_cutoff(first[w-1])
        dt0,old=snap(t,prev);dt1,new=snap(t,c)
        assert pd.isna(dt0) or dt0<prev
        assert pd.isna(dt1) or dt1<c
        for r in g.itertuples():
            r0=old.get(r.pid,np.nan);r1=new.get(r.pid,np.nan);l0=old.get(r.leader_id,np.nan);l1=new.get(r.leader_id,np.nan)
            rows.append(dict(week=w,team=t,pid=r.pid,name=r.name,leader=r.leader_name,
               cutoff=c.isoformat(),previous_snapshot=str(dt0),current_snapshot=str(dt1),
               previous_rank=r0,current_rank=r1,peer_previous_rank=l0,peer_current_rank=l1,
               documented=r.documented,unresolved=r.unresolved))
    a=pd.DataFrame(rows);q=a[a.previous_rank.notna()&a.current_rank.notna()];im=q[q.current_rank.lt(q.previous_rank)]
    other=q[q.current_rank.ge(q.previous_rank)];paired=q[q.peer_previous_rank.notna()&q.peer_current_rank.notna()]
    both=paired[paired.current_rank.lt(paired.previous_rank)&paired.peer_current_rank.gt(paired.peer_previous_rank)]
    def stats(g):return dict(n=len(g),hits=int(g.documented.sum()),unresolved=int(g.unresolved.sum()))
    result=dict(status="2025_TIMESTAMPED_CAPTURE_AUDIT_ONLY",total=stats(a),matched_both=stats(q),candidate_rank_improved=stats(im),candidate_rank_not_improved=stats(other),
                both_peer_and_candidate_matched=stats(paired),candidate_up_peer_down=stats(both),
                limitation="Snapshot capture timestamps, not independently proved contemporaneous publication; absent/ambiguous rank is unknown. RB only. Not fit or used to rank.")
    a.to_csv(out/"depth-audit-2025-rb.csv.gz",index=False,compression={"method":"gzip","mtime":0})
    (out/"depth-audit.json").write_text(json.dumps(result,indent=2)+"\n");print(result)
if __name__=="__main__":main()
