"""Quarantined user-supplied outcome-selected reference cases, NOT training input."""
from pathlib import Path
import argparse
import hashlib
import pandas as pd

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--source",required=True,help="Directory with existing FI-DRAFT-003 inputs")
    parser.add_argument("--cases",default="data/fi_case_research/user-supplied-draft-outlier-cases.csv")
    parser.add_argument("--out",default="data/fi_case_research/archive-case-check.csv")
    args=parser.parse_args()
    base=Path(args.source)
    adp_path=base/"fi_draft_expanded/expanded_join.csv"
    adp=pd.read_csv(adp_path,dtype={"pid":str})
    cs=pd.read_csv(args.cases)
    assert len(cs)==15 and cs.case_id.is_unique
    rows=[]
    for c in cs.itertuples():
        row={"case_id":c.case_id,"player":c.player,"season":c.season,"position":c.position,
             "training_eligible":False,"archive_status":"outside existing scoring archive",
             "adp_status":"not checked"}
        if not 2015<=c.season<=2025:
            rows.append(row);continue
        p=base/("fi_draft_expanded/raw_older" if c.season<2021 else "fi_draft_research")/f"weekly_{c.season}.csv"
        z=pd.read_csv(p,usecols=["player_id","player_display_name","position","week","season_type","fantasy_points_ppr"])
        z=z[z.season_type.eq("REG")&z.position.eq(c.position)]
        if z.duplicated(["player_id","week"]).any():raise ValueError("Duplicate scoring row")
        ids=z.loc[z.player_display_name.eq(c.player),"player_id"].unique()
        assert len(ids)==1
        pid=ids[0]
        row.update(archive_status="scoring records matched",pid=pid,weekly_input_sha256=hashlib.sha256(p.read_bytes()).hexdigest())
        for label,t in [("w17",z[z.week.le(17)]),("full",z)]:
            g=t.groupby("player_id").agg(total=("fantasy_points_ppr","sum"),records=("week","nunique"))
            g["rank"]=g.total.rank(method="min",ascending=False).astype(int)
            r=g.loc[pid]
            row.update({f"{label}_total":r.total,f"{label}_recorded_weeks":int(r.records),
                        f"{label}_ppr_per_record":r.total/r.records,f"{label}_finish":f"{c.position}{int(r['rank'])}"})
        a=adp[(adp.season.eq(c.season))&adp.pid.eq(pid)]
        if len(a)==1:
            row.update(adp_status="matched archived 12-team PPR ADP",archive_adp=a.adp.iloc[0],archive_pos_adp=f"{c.position}{int(a.position_rank.iloc[0])}")
        elif c.season<2016:row["adp_status"]="2015 ADP not in existing archive"
        elif len(a)==0:row["adp_status"]="absent from archived ADP cohort; not proof universally undrafted"
        else:raise ValueError("Ambiguous ADP match")
        rows.append(row)
    out=pd.DataFrame(rows)
    assert out.archive_status.eq("scoring records matched").sum()==7
    assert out.adp_status.eq("matched archived 12-team PPR ADP").sum()==5
    print(out[["player","season","archive_status","adp_status","w17_finish","full_finish"]].to_string(index=False))
    out.to_csv(args.out,index=False,float_format="%.6f")
if __name__=="__main__": main()
