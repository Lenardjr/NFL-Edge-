"""FI-EDGE-011 probability head development. Fixed W1-16 windows.
Run: python research/fi_edge_probability_engine.py --root <frozen phase008>.
No 2026 ADP inferred; 2026 is retrospective time-held-out for price-free heads.
2027 watchlist retains no-history/reserve players; no definitive health projection.
"""
from pathlib import Path
import argparse, hashlib, json, math
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, average_precision_score, log_loss, roc_auc_score
from itertools import combinations

POS=("QB","RB","WR","TE")
SEED=20270102
SOURCES={
"fi_draft_expanded/expanded_join.csv":"381aae73f45483b99dcf7aa44e5e7aea0b95bb16c496a6ba2fb5867aedc542e4",
"fi_draft_role/predictions.csv":"c59d6f8ba189eb4cedaaaf5251f947389daf1bf0d5fde10a63c06dff5fd00ce5",
"fi_draft_research/master.csv":"00e85500723eed7ba9fe241d434be348945ca876a70256219fab71d1cb86b49b",
"fi_scare_level/player-history.csv.gz":"d665fbca24c1c38ae66579efdbbb77034b640cec697a041023c81c373d3caac1",
"fi_scare_level/raw/roster_2026.csv":"8d38cdfed208d5bb3ecf84ed57dba447e3d9d65fa8002a202d376457fa05aba1",
"fi_scare_level/raw/schedule_current.csv":"11bde3b5ce3dfc96ff55e934331af0c4cea0b9cfeb9f52deff47c41564d7fc8c",
"fi_scare_level/raw/weekly_2026.csv":"ad773df97fd5370704cadddb81ae1b593087259b95d8ef9c451439c35f91e3c8",
}
POSITION=["is_QB","is_RB","is_WR","is_TE"]
LAST=POSITION+["last_records","last_scored","last_ppg","last_points","last_30rate","last_40rate"]
CAREER=LAST+["age","experience","weighted_ppg","best_qualified_ppg","earlier_ppg","earlier_records",
              "weighted_30rate","weighted_40rate","career_30","career_40","last_late_ppg","last_ppg_change",
              "prior2_available","prior3_available"]
ROLE=CAREER+["last_opp_pg","last_nontd_eff","last_td_eff","last_late_opp","last_role_change","last_role_share",
             "last_team_ppg","last_team_qbs","last_team_pass_sack_rate","last_team_rb_ypc"]
PRICE=["log_adp","log_pos_adp"]
DRAFT_CONTEXT=["own_trade","peer_departed_share","peer_arrived_share","draft_competition","log_pick"]
HEADS=("documented_top10","qualified_top10_ppg","recorded12","repeat30","four30","any40")
PRICE_HEADS=("value20","documented_top10","repeat30","four30","any40","recorded12")
FIXED_MODELS={"last":LAST,"career":CAREER,"context":ROLE}
PRICE_MODELS={"market":POSITION+PRICE,"price_career":CAREER+PRICE,"price_context":ROLE+PRICE+DRAFT_CONTEXT}

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def fixed(root,key):
 p=root/key; assert sha(p)==SOURCES[key], key; return pd.read_csv(p,low_memory=False)
