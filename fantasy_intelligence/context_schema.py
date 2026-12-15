"""Inspect depth and injury data for point-in-time research eligibility."""
import json
from pathlib import Path
import pandas as pd

def run(root=Path("fi_audit")):
    raw=root/"raw"
    d=pd.read_parquet(root/"normalized/depth.parquet")
    i=pd.read_csv(raw/"injuries_2026.csv",low_memory=False)
    s=pd.read_csv(raw/"schedule_2026.csv",low_memory=False)
    s=s[s.season.eq(2026)]
    report={"depth_columns":list(d.columns),"depth_positions":d.pos_abb.value_counts().head(30).to_dict(),"depth_rank_examples":json.loads(d[["pos_abb","pos_slot","pos_rank"]].drop_duplicates().head(50).to_json(orient="records")),"depth_duplicate_snapshot_player_rows":int(d[d.gsis_id.notna()].duplicated(["snapshot_utc","team","gsis_id","pos_abb"],False).sum()),"injury_columns":list(i.columns),"injury_examples":json.loads(i.head(5).to_json(orient="records")),"injury_timestamp_candidates":[c for c in i if any(k in c.lower() for k in ["date","time","modified","updated"])],"schedule_columns":list(s.columns),"schedule_examples":json.loads(s.head(3).to_json(orient="records")),"pregame_certified":False}
    (root/"normalized/context_schema.json").write_text(json.dumps(report,indent=2))
    print("CONTEXT_SCHEMA_REPORT",json.dumps(report))
if __name__=="__main__": run()
