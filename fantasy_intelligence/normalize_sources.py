"""Normalize audited source schemas; preserve raw records and quarantine exceptions."""
import argparse
import json
from pathlib import Path
import pandas as pd

def normalize(root, season):
    raw = root / "raw"
    out = root / "normalized"
    out.mkdir(exist_ok=True)
    p = pd.read_csv(raw / f"players_week_{season}.csv", low_memory=False)
    keys = ["season","week","player_id"]
    missing = p[keys].isna().any(axis=1)
    p.loc[missing].to_csv(out / "players_quarantine.csv", index=False)
    p = p.loc[~missing].copy()
    if p.duplicated(keys).any():
        raise ValueError("Duplicate player-week keys")
    p = p.loc[p["season_type"].eq("REG") & p["season"].eq(season)].copy()
    scoring = {"passing_yards":.04,"passing_tds":4,"passing_interceptions":-2,
        "rushing_yards":.1,"rushing_tds":6,"receptions":1,"receiving_yards":.1,
        "receiving_tds":6,"fumbles_lost_total":-2,"passing_2pt_conversions":2,
        "rushing_2pt_conversions":2,"receiving_2pt_conversions":2}
    for col in scoring:
        if col not in p: raise ValueError(f"Missing scoring column: {col}")
    skill = p.loc[p.position.isin(["QB","RB","WR","TE"])].copy()
    if skill[list(scoring)].isna().any().any():
        raise ValueError("Missing skill-player scoring values; inspect before imputation")
    skill["fi_ppr"] = sum(skill[c]*w for c,w in scoring.items())
    skill["legacy_ppr"] = sum(skill[c]*w for c,w in scoring.items() if c not in ["passing_interceptions","fumbles_lost_total","passing_2pt_conversions","rushing_2pt_conversions","receiving_2pt_conversions"])
    skill["legacy_delta"] = skill.legacy_ppr - skill.fi_ppr
    skill["source_delta"] = skill.fi_ppr - skill.fantasy_points_ppr
    skill.to_parquet(out / "players.parquet", index=False)
    disagreements = skill.loc[skill.source_delta.abs().gt(.001), ["player_id","player_display_name","position","week","fi_ppr","fantasy_points_ppr","source_delta"] + list(scoring) + ["special_teams_tds","fumble_recovery_tds"]]
    disagreements.to_csv(out / "scoring_disagreements.csv", index=False)
    print("SCORING_DISAGREEMENTS", disagreements.to_json(orient="records"))
    d = pd.read_csv(raw / f"depth_{season}.csv", low_memory=False)
    d["snapshot_utc"] = pd.to_datetime(d["dt"], utc=True, errors="coerce")
    invalid = d.snapshot_utc.isna()
    d.loc[invalid].to_csv(out / "depth_quarantine.csv", index=False)
    d = d.loc[~invalid].copy()
    d.to_parquet(out / "depth.parquet", index=False)
    report = {"season":season,"player_quarantine":int(missing.sum()),"skill_rows":len(skill),
      "legacy_changed_rows":int(skill.legacy_delta.abs().gt(.001).sum()),
      "legacy_mean_abs_delta":float(skill.legacy_delta.abs().mean()),
      "source_disagreement_rows":int(skill.source_delta.abs().gt(.001).sum()),
      "source_missing_ppr":int(skill.fantasy_points_ppr.isna().sum()),
      "by_position":skill.groupby("position").legacy_delta.agg(["count","mean","min","max"]).to_dict(orient="index"),
      "depth_invalid_timestamps":int(invalid.sum()),"depth_snapshots":int(d.snapshot_utc.nunique()),
      "depth_first":str(d.snapshot_utc.min()),"depth_last":str(d.snapshot_utc.max()),
      "depth_missing_gsis":int(d.gsis_id.isna().sum()),"pregame_certified":False}
    (out / "normalization.json").write_text(json.dumps(report,indent=2))
    print(json.dumps(report))
if __name__ == "__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--season",type=int,default=2026)
    p.add_argument("--root",type=Path,default=Path("fi_audit"))
    a=p.parse_args()
    normalize(a.root,a.season)