def load(root):
 h=fixed(root,list(SOURCES)[3]);h=h[h.week.between(1,16)&h.pos.isin(POS)&h.season.between(2018,2026)].copy()
 assert not h.duplicated(["season","pid","week"]).any()
 a=fixed(root,list(SOURCES)[0]);a=a[a.season.between(2019,2025)&a.position.isin(POS)].copy()
 # Retain unresolved ADP identities explicitly; never label them as failures.
 a["key"]=a.pid.fillna("adp:"+a.player_id.astype(str));assert not a.duplicated(["season","key"]).any()
 role=fixed(root,list(SOURCES)[1]);role=role[["season","player_id"]+DRAFT_CONTEXT]
 a=a.merge(role,on=["season","player_id"],how="left",validate="one_to_one")
 master=fixed(root,list(SOURCES)[2]).dropna(subset=["gsis_id"]).set_index("gsis_id");assert master.index.is_unique
 sch=fixed(root,list(SOURCES)[5]);sch=sch[sch.game_type.eq("REG")&sch.week.between(1,16)&sch.season.between(2018,2026)]
 assert sch[["home_score","away_score"]].notna().all().all()
 r=fixed(root,list(SOURCES)[4]);r=r[r.game_type.eq("REG")&r.week.between(1,16)&r.position.isin(POS)&r.gsis_id.notna()].copy()
 old=json.loads((root/"fi_draft_research/summary.json").read_text());exp=json.loads((root/"fi_draft_expanded/summary.json").read_text())
 assert sha(root/"fi_draft_research/summary.json")=="ffef4703e3d056255edaada29a91a618f2954f75a5753d74567b514303247bdf"
 assert sha(root/"fi_draft_expanded/summary.json")=="db431d5179c5cb198cd4d95f1f5ddcb7e2f25649aa4667e3f9e525da53d7f78e"
 receipts=dict(SOURCES);ww=[]
 for y in range(2018,2027):
  n=f"weekly_{y}.csv";p=(root/"fi_draft_research" if y>=2021 else root/"fi_draft_expanded/raw_older")/n
  if y==2026:p=root/"fi_scare_level/raw/weekly_2026.csv";digest=SOURCES["fi_scare_level/raw/weekly_2026.csv"]
  else:digest=(old["receipts"] if y>=2021 else exp["new_receipts"])[n]["sha256"]
  assert sha(p)==digest;receipts[n]=digest
  q=pd.read_csv(p,usecols=["player_id","season","week","season_type","position","team","attempts","carries","targets","passing_tds","rushing_tds","receiving_tds","fantasy_points_ppr","sacks_suffered","rushing_yards"],low_memory=False)
  q=q[q.season_type.eq("REG")&q.week.between(1,16)&q.position.isin(POS)&q.player_id.notna()].copy()
  assert q.season.eq(y).all() and not q.duplicated(["player_id","week"]).any()
  ww.append(q)
 return h,a,master,sch,r,pd.concat(ww,ignore_index=True),receipts

def histories(h,w,sch):
 h=h.sort_values(["season","pid","week"]).copy();h["hit30"]=h.ppr.ge(30);h["hit40"]=h.ppr.ge(40)
 g=h.groupby(["season","pid"]).agg(name=("name","last"),pos=("pos","last"),team=("team","last"),records=("week","size"),
     scored=("ppr","count"),points=("ppr",lambda x:x.sum(min_count=1)),ppg=("ppr","mean"),n30=("hit30","sum"),n40=("hit40","sum"))
 g["rate30"]=g.n30/g.scored.replace(0,np.nan);g["rate40"]=g.n40/g.scored.replace(0,np.nan)
 early=h[h.week.lt(11)].groupby(["season","pid"]).ppr.agg(["mean","count"]);late=h[h.week.ge(11)].groupby(["season","pid"]).ppr.agg(["mean","count"])
 g["late_ppg"]=late["mean"].where(late["count"].ge(2))
 g["ppg_change"]=g.late_ppg-early["mean"].where(early["count"].ge(2))
 w=w.copy();w["opp"]=w.attempts+w.carries+w.targets;w["td"]=4*w.passing_tds+6*(w.rushing_tds+w.receiving_tds)
 w["non_td"]=w.fantasy_points_ppr-w.td
 denom=w.groupby(["season","week","team","position"]).opp.transform("sum");w["share"]=(w.opp/denom).where(denom.gt(0))
 wg=w.groupby(["season","player_id"]).agg(opp=("opp","sum"),opp_pg=("opp","mean"),nontd=("non_td","sum"),td=("td","sum"),role_share=("share","mean"))
 wg["nontd_eff"]=wg.nontd/wg.opp.where(wg.opp.ge(15));wg["td_eff"]=wg.td/wg.opp.where(wg.opp.ge(15))
 wlate=w[w.week.ge(11)].groupby(["season","player_id"]).opp.agg(["mean","count"]);wearly=w[w.week.lt(11)].groupby(["season","player_id"]).opp.agg(["mean","count"])
 wg["late_opp"]=wlate["mean"].where(wlate["count"].ge(2));wg["role_change"]=wg.late_opp-wearly["mean"].where(wearly["count"].ge(2))
 wg.index.names=["season","pid"];g=g.join(wg[["opp_pg","nontd_eff","td_eff","role_share","late_opp","role_change"]])
 teams=[]
 for side in ("home","away"):
  teams.append(pd.DataFrame(dict(season=sch.season,team=sch[side+"_team"],points=sch[side+"_score"],qb=sch[side+"_qb_id"])))
 t=pd.concat(teams).groupby(["season","team"]).agg(team_ppg=("points","mean"),team_qbs=("qb","nunique"))
 qb=w[w.position.eq("QB")].groupby(["season","team"]).agg(attempts=("attempts","sum"),sacks=("sacks_suffered","sum"))
 t["team_pass_sack_rate"]=qb.sacks/(qb.sacks+qb.attempts)
 rb=w[w.position.eq("RB")].groupby(["season","team"]).agg(c=("carries","sum"),y=("rushing_yards","sum"));t["team_rb_ypc"]=rb.y/rb.c
 g=g.reset_index().join(t,on=["season","team"])
 # Recorded total rank across the entire observed skill pool (not just draftees).
 g["rank"]=g.groupby(["season","pos"]).points.rank(method="min",ascending=False)
 g["qualified_ppg"]=g.ppg.where(g.scored.ge(6)&g.scored.eq(g.records))
 g["ppg_rank"]=g.groupby(["season","pos"]).qualified_ppg.rank(method="min",ascending=False)
 return g

