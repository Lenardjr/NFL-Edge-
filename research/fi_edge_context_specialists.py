"""FI EDGE 012 — dated prior-year scheme, red-zone, injury-report ablation.
Uses FI EDGE 011 frozen source readers; no target-year game or injury data in model.
Primary disjoint adjacent ADP pairs; 2022–25 development walk-forward, offset 1 sensitivity.
"""
import argparse,hashlib,json,math
from pathlib import Path
from itertools import combinations
import numpy as np,pandas as pd
from sklearn.linear_model import LogisticRegression,Ridge
from sklearn.metrics import brier_score_loss,log_loss
import fi_edge_probability_engine as e

POS=e.POS
MARKET=e.PRICE
FORM=["age","experience","last_records","last_ppg","weighted_ppg","best_qualified_ppg","earlier_records","weighted_30rate","weighted_40rate","last_ppg_change"]
ROLE=["last_opp_pg","last_nontd_eff","last_td_eff","last_late_opp","last_role_change","last_role_share",*e.DRAFT_CONTEXT]
SCHEME=["prior_plays_pg","prior_neutral_pass","prior_rz_pass","prior_goal_pass","prior_nohuddle","prior_shotgun","prior_pass_epa","prior_run_epa","prior_qbhit_rate","prior_sack_rate","prior_coach_continuity"]
REDZONE=["prior_rz_opps_pg","prior_goal_opps_pg","prior_rz_share","prior_goal_share"]
INJURY=["prior_reported_weeks","prior_out_weeks","prior_doubtful_weeks","prior_questionable_weeks","prior_dnp_weeks","prior_late_out_weeks","prior_noninjury_rest_weeks"]
MODELS={"market":MARKET,"form":MARKET+FORM,"role":MARKET+ROLE,"scheme":MARKET+SCHEME,"redzone":MARKET+REDZONE,"injury":MARKET+INJURY,"all":MARKET+FORM+ROLE+SCHEME+REDZONE+INJURY,"partial_pool":MARKET+FORM+ROLE+SCHEME+REDZONE+INJURY}
GATE_P=.60;GATE_GAIN=10.;CAL_PRIOR=30.;GROUP_PRIOR=30.
MAX_ADP=220;GAP=12;TRAIN_GAP=24

