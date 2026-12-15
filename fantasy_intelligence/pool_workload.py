"""Aggregate fixed historical workload replication with 2026 discovery."""
import json
from pathlib import Path
def run(root=Path("fi_audit")):
    p=root/"normalized"
    historical=json.loads((p/"replication_report.json").read_text())["results"]
    current=json.loads((p/"identity_opportunity_report.json").read_text())["absolute_opportunity_results"]
    base=json.loads((p/"breakout_report.json").read_text())["results"]
    import pandas as pd
    candidates=pd.read_csv(p/"breakout_candidates.csv")
    for x in current:
        if x["growth"]!=1: continue
        g=candidates[candidates.position==x["position"]]
        q=g[g.recent_opportunity>=x["minimum"]]
        historical.append(dict(season=2026,position=x["position"],threshold=x["minimum"],n=len(q),hits=int(q.breakout.sum()),base_n=len(g),base_hits=int(g.breakout.sum()),rate=float(q.breakout.mean()),base_rate=float(g.breakout.mean())))
    results=[]
    for (pos,t),g in pd.DataFrame(historical).groupby(["position","threshold"]):
        n=int(g.n.sum()); h=int(g.hits.sum()); bn=int(g.base_n.sum()); bh=int(g.base_hits.sum())
        results.append(dict(position=pos,threshold=int(t),n=n,hits=h,base_n=bn,base_hits=bh,rate=h/n,base_rate=bh/bn,seasons_improved=int((g.rate>g.base_rate).sum()),seasons=len(g)))
    report={"status":"historical_candidate_only","results":results,"limitations":["overlapping repeated player observations","no prospective validation","observed outcomes only"]}
    (p/"pooled_workload_report.json").write_text(json.dumps(report,indent=2))
    print("POOLED_WORKLOAD_REPORT",json.dumps(report))
if __name__=="__main__": run()
