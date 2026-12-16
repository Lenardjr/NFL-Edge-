"""FI-WAIVER-002A: inspect earliest clean lead on archived alert outputs.

Post-hoc descriptive case audit, not model fitting. Pass extracted
fi-waiver-alert-audit artifact directory as the first CLI argument.
"""
import json
import sys
from pathlib import Path
import pandas as pd

def main(root):
    m=json.loads((root/"summary.json").read_text())
    if m["experiment"]!="FI-WAIVER-002" or not m["source_identity_replayed"]:raise ValueError("Unexpected artifact")
    z=pd.read_csv(root/"alerts.csv",low_memory=False)
    if z.duplicated(["mode","model","season","week","player_id"]).any():raise ValueError("Duplicate alert")
    rows=[];cases=[]
    for mode in ("cooldown","quiet_cooldown","late_cooldown"):
        for method in ("opportunity","recent_points"):
            g=z[(z["mode"]==mode)&(z.model==method)].sort_values(["season","player_id","week"])
            other=z[(z["mode"]==mode)&(z.model!=method)]
            expected=next(r for r in m["summaries"] if r["mode"]==mode and r["model"]==method and r["position"]=="ALL" and r["span"]=="all")
            if len(g)!=expected["n"] or int(g.documented_breakout.sum())!=expected["hits"] or int(g.one_week_lead.sum())!=expected["clean_week_ahead"]:
                raise ValueError("Mismatch with archived aggregate")
            q=g.drop_duplicates(["season","player_id"])
            q=q[q.one_week_lead].copy()
            first=other.groupby(["season","player_id"]).week.min()
            q["other_first_week"]=[first.get((y,p),float("nan")) for y,p in zip(q.season,q.player_id)]
            q["earlier_than_other"]=q.other_first_week.isna()|q.other_first_week.gt(q.week)
            rows.append(dict(mode=mode,model=method,first_clean_lead=len(q),earlier_than_other=int(q.earlier_than_other.sum()),earlier_with_known_late_adp=int((q.earlier_than_other&q.adp.gt(120)).sum())))
            for r in q.sort_values(["earlier_than_other","recorded_points"],ascending=False).itertuples():
                cases.append(dict(mode=mode,model=method,position=r.position,name=r.name,season=int(r.season),week=int(r.week),adp=None if pd.isna(r.adp) else float(r.adp),
                    recent_points=float(r.recent_points),weekly_scores=[float(r.actual_w0),float(r.actual_w1),float(r.actual_w2)],
                    other_first_week=None if pd.isna(r.other_first_week) else int(r.other_first_week),earlier_than_other=bool(r.earlier_than_other)))
    return dict(experiment="FI-WAIVER-002A",source_run=49871121618,mode="post_hoc_descriptive",summaries=rows,all_first_clean_lead_cases=cases,
                limitations=["Earlier means first alert before the comparator first alert, or no comparator alert during evaluation weeks; not before real-world waiver pickup.", "A clean first lead includes observed subthreshold alert-week scoring, then two starter-level weeks; not necessarily player career breakout."])
if __name__=="__main__":
    result=main(Path(sys.argv[1]))
    print(json.dumps(result,indent=2,allow_nan=False))