def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def add_sources(root,sch):
 manifest=root/"fi_playstats_repair/raw/manifest.json";injmanifest=root/"fi_season_continuity_v2/summary.json"
 assert digest(manifest)=="6ff3aa236a96ba9198e99fa7094c93aee3718bcaf64a24b149a1c2a3b342a936"
 assert digest(injmanifest)=="8981e409a6c285ca71f91aca10e3c325dd5a7fe23cc20068b36dc1ab81ccb7bc"
 m=json.loads(manifest.read_text());im={x["season"]:x["injury"] for x in json.loads(injmanifest.read_text())["source_audit"]}
 rec={};team_rows=[];player_rows=[];inj_rows=[];coverage=[]
 for y in range(2018,2026):
  n=f"pbp_{y}.parquet";p=root/"fi_playstats_repair/raw"/n;assert digest(p)==m[n]["sha256"];rec[n]=m[n]["sha256"]
  cols=["game_id","play_id","season","week","season_type","posteam","qtr","down","play_type","qb_dropback","rush_attempt","qb_kneel","qb_spike","pass_attempt","passer_id","rusher_id","receiver_id","yardline_100","qb_hit","sack","epa","score_differential","no_huddle","shotgun","qb_scramble"]
  w=pd.read_parquet(p,columns=cols)
  w=w[w.season.eq(y)&w.season_type.eq("REG")&w.week.between(1,16)&w.posteam.notna()&w.play_type.isin(["pass","run"])&~w.qb_kneel.eq(1)&~w.qb_spike.eq(1)].copy()
  assert not w.duplicated(["game_id","play_id"]).any()
  w["drop"]=w.qb_dropback.eq(1);w["designed"]=w.rush_attempt.eq(1)&~w["drop"]
  w=w[w["drop"]|w.designed].copy()
  w["neutral"]=w.down.isin([1,2])&w.qtr.le(3)&w.score_differential.abs().le(7)
  w["rz"]=w.yardline_100.le(20);w["goal"]=w.yardline_100.le(5)
  coaches=[]
  for side in ["home","away"]:
   q=sch[sch.season.between(y-1,y)][["season",side+"_team",side+"_coach","week"]].rename(columns={side+"_team":"team",side+"_coach":"coach"})
   coaches.append(q)
  co=pd.concat(coaches).sort_values("week").dropna(subset=["coach"]).drop_duplicates(["season","team"],keep="last").set_index(["season","team"]).coach
  for team,q in w.groupby("posteam"):
   dr=q[q["drop"]];run=q[q.designed]
   n1=q[q.neutral];rz=q[q.rz];goal=q[q.goal]
   curr=co.get((y,team),None);prev=co.get((y-1,team),None)
   team_rows.append(dict(source_season=y,prior_team=team,prior_plays_pg=len(q)/q.game_id.nunique(),
      prior_neutral_pass=n1["drop"].mean(),prior_rz_pass=rz["drop"].mean(),prior_goal_pass=goal["drop"].mean(),
      prior_nohuddle=q.no_huddle.mean(),prior_shotgun=q.shotgun.mean(),prior_pass_epa=dr.epa.mean(),prior_run_epa=run.epa.mean(),
      prior_qbhit_rate=dr.qb_hit.mean(),prior_sack_rate=dr.sack.mean(),prior_coach_continuity=float(curr==prev) if curr and prev else np.nan))
  # One target/rush opportunity per skill player and pass/rush QB opportunity.
  # Pass and run counts split by provider player identifiers; no-play rows excluded.
  opp=[]
  for idcol,mask,kind in [("passer_id",w["drop"]&w.passer_id.notna(),"pass"),("rusher_id",w.rush_attempt.eq(1)&w.rusher_id.notna(),"rush"),("receiver_id",w.pass_attempt.eq(1)&w.receiver_id.notna(),"target")]:
   v=w.loc[mask,["posteam","week","rz","goal",idcol]].rename(columns={idcol:"key"}).assign(kind=kind);opp.append(v)
  z=pd.concat(opp,ignore_index=True)
  # QB passing and rushing share uses all team QB attempts+rushes as scope;
  # skill share uses team targets+rushes, not positional depth or scheme causality.
  g=z.groupby(["key","posteam"]).agg(weeks=("week","nunique"),rz=("rz","sum"),goal=("goal","sum"))
  totals=w.groupby("posteam").agg(rz_plays=("rz","sum"),goal_plays=("goal","sum"))
  g=g.reset_index().join(totals,on="posteam")
  g["source_season"]=y;g["prior_rz_opps_pg"]=g.rz/g.weeks;g["prior_goal_opps_pg"]=g.goal/g.weeks
  g["prior_rz_share"]=g.rz/g.rz_plays.replace(0,np.nan);g["prior_goal_share"]=g.goal/g.goal_plays.replace(0,np.nan)
  g=g.rename(columns={"posteam":"prior_team"});player_rows.append(g[["source_season","key","prior_team",*REDZONE]])
  n=f"injuries_{y}.csv";p=root/"fi_season_continuity_v2/raw"/n;assert digest(p)==im[y]["sha256"];rec[n]=im[y]["sha256"]
  j=pd.read_csv(p,low_memory=False);reg="season_type" if "season_type" in j else "game_type"
  j=j[j.season.eq(y)&j[reg].eq("REG")&j.week.between(1,16)&j.gsis_id.notna()].copy()
  ambiguous=int(j.duplicated(["gsis_id","week"],keep=False).sum());j=j[~j.duplicated(["gsis_id","week"],keep=False)].copy()
  assert not j.duplicated(["gsis_id","week"]).any()
  st=j.report_status.fillna("").str.lower().str.strip();practice=j.practice_status.fillna("").str.lower()
  reason=j.practice_primary_injury.fillna("").str.lower()
  j["out"]=st.eq("out");j["doubtful"]=st.eq("doubtful");j["questionable"]=st.eq("questionable")
  j["dnp"]=practice.str.contains("did not participate",regex=False)&~reason.str.contains("not injury related|rest",regex=True)
  j["rest"]=reason.str.contains("not injury related|rest",regex=True);j["late_out"]=j["out"]&j.week.ge(11)
  a=j.groupby("gsis_id").agg(prior_reported_weeks=("week","nunique"),prior_out_weeks=("out","sum"),
    prior_doubtful_weeks=("doubtful","sum"),prior_questionable_weeks=("questionable","sum"),prior_dnp_weeks=("dnp","sum"),
    prior_late_out_weeks=("late_out","sum"),prior_noninjury_rest_weeks=("rest","sum")).reset_index().rename(columns={"gsis_id":"key"})
  a["source_season"]=y;inj_rows.append(a)
  coverage.append(dict(prior_season=y,plays=len(w),teams=w.posteam.nunique(),players=len(g),report_players=len(a),report_rows=len(j),ambiguous_report_rows_excluded=ambiguous))
 return pd.DataFrame(team_rows),pd.concat(player_rows,ignore_index=True),pd.concat(inj_rows,ignore_index=True),rec,coverage

