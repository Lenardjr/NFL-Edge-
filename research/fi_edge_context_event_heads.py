"""FI-EDGE-012B: price-free event probability ablations on prior-year context.
Same FI EDGE 011 returning universe and W1–16 labels; 2026 time-held-out diagnostic.
No target year play-by-play or injury report enters the features.
"""
from pathlib import Path
import argparse,json
import numpy as np,pandas as pd
import fi_edge_probability_engine as e
import fi_edge_context_specialists as s

BASE=e.CAREER
MODELS={"career":BASE,"existing_context":e.ROLE,"scheme":BASE+s.SCHEME,"redzone":BASE+s.REDZONE,"injury":BASE+s.INJURY,"all_new":BASE+s.SCHEME+s.REDZONE+s.INJURY}
HEADS=["documented_top10","qualified_top10_ppg","recorded12","repeat30","four30","any40"]
def main(root):
 out=root/"fi_edge_context_specialists";out.mkdir(exist_ok=True)
 h,a,bio,sch,roster,w,receipts=e.load(root);hist=e.histories(h,w,sch)
 t,r,i,rec,coverage=s.add_sources(root,sch);receipts.update(rec)
 prev=hist[["pid","season","pos","team"]].rename(columns={"pid":"key","season":"source_season","pos":"position","team":"prior_team"})
 frames=[]
 for y in range(2019,2027):
  c=e.candidate_history(hist,y);x=e.features(c,hist,bio,y);x["source_season"]=y-1
  x=x.merge(prev,on=["key","source_season","position"],how="left",validate="one_to_one")
  x=x.merge(t,on=["source_season","prior_team"],how="left",validate="many_to_one").merge(r,on=["source_season","key","prior_team"],how="left",validate="one_to_one").merge(i,on=["source_season","key"],how="left",validate="one_to_one")
  assert x.source_season.lt(x.season).all()
  # Save preseason inputs before attaching labels, including 2026 cases with no price.
  if y==2026:x.to_csv(out/"2026-preseason-context.csv.gz",index=False,compression={"method":"gzip","mtime":0})
  outframe=x.merge(e.labels(c,hist,y),on=["key","season"],validate="one_to_one")
  frames.append(outframe);print("CONTEXT",y,len(x),flush=True)
 panel=pd.concat(frames,ignore_index=True)
 # Compare to actual previously archived career/context predictions on identical keys.
 old=pd.read_csv(root/"fi_edge_probability_engine/prediction-ledger.csv.gz",low_memory=False)
 old=old[old.universe.eq("returning")].copy();pred=[];results={}
 for head in HEADS:
  rows=[]
  for y in range(2022,2027):
   tr=panel[panel.season.lt(y)];te=panel[panel.season.eq(y)]
   q=te[["key","name","season","position",head]].rename(columns={head:"event"}).copy()
   for m,cols in MODELS.items():q[m],_=e.estimate(tr,te,head,cols)
   verify=q.merge(old[old["head"].eq(head)&old.season.eq(y)][["key","event","career","context"]],on="key",validate="one_to_one",suffixes=("","_archived"))
   assert len(verify)==len(q)
   np.testing.assert_allclose(verify.event,verify.event_archived,equal_nan=True)
   np.testing.assert_allclose(verify.career,verify.career_archived,rtol=0,atol=1e-9)
   np.testing.assert_allclose(verify.existing_context,verify.context,rtol=0,atol=1e-9)
   q["head"]=head;rows.append(q)
  z=pd.concat(rows,ignore_index=True);pred.append(z)
  results[head]={str(y):{m:e.metrics(g.event,g[m]) for m in MODELS} for y,g in z.groupby("season")}
  d=z[z.season.le(2025)];results[head]["2022-25"]={m:e.metrics(d.event,d[m]) for m in MODELS}
  chosen=min(MODELS,key=lambda m:results[head]["2022-25"][m]["brier"]);results[head]["selected_development_only"]=chosen
  print("HEAD",head,"DEVELOPMENT",{m:round(v["brier"],5) for m,v in results[head]["2022-25"].items()},"2026",{m:round(v["brier"],5) for m,v in results[head]["2026"].items()},"SELECT",chosen,flush=True)
 pd.concat(pred,ignore_index=True).to_csv(out/"event-heads.csv.gz",index=False,compression={"method":"gzip","mtime":0})
 c=pd.read_csv(out/"2026-preseason-context.csv.gz",low_memory=False)
 fields=["key","name","position","prior_team","last_records","last_ppg",*s.SCHEME,*s.REDZONE,*s.INJURY]
 case=c[c.name.str.contains("Chuba Hubbard|Chase Brown|Blake Corum|Achane",regex=True,case=False,na=False)][fields]
 compact=dict(experiment="FI-EDGE-012B",status="development no promotion",returning_rows=len(panel),archive_parity="PASS",source_digests=receipts,
   models=MODELS,results=results,preseason_2026_candidates=len(c),preseason_2026_cases=json.loads(case.to_json(orient="records")),
   limits=["2026 is chronological prior-data evaluation but outcomes already discussed; no complete ADP validation. Same documented-outcome definitions as 011.",
   "Missing prior injury report no evidence of injury-free; prior-year report status not actual medical status. Prior-year system and PBP role metrics are not current team projections.",
   "No definitive selection from reused 2022-25 development scores. All event probabilities are documentation or conditional scoring endpoints."])
 (out/"event-summary.json").write_text(json.dumps(compact,indent=2,allow_nan=False)+"\n")
 print(case.to_string(index=False))
if __name__=="__main__":
 p=argparse.ArgumentParser();p.add_argument("--root",type=Path,default=Path("."));main(p.parse_args().root)
