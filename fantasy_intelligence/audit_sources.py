"""Read-only source audit. Never treats a downloaded file as pregame-certified."""
import argparse
import hashlib
import json
from pathlib import Path
from urllib.request import urlopen, Request
import pandas as pd

ROOT = Path(__file__).resolve().parent

def audit(source, season, cache):
    url = source["url"].format(season=season)
    path = cache / (source["id"] + "_" + str(season) + ".csv")
    row = {"source": source["id"], "season": season, "url": url,
           "pregame_certified": False}
    try:
        with urlopen(Request(url, headers={"User-Agent": "NFL-Edge-FI-audit"}), timeout=120) as response:
            data = response.read()
        path.write_bytes(data)
        row["sha256"] = hashlib.sha256(data).hexdigest()
        d = pd.read_csv(path, low_memory=False)
        row["missing_columns"] = sorted(set(source["required"]) - set(d.columns))
        if "season" in d:
            d = d[pd.to_numeric(d["season"], errors="coerce").eq(season)]
        row["rows"] = len(d)
        row["columns"] = list(d.columns)
        if source["id"] == "depth":
            row["schema_examples"] = json.loads(d.head(3).to_json(orient="records", date_format="iso"))
        row["weeks"] = sorted(pd.to_numeric(d["week"], errors="coerce").dropna().astype(int).unique().tolist()) if "week" in d else []
        row["exact_duplicate_rows"] = int(d.duplicated().sum())
        row["null_counts"] = {k: int(v) for k,v in d.isna().sum().items()}
        row["timestamp_candidates"] = [c for c in d if any(t in c.lower() for t in ("date","time","updated","report"))]
        keys = {"players_week":["season","week","player_id"], "pbp":["game_id","play_id"], "schedule":["game_id"]}.get(source["id"], [])
        if keys and all(k in d for k in keys):
            row["duplicate_key_rows"] = int(d.duplicated(keys, keep=False).sum())
            bad = d.loc[d[keys].isna().any(axis=1), [k for k in dict.fromkeys(keys + ["player_name","player_display_name","position","team","recent_team","season_type"]) if k in d]]
            row["null_key_examples"] = json.loads(bad.head(30).to_json(orient="records"))
            row["null_key_rows"] = int(d[keys].isna().any(axis=1).sum())
        row["status"] = "REVIEW" if row["missing_columns"] or not len(d) or row.get("duplicate_key_rows",0) or row.get("null_key_rows",0) else "STRUCTURE_OK"
    except Exception as exc:
        row.update(status="FAILED", error=str(exc))
    return row

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--season", type=int, default=2026)
    p.add_argument("--output", type=Path, default=Path("fi_audit"))
    args = p.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    cache = args.output / "raw"
    cache.mkdir(exist_ok=True)
    sources = json.loads((ROOT / "sources.json").read_text())
    rows = [audit(s,args.season,cache) for s in sources]
    (args.output / "report.json").write_text(json.dumps(rows, indent=2))
    for r in rows:
        print(json.dumps({k: r.get(k) for k in ("source","status","rows","weeks","missing_columns","duplicate_key_rows","null_key_rows","exact_duplicate_rows","timestamp_candidates","columns","null_key_examples","schema_examples","error")}))
    return int(any(r["status"] != "STRUCTURE_OK" for r in rows))

if __name__ == "__main__":
    raise SystemExit(main())