def build(root):
 h,a,bio,sch,roster,w,receipts=e.load(root);hist=e.histories(h,w,sch)
 t,r,i,rec,coverage=add_sources(root,sch);receipts.update(rec)
 prev=hist[["pid","season","pos","team"]].rename(columns={"pid":"key","season":"source_season","pos":"position","team":"prior_team"})
 out=[]
 for y in range(2019,2026):
  c=a[a.season.eq(y)][["key","name","position","season","adp","position_rank",*e.DRAFT_CONTEXT]].copy();c["log_adp"]=np.log(c.adp);c["log_pos_adp"]=np.log(c.position_rank)
  x=e.features(c,hist,bio,y)
  x["source_season"]=y-1
  x=x.merge(prev,on=["key","source_season","position"],how="left",validate="one_to_one")
  x=x.merge(t,on=["source_season","prior_team"],how="left",validate="many_to_one").merge(r,on=["source_season","key","prior_team"],how="left",validate="one_to_one").merge(i,on=["source_season","key"],how="left",validate="one_to_one")
  assert x.source_season.lt(x.season).all()
  x=x.merge(e.labels(c,hist,y),on=["key","season"],validate="one_to_one")
  out.append(x)
 x=pd.concat(out,ignore_index=True)
 # All historical board rows retained, including unresolved outcomes and no report rows.
 return x,receipts,coverage

def pool(x,mode,offset=0):
 z=x[x.adp.le(MAX_ADP)].sort_values(["season","position","adp","key"]).reset_index(drop=True);ar=[];br=[]
 for _,g in z.groupby(["season","position"]):
  idx=g.index.to_numpy()
  cand=combinations(idx,2) if mode=="train" else zip(idx[offset::2],idx[offset+1::2])
  for a,b in cand:
   if 0<=z.at[b,"adp"]-z.at[a,"adp"]<=(TRAIN_GAP if mode=="train" else GAP):
    ar.append(a);br.append(b)
 ia=np.array(ar,int);ib=np.array(br,int);left=z.iloc[ia].reset_index(drop=True);right=z.iloc[ib].reset_index(drop=True)
 p=left[["season","position"]].copy()
 for side,g in [("early",left),("late",right)]:
  for c in ["key","name","adp","position_rank","points_complete","last_records"]:p[side+"_"+c]=g[c]
 p["actual_gap"]=right.points_complete-left.points_complete
 p["target"]=np.where(p.actual_gap.notna()&p.actual_gap.ne(0),p.actual_gap.gt(0).astype(float),np.nan)
 mean=(left.adp+right.adp)/2;p["price_band"]=pd.cut(mean,[-np.inf,48,96,np.inf],labels=["1-48","49-96","97+"]).astype(str)
 if mode!="train":
  for y,g in p.groupby("season"):
   ids=pd.concat([g.early_key,g.late_key]);assert not ids.duplicated().any()
 return p,left,right

def design(train,te,cols,model,med=None,sd=None):
 a,b=train;u,v=te
 if med is None:
  w=pd.concat([a,b])[cols].to_numpy(float)
  med=np.array([np.median(c[np.isfinite(c)]) if np.isfinite(c).any() else 0. for c in w.T])
  sd=np.maximum(np.where(np.isfinite(w),w,med).std(axis=0),1e-6)
 def base(l,r):
  def tr(x):
   z=x[cols].to_numpy(float);return np.column_stack([np.clip((np.where(np.isfinite(z),z,med)-med)/sd,-5,5),~np.isfinite(z)])
  d=tr(r)-tr(l)
  # Shared equation plus strongly-shrunk position/price interactions.
  # Position itself is identical in a pair and is not an independent effect.
  if model=="partial_pool":
   band=pd.cut((l.adp+r.adp)/2,[-np.inf,48,96,np.inf],labels=["1-48","49-96","97+"]).astype(str)
   d=np.column_stack([d,*[.30*d*l.position.eq(p).to_numpy()[:,None] for p in POS],*[.20*d*band.eq(k).to_numpy()[:,None] for k in ["1-48","49-96","97+"]]])
  return d
 return base(a,b),base(u,v)