def candidate_history(g,y):
 # Only players documented during one of the two previous years.
 q=g[g.season.between(y-2,y-1)].sort_values("season").drop_duplicates("pid",keep="last")
 return q[["pid","name","pos"]].rename(columns={"pid":"key","pos":"position"}).assign(season=y)

def features(c,g,master,y):
 assert c.season.eq(y).all()
 past=g[g.season.lt(y)].set_index(["pid","season"])
 names=["records","scored","ppg","points","rate30","rate40","late_ppg","ppg_change","opp_pg","nontd_eff","td_eff","late_opp","role_change","role_share","team_ppg","team_qbs","team_pass_sack_rate","team_rb_ypc"]
 out=[]
 for row in c.itertuples():
  prev=past.reindex([(row.key,y-i) for i in (1,2,3)])
  prev=prev.where(prev.pos.eq(row.position),np.nan);one=prev.iloc[0];older=prev.iloc[1:]
  sw=np.array([1,.65,.4])*prev.scored.fillna(0).to_numpy(float)
  def weighted(field):
   x=prev[field].to_numpy(float);m=np.isfinite(x)&(sw>0)
   return float(np.average(x[m],weights=sw[m])) if m.any() else np.nan
  birth=master.birth_date.get(row.key,np.nan);birth=pd.to_datetime(birth,errors="coerce")
  debut=master.rookie_season.get(row.key,np.nan)
  f={k:float(row.position==k[3:]) for k in POSITION};f.update({"last_"+k:one[k] for k in names})
  # Aliases in fixed feature list denote observed rates, not subjective grade.
  f.update(last_30rate=one.rate30,last_40rate=one.rate40,
   age=(pd.Timestamp(f"{y}-09-01")-birth).days/365.2425 if pd.notna(birth) else np.nan,
   experience=float(y-debut) if pd.notna(debut) and debut<=y else np.nan,
   weighted_ppg=weighted("ppg"),best_qualified_ppg=prev.ppg.where(prev.scored.ge(6)).max(),
   earlier_ppg=older.ppg.where(older.scored.ge(6)).max(),earlier_records=older.records.max(),
   weighted_30rate=weighted("rate30"),weighted_40rate=weighted("rate40"),
   career_30=prev.n30.sum(min_count=1),career_40=prev.n40.sum(min_count=1),
   prior2_available=float(pd.notna(prev.iloc[1].records)),prior3_available=float(pd.notna(prev.iloc[2].records)))
  out.append(f)
 return pd.concat([c.reset_index(drop=True),pd.DataFrame(out)],axis=1)

def labels(c,g,y):
 # NO current-season information enters features. Events with no observed
 # record are explicit documented-event misses, not imputed zero fantasy points.
 z=c[["key","position","season"]].merge(g[g.season.eq(y)],left_on=["key","position","season"],right_on=["pid","pos","season"],how="left",validate="one_to_one")
 matched=~z.key.str.startswith("adp:")
 for k,event in {"documented_top10":z["rank"].le(10),"recorded12":z.records.ge(12),"repeat30":z.n30.ge(2),"four30":z.n30.ge(4),"any40":z.n40.ge(1)}.items():
  z[k]=np.where(matched,event.astype(float),np.nan)
 # PPG label conditional on six complete scored records.
 z["qualified_top10_ppg"]=np.where(z.ppg_rank.notna(),z.ppg_rank.le(10).astype(float),np.nan)
 z["points_complete"]=z.points.where(z.records.eq(z.scored)&z.scored.gt(0))
 return z[["key","season",*HEADS,"points_complete","rank","ppg_rank","records","scored","n30","n40"]]

