"""Audit official player ID crosswalk and absolute opportunity breakout groups."""
import json
from pathlib import Path
import pandas as pd
from urllib.request import urlretrieve

def run(root=Path("fi_audit")):
    path=root/"raw/players_master.csv"
    urlretrieve("https://github.com/nflverse/nflverse-data/releases/download/players/players.csv",path)
    m=pd.read_csv(path,low_memory=False)
    s=pd.read_csv(root/"raw/snaps_2026.csv",low_memory=False)
    p=pd.read_parquet(root/"normalized/players.parquet")
    report={"master_columns":list(m.columns),"master_rows":len(m)}
    if {"pfr_id","gsis_id"}.issubset(m.columns):
        x=m[["pfr_id","gsis_id"]].dropna().drop_duplicates()
        ambiguous=x[x.duplicated("pfr_id",False)]
        x=x[~x.pfr_id.isin(ambiguous.pfr_id)]
        s=s.merge(x,left_on="pfr_player_id",right_on="pfr_id",how="left",validate="many_to_one")
        keys=["game_id","gsis_id"]
        dup=s[s.gsis_id.notna() & s.duplicated(keys,False)]
        clean=s[s.gsis_id.notna() & ~s.duplicated(keys,False)]
        j=p.merge(clean[keys+["offense_pct","offense_snaps"]],left_on=["game_id","player_id"],right_on=keys,how="left",validate="one_to_one")
        report.update(ambiguous_pfr_ids=int(ambiguous.pfr_id.nunique()),unmapped_snap_rows=int(s.gsis_id.isna().sum()),duplicate_mapped_snap_rows=len(dup),matched_skill_rows=int(j.offense_pct.notna().sum()),skill_rows=len(j))
        j.to_parquet(root/"normalized/player_snap_join.parquet",index=False)
    b=pd.read_csv(root/"normalized/breakout_candidates.csv")
    results=[]
    for pos,g in b.groupby("position"):
        for minimum in ([8,12,16] if pos=="RB" else [3,5,7]):
            for growth in [1,1.25,1.5]:
                q=g[(g.recent_opportunity>=minimum)&(g.ratio>=growth)]
                control=g[g.recent_opportunity>=minimum]
                results.append(dict(position=pos,minimum=minimum,growth=growth,n=len(q),hits=int(q.breakout.sum()),rate=float(q.breakout.mean()) if len(q) else None,absolute_only_n=len(control),absolute_only_rate=float(control.breakout.mean()) if len(control) else None))
    report["absolute_opportunity_results"]=results
    (root/"normalized/identity_opportunity_report.json").write_text(json.dumps(report,indent=2))
    print("IDENTITY_OPPORTUNITY_REPORT",json.dumps(report))
if __name__=="__main__":
    run()