def fit(tr,te,model):
 p,l,r=tr;q,u,v=te
 truth=p.target.notna();l=l[truth];r=r[truth];p=p[truth]
 cols=MODELS[model];a,b=design((l,r),(u,v),cols,model)
 y=p.target.astype(int).to_numpy();gap=p.actual_gap.to_numpy()
 # Mirror training pairs for symmetric raw probability and point differential.
 m=LogisticRegression(C=.15,fit_intercept=False,max_iter=1000,tol=1e-8).fit(np.r_[a,-a],np.r_[y,1-y])
 gain=Ridge(alpha=80,fit_intercept=False).fit(np.r_[a,-a],np.r_[gap,-gap])
 return m.predict_proba(b)[:,1],gain.predict(b)

def cal(prior,te):
 train=prior[prior.target.notna()]
 pp=np.clip(train.raw_prob.to_numpy(),.01,.99)
 def logit(p):return np.log(p/(1-p))
 # Reduce extreme probabilities with chronologically prior, out-of-sample predictions.
 if len(train)<15 or train.target.nunique()<2:return np.full(len(te),.5),np.zeros(len(te))
 m=LogisticRegression(C=.5,max_iter=1000).fit(logit(pp).reshape(-1,1),train.target.astype(int))
 r=Ridge(alpha=500).fit(train[["raw_gain"]],train.actual_gap)
 out=m.predict_proba(logit(np.clip(te.raw_prob.to_numpy(),.01,.99)).reshape(-1,1))[:,1]
 return out,r.predict(te[["raw_gain"]])

def stat(g,decision):
 # Mean PPR gain relative earlier-pick ADP on common complete-record comparisons.
 q=g[g.actual_gap.notna()];c=q[decision].astype(bool);d=q.actual_gap
 hit=((d.gt(0)&c)|(d.lt(0)&~c))
 return dict(attempts=len(g),resolved=len(q),ties=int(d.eq(0).sum()),overrides=int(c.sum()),
     wins=int((c&d.gt(0)).sum()),losses=int((c&d.lt(0)).sum()),accuracy=float(hit.sum()/d.ne(0).sum()) if d.ne(0).any() else None,
     total_gain=float(d.where(c,0).sum()),mean_gain=float(d.where(c,0).mean()) if len(q) else None,unresolved_overrides=int(g.loc[g.actual_gap.isna(),decision].sum()))

def score(g):
 q=g[g.target.notna()];p=q.cal_prob.to_numpy();y=q.target.to_numpy()
 return {"n":len(q),"brier":float(brier_score_loss(y,p)) if len(q) else None,"logloss":float(log_loss(y,p,labels=[0,1])) if len(q) else None,
         "avg_prob":float(p.mean()) if len(q) else None,"actual_rate":float(y.mean()) if len(q) else None,
         "forced":stat(g,"forced"),"gate":stat(g,"gate")}

def replay(x):
 raw=[]
 for y in range(2020,2026):
  tr=pool(x[x.season.lt(y)],"train")
  for offset in (0,1):
   te=pool(x[x.season.eq(y)],"eval",offset)
   for model in MODELS:
    q=te[0].copy();q["raw_prob"],q["raw_gain"]=fit(tr,te,model);q["model"]=model;q["offset"]=offset;raw.append(q)
  print("FIT",y,flush=True)
 pred=pd.concat(raw,ignore_index=True);calibrated=[]
 for y in range(2021,2026):
  for model in MODELS:
   tr=pred[pred.season.lt(y)&pred.model.eq(model)&pred.offset.eq(0)]
   te=pred[pred.season.eq(y)&pred.model.eq(model)].copy();te["cal_prob"],te["cal_gain"]=cal(tr,te)
   te["forced"]=te.cal_prob.ge(.5);te["gate"]=te.cal_prob.ge(GATE_P)&te.cal_gain.ge(GATE_GAIN)
   calibrated.append(te)
 calpred=pd.concat(calibrated,ignore_index=True)
 # Model-family selection per position/price uses only earlier calibrated OOS data;
 # shrink group loss toward pooled history, restrict to primary offset.
 choices=[];sel=[]
 for y in range(2022,2026):
  tr=calpred[calpred.season.lt(y)&calpred.offset.eq(0)&calpred.target.notna()].copy();tr["loss"]=(tr.cal_prob-tr.target)**2
  global_loss=tr.groupby("model").loss.mean()
  for (p,band),g in calpred[calpred.season.eq(y)].groupby(["position","price_band"]):
   sub=tr[tr.position.eq(p)&tr.price_band.eq(band)].groupby("model").loss.agg(["count","sum"])
   sm=(sub["sum"].reindex(global_loss.index,fill_value=0)+GROUP_PRIOR*global_loss)/(sub["count"].reindex(global_loss.index,fill_value=0)+GROUP_PRIOR)
   model=sm.idxmin();q=g[g.model.eq(model)].copy();q["selected_family"]=model;q["model"]="specialist"
   choices.append(dict(season=y,position=p,price_band=band,family=model,prior_scored=int(sub["count"].max()) if len(sub) else 0,prior_shrunk_brier=float(sm[model])))
   sel.append(q)
 specialist=pd.concat(sel,ignore_index=True)
 full=pd.concat([calpred[calpred.season.ge(2022)],specialist],ignore_index=True)
 full["adp"]=False
 return full,pd.DataFrame(choices)