def scale(train,test,cols):
 a=train[cols].to_numpy(float);b=test[cols].to_numpy(float)
 m=np.array([np.median(x[np.isfinite(x)]) if np.isfinite(x).any() else 0 for x in a.T])
 x=np.where(np.isfinite(a),a,m);sd=np.maximum(x.std(axis=0),1e-6)
 def design(z):return np.column_stack([np.clip((np.where(np.isfinite(z),z,m)-m)/sd,-5,5),~np.isfinite(z)])
 return design(a),design(b),m,sd
def estimate(tr,te,target,cols):
 tr=tr[tr[target].notna()];assert len(tr)>10 and tr.season.max()<te.season.min()
 a,b,med,sd=scale(tr,te,cols);y=tr[target].astype(int)
 if y.nunique()<2:
  p=(y.sum()+1)/(len(y)+2);return np.repeat(p,len(te)),dict(n=len(y),constant=float(p))
 mod=LogisticRegression(C=.25,solver="lbfgs",max_iter=1000,tol=1e-8).fit(a,y)
 p=mod.predict_proba(b)[:,1]
 return p,dict(n=len(y),events=int(y.sum()),intercept=float(mod.intercept_[0]),features=cols+["missing_"+x for x in cols],median=med.tolist(),scale=sd.tolist(),coefficients=mod.coef_[0].tolist())

def game_estimate(tr,te,count,cols):
 # Binomial event likelihood of a random recorded, scored week, conditional on a scored week.
 # Two weighted observations per player-season, not duplicate independence claims.
 tr=tr[tr.scored.gt(0)].copy()
 assert tr.season.max()<te.season.min()
 a,b,med,sd=scale(tr,te,cols)
 wins=tr[count].to_numpy(float);n=tr.scored.to_numpy(float)
 assert (wins<=n).all()
 m=LogisticRegression(C=.25,solver="lbfgs",max_iter=1000,tol=1e-8).fit(np.r_[a,a],np.r_[np.ones(len(a)),np.zeros(len(a))],sample_weight=np.r_[wins,n-wins])
 return m.predict_proba(b)[:,1],dict(n=len(a),scored_weeks=int(n.sum()),events=int(wins.sum()),intercept=float(m.intercept_[0]),
   features=cols+["missing_"+k for k in cols],median=med.tolist(),scale=sd.tolist(),coefficients=m.coef_[0].tolist())

def game_metrics(q,col,count):
 z=q[q.scored.gt(0)];n=z.scored.to_numpy(float);k=z[count].to_numpy(float);p=z[col].to_numpy(float)
 return dict(n_players=len(z),scored_weeks=int(n.sum()),events=int(k.sum()),brier=float((k*(1-p)**2+(n-k)*p**2).sum()/n.sum()),
             mean_probability=float(n@p/n.sum()),observed_rate=float(k.sum()/n.sum()))

def metrics(y,p):
 q=np.isfinite(y);y=np.asarray(y)[q];p=np.asarray(p)[q];assert len(y)>0
 return dict(n=len(y),events=int(y.sum()),brier=float(brier_score_loss(y,p)),logloss=float(log_loss(y,p,labels=[0,1])),
   average_precision=float(average_precision_score(y,p)) if y.sum()>0 else None,auc=float(roc_auc_score(y,p)) if len(np.unique(y))==2 else None,
   mean_probability=float(p.mean()),observed_rate=float(y.mean()))

def price_expectation(train,p,r):
 # Earlier annual totals only, kernel over position rank; no target-year price/score fitting.
 q=train[train.position.eq(p)&train.points_complete.notna()]
 if len(q)<10:return np.nan
 w=np.exp(-abs(q.position_rank.to_numpy(float)-r)/5)
 return float(w@q.points_complete/w.sum()) if w.sum()>0 else np.nan

def market_labels(pan):
 out=[]
 for y in range(2020,2026):
  q=pan[pan.season.eq(y)].copy();tr=pan[pan.season.lt(y)]
  q["expected_at_price"]=[price_expectation(tr,r.position,r.position_rank) for r in q.itertuples()]
  q["value20"]=np.where(q.points_complete.notna()&q.expected_at_price.notna(),q.points_complete.ge(q.expected_at_price+20).astype(float),np.nan)
  out.append(q)
 return pd.concat(out,ignore_index=True)

