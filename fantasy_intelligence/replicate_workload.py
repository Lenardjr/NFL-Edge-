"""Historical replication of fixed 2026 workload hypotheses, using published PPR."""
import json
from pathlib import Path
from urllib.request import urlretrieve
import pandas as pd

def run(root=Path("fi_audit")):
    results=[]
    for season in [2022,2023,2024,2025]:
        path=root/"raw"/f"replication_{season}.csv"
        urlretrieve(f"https://github.com/nflverse/nflverse-data/releases/download/stats_player/stats_player_week_{season}.csv",path)
        d=pd.read_csv(path,low_memory=False)
        d=d[d.season_type.eq("REG") & d.week.le(14) & d.player_id.notna() & d.position.isin(["RB","WR","TE"])].copy()
        if d.duplicated(["player_id","week"]).any(): raise ValueError(f"Duplicate keys {season}")
        if d[["fantasy_points_ppr","carries","targets"]].isna().any().any(): raise ValueError(f"Missing inputs {season}")
        d=d.sort_values(["player_id","week"])
        d["opp"]=d.targets+d.carries.where(d.position.eq("RB"),0)
        g=d.groupby("player_id")
        d["prior_avg"]=g.fantasy_points_ppr.transform(lambda x:x.shift().expanding(min_periods=4).mean())
        d["older_opp"]=g.opp.transform(lambda x:x.shift(3).expanding(min_periods=2).mean())
        d["recent_opp"]=g.opp.transform(lambda x:x.shift().rolling(2,min_periods=2).mean())
        d=d[(d.prior_avg<12)&(d.older_opp>=1)].copy()
        d["hit"]=d.fantasy_points_ppr>=15
        for pos,p in d.groupby("position"):
            for threshold in ([8,12,16] if pos=="RB" else [3,5,7]):
                q=p[p.recent_opp>=threshold]
                results.append(dict(season=season,position=pos,threshold=threshold,n=len(q),hits=int(q.hit.sum()),rate=float(q.hit.mean()) if len(q) else None,base_n=len(p),base_hits=int(p.hit.sum()),base_rate=float(p.hit.mean())))
    report={"experiment":"FI-WAIVER-002-R","results":results,"limitations":["historical replication not untouched prospective test","observed player games only","published PPR not league scoring","no ownership data","source revisions not timestamp certified"]}
    (root/"normalized/replication_report.json").write_text(json.dumps(report,indent=2))
    print("REPLICATION_REPORT",json.dumps(report))
if __name__=="__main__":
    run()