def main(root):
 out=root/"fi_edge_context_specialists";out.mkdir(exist_ok=True)
 x,receipts,coverage=build(root)
 # Pair identities and all candidate feature columns are invariant to target outcome mutation.
 p,l,r=pool(x,"eval");q,u,v=pool(x.assign(points_complete=999999),"eval")
 cols=["key","season",*list(dict.fromkeys(sum(MODELS.values(),[])))]
 pd.testing.assert_frame_equal(l[cols],u[cols]);pd.testing.assert_frame_equal(r[cols],v[cols])
 full,choices=replay(x)
 report={}
 for (offset,model),g in full.groupby(["offset","model"]):
  report[f"offset{offset}/{model}"]={"overall":score(g),"by_position":{p:score(q) for p,q in g.groupby("position")},
    "by_price":{p:score(q) for p,q in g.groupby("price_band")},"by_year":{str(p):score(q) for p,q in g.groupby("season")}}
 control=full[full.model.eq("market")];adp={str(k):stat(g,"adp") for k,g in control.groupby("offset")}
 # Same comparison universe per model; calibration and selection never use evaluated outcomes.
 sizes=full.groupby(["offset","model"]).size().unstack();assert sizes.nunique(axis=1).eq(1).all()
 full.to_csv(out/"decisions.csv.gz",index=False,compression={"method":"gzip","mtime":0})
 choices.to_csv(out/"specialist-choices.csv",index=False)
 x.to_csv(out/"candidate-features-and-grades.csv.gz",index=False,compression={"method":"gzip","mtime":0})
 c={k:int(x[k].notna().sum()) for k in [*FORM,*ROLE,*SCHEME,*REDZONE,*INJURY]}
 summary=dict(experiment="FI-EDGE-012",status="DEVELOPMENT_NO_PROMOTION",source_digests=receipts,coverage=coverage,feature_coverage=c,
  player_rows=len(x),eval_years=list(range(2022,2026)),primary_gap=GAP,adp_limit=MAX_ADP,price_bands=["1-48","49-96","97+"],gate={"probability":GATE_P,"gain":GATE_GAIN},
  features=MODELS,control=adp,results=report,specialist_choices=json.loads(choices.to_json(orient="records")),mutation="PASS",
  limits=["2019–25 preseason ADP rows; grades W1–16 recorded complete totals only, unresolved comparisons retained; no imputed scores.",
  "Scheme, red-zone and injury features from preceding year's retrospective archives, not current preseason forecasts; no report row means unknown.",
  "QB hit/sack are team pass-protection proxies, not proven OL performance. Coach continuity is prior-year head coach only, no coordinator inference. PBP indicators revisable historical data.",
  "Player red-zone opportunity count combines target/rush/dropback records; shares relative to team red-zone plays, not individual causal contribution. Conditional per opportunity-record week.",
  "Inner training pairs overlap; primary and alternative evaluation use disjoint adjacent price pairings. These are not actual draft rooms. No independent claim from reused historical years.",
  "Platt and point-gain calibration fit on earlier raw out-of-sample primary-offset pairs, and specialist family selection uses earlier calibrated OOS loss shrunk to pooled history. Fixed gate; not a true 60% guarantee.",
  "No dated complete 2026 ADP, no 2026 draft value replay, no 2027 final rankings. Current-year depth, coaching change, line personnel, health clearance, weather forecasts absent."])
 (out/"summary.json").write_text(json.dumps(summary,indent=2,allow_nan=False)+"\n")
 for off in (0,1):
  print("CONTROL",off,adp[str(off)])
  for m in [*MODELS,"specialist"]:
   j=report[f"offset{off}/{m}"]["overall"]
   print(off,m,round(j["brier"],4),j["forced"]["mean_gain"],j["gate"]["overrides"],j["gate"]["wins"],j["gate"]["mean_gain"])
 print("SPECIALIST",choices.groupby("family").size().to_dict())
if __name__=="__main__":
 p=argparse.ArgumentParser();p.add_argument("--root",type=Path,default=Path("."));main(p.parse_args().root)
