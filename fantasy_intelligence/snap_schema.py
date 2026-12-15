"""Inspect snap source schema and identity overlap before joining."""
import json
from pathlib import Path
import pandas as pd

def run(root=Path("fi_audit"),season=2026):
    s=pd.read_csv(root/"raw"/f"snaps_{season}.csv",low_memory=False)
    p=pd.read_parquet(root/"normalized/players.parquet")
    report={"columns":list(s.columns),"rows":len(s),"examples":json.loads(s.head(5).to_json(orient="records")),"null_counts":s.isna().sum().to_dict(),"player_ids":int(p.player_id.nunique()),"candidate_id_overlap":{}}
    for c in ["player_id","gsis_id","pfr_player_id","pfr_id","player"]:
        if c in s:
            report["candidate_id_overlap"][c]=len(set(s[c].dropna().astype(str)) & set(p.player_id.astype(str)))
    (root/"normalized/snap_schema.json").write_text(json.dumps(report,indent=2))
    print("SNAP_SCHEMA",json.dumps(report))
if __name__=="__main__":
    run()