def pairs(q):
 # Same-position, <=24 overall ADP picks apart, two complete-score candidates.
 q=q[q.points_complete.notna()].reset_index(drop=True);a=[];b=[]
 for _,z in q.groupby(["season","position"]):
  for i,j in combinations(z.index,2):
   if abs(q.at[i,"adp"]-q.at[j,"adp"])<=24 and q.at[i,"points_complete"]!=q.at[j,"points_complete"]:
    a.append(i);b.append(j)
 return q,np.array(a,int),np.array(b,int)
def pair_fit(tr,te,cols):
 a,ia,ja=pairs(tr);b,ib,jb=pairs(te)
 x,z,med,sd=scale(a,b,cols);d=x[ia]-x[ja];e=z[ib]-z[jb]
 y=(a.points_complete.to_numpy()[ia]>a.points_complete.to_numpy()[ja]).astype(int)
 actual=(b.points_complete.to_numpy()[ib]>b.points_complete.to_numpy()[jb]).astype(int)
 m=LogisticRegression(C=.25,fit_intercept=False,max_iter=1000,tol=1e-8).fit(np.r_[d,-d],np.r_[y,1-y])
 p=m.predict_proba(e)[:,1];assert np.allclose(p+m.predict_proba(-e)[:,1],1)
 out=pd.DataFrame(dict(season=b.season.to_numpy()[ib],position=b.position.to_numpy()[ib],a=b.name.to_numpy()[ib],b=b.name.to_numpy()[jb],
    actual_a=actual,p_a=p,adp_a=b.adp.to_numpy()[ib],adp_b=b.adp.to_numpy()[jb],points_a=b.points_complete.to_numpy()[ib],points_b=b.points_complete.to_numpy()[jb]))
 return out,dict(features=cols+["missing_"+k for k in cols],median=med.tolist(),scale=sd.tolist(),coefficients=m.coef_[0].tolist(),prior_pairs=len(y))

