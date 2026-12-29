"""Post-run diagnostics used to audit whether 'breakout' is just a veteran rebound.
Not a model change. No-ADP cohort is an archival coverage proxy, NOT real free ownership.
"""
import argparse,json
from pathlib import Path
import pandas as pd
from fi_breakout_frontier import shortlist,alert_grade,grade,cleanjson
def main():
    p=argparse.ArgumentParser();p.add_argument("--output",default="fi_breakout_frontier");args=p.parse_args()
    root=Path(args.output);s=pd.read_csv(root/"scored.csv.gz",dtype={"pid":str});g=s[s.cohort.eq("emerging")]
    bins=pd.read_csv(root/"indicator-bins.csv.gz").query("cohort=='emerging'")
    aggregate=bins.groupby(["scope","indicator"],as_index=False)[["n","hits","unresolved"]].sum()
    aggregate["rate"]=aggregate.hits/aggregate.n
    diag=[];examples=[]
    for scope,q0 in [("2021-24",g[g.season.lt(2025)]),("2025",g[g.season.eq(2025)])]:
        for label,q in [("no_adp",q0[q0.market_known.eq(0)]),("adp_known",q0[q0.market_known.eq(1)])]:
            for m in ["market_recent","role","full"]:
                a=shortlist(q,m)
                diag.append(dict(scope=scope,coverage=label,method=m,**grade(q,m),**{"shortlist_"+k:v for k,v in alert_grade(a).items()}))
                if scope=="2025" and label=="no_adp" and m=="role":
                    cols=["season","week","pid","name","position","ppr2","opp2","actual0","actual1","actual2","documented","strict_early","resolved_nondurable","role"]
                    examples.extend(a[a.strict_early.eq(1)][cols].assign(example_type="strict_early").to_dict("records"))
                    examples.extend(a[a.resolved_nondurable.eq(1)].sort_values(["role","pid"],ascending=[False,True]).head(5)[cols].assign(example_type="highest_scored_resolved_miss").to_dict("records"))
    d=dict(label="POST_HOC_COVERAGE_DIAGNOSTIC_ONLY",coverage_subgroups=diag,indicator_aggregate=aggregate.to_dict("records"),examples=examples)
    (root/"diagnostics.json").write_text(json.dumps(cleanjson(d),indent=2,allow_nan=False)+"\n")
    print("DIAGNOSTICS_PASS",len(diag),len(examples))
if __name__=="__main__":main()