def main(root):
 out=root/"fi_edge_probability_engine";out.mkdir(exist_ok=True)
 h,a,bio,sch,roster,w,receipts=load(root);hist=histories(h,w,sch)
 draft=[];returning=[]
 for y in range(2019,2027):
  c=candidate_history(hist,y)
  f=features(c,hist,bio,y);f=f.merge(labels(c,hist,y),on=["key","season"],validate="one_to_one")
  returning.append(f)
  if y<=2025:
   cd=a[a.season.eq(y)][["key","name","position","season","adp","position_rank",*DRAFT_CONTEXT]].copy()
   cd["log_adp"]=np.log(cd.adp);cd["log_pos_adp"]=np.log(cd.position_rank)
   d=features(cd,hist,bio,y)
   draft.append(d.merge(labels(cd,hist,y),on=["key","season"],validate="one_to_one"))
 # Explicit target-year mutation test; point/record/role labels cannot change inputs.
 y=2026;c=candidate_history(hist,y);fake=hist.copy();fake.loc[fake.season.eq(y),["points","ppg","records","opp_pg","rank"]]=999999
 pd.testing.assert_frame_equal(features(c,hist,bio,y),features(c,fake,bio,y))
 ret=pd.concat(returning,ignore_index=True);draft=market_labels(pd.concat(draft,ignore_index=True))
 result={};ledger=[];coeff={}
 for panel,models,heads,years in [(ret,FIXED_MODELS,HEADS,range(2022,2027)),(draft,PRICE_MODELS,PRICE_HEADS,range(2022,2026))]:
  kind="returning" if panel is ret else "draft"
  result[kind]={}
  for target in heads:
   rows=[]
   for y in years:
    tr=panel[panel.season.lt(y)];te=panel[panel.season.eq(y)]
    q=te[["key","name","season","position",target]].rename(columns={target:"event"}).copy()
    for model,cols in models.items():
     q[model],record=estimate(tr,te,target,cols)
     coeff[f"{kind}/{target}/{model}/{y}"]=record
    # Simple train-base-rate benchmark.
    q["base_rate"]=tr[target].mean()
    rows.append(q)
   q=pd.concat(rows,ignore_index=True);q["head"]=target;q["universe"]=kind;ledger.append(q)
   result[kind][target]={str(y):{model:metrics(g.event,g[model]) for model in [*models,"base_rate"]} for y,g in q.groupby("season")}
   qold=q[q.season.le(2025)];result[kind][target]["2022-25"]={model:metrics(qold.event,qold[model]) for model in [*models,"base_rate"]}
 game_results={};game_ledger=[]
 for head,count in [("game30","n30"),("game40","n40")]:
  rows=[]
  for y in range(2022,2027):
   tr=ret[ret.season.lt(y)];te=ret[ret.season.eq(y)]
   q=te[["key","name","season","position","scored",count]].copy()
   for model,cols in FIXED_MODELS.items():
    q[model],record=game_estimate(tr,te,count,cols)
    coeff[f"returning/{head}/{model}/{y}"]=record
   q["base_rate"]=tr[count].sum()/tr.scored.sum()
   rows.append(q)
  q=pd.concat(rows,ignore_index=True);q["head"]=head;game_ledger.append(q)
  game_results[head]={str(y):{model:game_metrics(g,model,count) for model in [*FIXED_MODELS,"base_rate"]} for y,g in q.groupby("season")}
  game_results[head]["2022-25"]={model:game_metrics(q[q.season.le(2025)],model,count) for model in [*FIXED_MODELS,"base_rate"]}
 # Choose a head only on development (2022-25), lock that choice for 2026 diagnostics.
 # All variants retained. The choice is retrospective, not a preregistered independent test.
 selection={head:min(FIXED_MODELS,key=lambda m:ys["2022-25"][m]["brier"]) for head,ys in {**result["returning"],**game_results}.items()}
 pd.concat(game_ledger,ignore_index=True).to_csv(out/"conditional-game-ledger.csv.gz",index=False,compression={"method":"gzip","mtime":0})
 pairsout=[];paircomp={}
 for y in range(2022,2026):
  tr=draft[draft.season.lt(y)];te=draft[draft.season.eq(y)]
  for model,cols in PRICE_MODELS.items():
   q,rec=pair_fit(tr,te,cols);q["model"]=model;pairsout.append(q);coeff[f"pair/{model}/{y}"]=rec
 pairsout=pd.concat(pairsout,ignore_index=True)
 for model,g in pairsout.groupby("model"):
  chosen=np.where(g.p_a>=.5,g.points_a,g.points_b);adp=np.where(g.adp_a<g.adp_b,g.points_a,g.points_b)
  paircomp[model]={**metrics(g.actual_a,g.p_a),"accuracy":float((g.p_a.ge(.5)==g.actual_a).mean()),
    "adp_accuracy":float(((g.adp_a<g.adp_b)==g.actual_a).mean()),"mean_points_vs_earlier_adp":float((chosen-adp).mean()),
    "score_coverage":"pairs with both complete recorded totals; overlapping pairs, not independent or simulated draft seats"}
 # 2027: all 2026 rostered Q/R/W/T IDs, plus prior two-year documented pool.
 # Latest 2026 roster snapshot is not a 2027 depth chart.
 prior=candidate_history(hist,2027);r=roster.sort_values("week").drop_duplicates("gsis_id",keep="last")
 r=r[["gsis_id","full_name","position","team","status","status_description_abbr","week"]].rename(columns={"gsis_id":"key","full_name":"roster_name","team":"last_roster_team","status":"last_roster_status","week":"last_roster_week"})
 # Prefer current listed roster position; do not conflate with target-season roster.
 u=r.merge(prior[["key","name","position"]],on="key",how="outer",suffixes=("","_prior"),validate="one_to_one")
 u["position"]=u.position.fillna(u.position_prior);u["name"]=u.roster_name.fillna(u.name);u["season"]=2027
 u=u[u.position.isin(POS)].copy()
 u=features(u,hist,bio,2027)
 eligible=u.key.isin(prior.key)&(u.weighted_ppg.notna())
 u["model_support"]=np.where(eligible,"returning_history","unscored_insufficient_history")
 for head in (*HEADS,"game30","game40"):
  for model,cols in FIXED_MODELS.items():
   col=f"{head}_{model}";u[col]=np.nan
   if head.startswith("game"):
    p,rec=game_estimate(ret,u.loc[eligible],"n"+head[4:],cols)
   else:p,rec=estimate(ret,u.loc[eligible],head,cols)
   u.loc[eligible,col]=p;coeff[f"watchlist/{head}/{model}/2027"]=rec
  u[head]=u[f"{head}_{selection[head]}"]
 # Projection coherence: four 30+ games implies two; a 40+ scored game implies 30+.
 # Preserve raw head scores for audit; cap only displayed selected forecast.
 nested_violations={"four30":int(u.four30.gt(u.repeat30).sum()),"game40":int(u.game40.gt(u.game30).sum())}
 u["four30"]=np.minimum(u.four30,u.repeat30);u["game40"]=np.minimum(u.game40,u.game30)
 # Explicitly no ADP, no draft value or pair probability for 2027.
 u.to_csv(out/"watchlist-2027.csv.gz",index=False,compression={"method":"gzip","mtime":0})
 pd.concat(ledger,ignore_index=True).to_csv(out/"prediction-ledger.csv.gz",index=False,compression={"method":"gzip","mtime":0})
 pairsout.to_csv(out/"pair-ledger.csv.gz",index=False,compression={"method":"gzip","mtime":0})
 (out/"coefficients.json").write_text(json.dumps(coeff,allow_nan=False,separators=(",",":"))+"\n")
 sample=u[u.name.str.contains("Achane|Chuba Hubbard|Chase Brown|Blake Corum",case=False,regex=True,na=False)][["key","name","position","last_roster_status","last_roster_team","last_roster_week","last_records","last_ppg","earlier_ppg","weighted_ppg","career_30","career_40","model_support",*HEADS,"game30","game40"]]
 def records(q):return json.loads(q.to_json(orient="records"))
 ach=hist[hist.name.str.contains("Achane",case=False,na=False)][["season","name","records","scored","points","ppg","n30","n40"]]
 summary=dict(experiment="FI-EDGE-011",status="DEVELOPMENT_NOT_PROMOTED",window="weeks 1-16",sources=receipts,returning_rows=int(len(ret)),draft_rows=len(draft),
   draft_unresolved=int(draft.key.str.startswith("adp:").sum()),returning_latest_2026=int(ret.season.eq(2026).sum()),
   watchlist_rows=len(u),rostered=int(u.last_roster_week.notna().sum()),watchlist_scored=int(eligible.sum()),watchlist_unscored=int((~eligible).sum()),
   results=result,conditional_game_results=game_results,development_selected_heads=selection,nested_violations_before_watchlist_cap=nested_violations,pairs=paircomp,case_examples=records(sample),achane_history=records(ach),target_year_mutation="PASS",
   limits=["All targets except conditional qualified PPG and price-value refer to documented outcomes; no zero point imputation. Missing scores can hide hits and alter recorded point ranks.",
   "recorded12 is a participation documentation endpoint, NOT probability of medical fitness or injury.",
   "qualified top10 PPG is conditional on at least six fully scored records, not joint top10 total probability.",
   "game30/game40 quantify a random documented scored week, not unconditional weekly availability or medical clearance. Missing scored weeks excluded.",
   "Value20 is a price benchmark event conditional on complete scoring and matched identity. Pairwise outcomes use overlapping complete-score pairs.",
   "2026 has no verified complete preseason ADP; no 2026 value/pair replay. 2026 returning cohort is dated outside training but already discussed.",
   "2027 roster candidates are 2026 snapshots and historical returnees, not verified 2027 roster or draft availability. No-history candidates retained without fabricated probabilities.",
   "Historical role proxy covers dated trades and draft competition, not free agency/current-year depth. Prior team scoring/quarterback/sack/yardage features are not causal estimates or current team forecasts.",
   "No line personnel, coordinator, forecast weather, college, injury diagnosis or rehab features validated here. No claim of improvement until out-of-sample and prospective evaluation."])
 (out/"summary.json").write_text(json.dumps(summary,indent=2,allow_nan=False)+"\n")
 print("WATCHLIST",len(u),int(eligible.sum()),len(ret),"DRAFT",len(draft))
 for kind in result:
  for head,year in result[kind].items():
   print(kind,head,"2022-25",{k:round(v["brier"],4) for k,v in year["2022-25"].items()},"2026",{k:round(v["brier"],4) for k,v in year.get("2026",{}).items()})
 print("PAIRS",paircomp);print("GAME HEADS",game_results["game30"]["2022-25"],game_results["game40"]["2022-25"]);print("SELECTED",selection,nested_violations);print(sample.to_string(index=False))
if __name__=="__main__":
 p=argparse.ArgumentParser();p.add_argument("--root",type=Path,default=Path("."));main(p.parse_args().root)
