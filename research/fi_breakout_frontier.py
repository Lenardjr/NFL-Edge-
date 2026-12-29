"""FI-EDGE-001: pre-registered role/efficiency/capital frontier, 2018–2025.
Historical scouting research, not ownership, availability, or live recommendations.
Fixed 2025 chronological replication; earlier seasons reused in prior experiments.
"""
from pathlib import Path
from collections import defaultdict
import argparse, json, hashlib, os
import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score, brier_score_loss, log_loss
import fi_season_replay as sr
import fi_draft_decisions as draft
import fi_season_continuity_v2 as v2
import fi_season_acquisition as aq
from fi_player_scouting import team

YEARS=range(2018,2026);EVAL=range(2021,2026);POS=("RB","WR","TE")
START={"RB":12.,"WR":12.,"TE":10.};SPIKE={"RB":18.,"WR":18.,"TE":15.}
WEEKS=range(5,13);K=3;COOLDOWN=3;MAIN="full"
BASE=["rb","te","ppr2","ppr4","last_ppr","old_ppr","records2","records4","games3","last_gap"]
MARKET=BASE+["adp_log","market_known"]
ROLE=MARKET+["carry2","target2","opp2","opp4","opp_change","opp_floor","share2","share_change","peer_share2","teammate_opp_change","same_team4"]
EFF=ROLE+["non_td_eff","td_ppr2","air_yards_per_target","yards_per_carry","ppr_change","td_fraction"]
FULL=EFF+["age","experience","draft_pick_log","drafted_known"]
MODELS={"recent":BASE,"market_recent":MARKET,"role":ROLE,"efficiency":EFF,"full":FULL}
RAW_REQUIRED=["player_id","player_display_name","position","week","team","fantasy_points_ppr","carries","targets","receiving_air_yards","rushing_yards","rushing_tds","receiving_tds"]
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def cleanjson(x):
    if isinstance(x,dict):return {str(k):cleanjson(v) for k,v in x.items()}
    if isinstance(x,(list,tuple)):return [cleanjson(v) for v in x]
    if isinstance(x,(np.integer,)):return int(x)
    if isinstance(x,(float,np.floating)):return float(x) if np.isfinite(x) else None
    if isinstance(x,np.bool_):return bool(x)
    return x
def prepare(raw):
    z=raw.loc[raw.position.isin(POS),RAW_REQUIRED].copy()
    z["pid"]=z.player_id.astype(str);z["team"]=z.team.map(team)
    z["opp"]=.65*z.carries+1.5*z.targets
    z["td_ppr"]=6*(z.rushing_tds+z.receiving_tds)
    z["non_td"]=z.fantasy_points_ppr-z.td_ppr
    z["air"]=pd.to_numeric(z.receiving_air_yards,errors="coerce")
    den=z.groupby(["week","team","position"],dropna=False).opp.transform("sum")
    z["share"]=(z.opp/den).where(den.gt(0)&z.team.notna())
    z["peer_opp"]=(den-z.opp).where(z.team.notna())
    assert not z.duplicated(["week","pid"]).any()
    return z.sort_values(["week","pid"]).reset_index(drop=True)
def mean(rows,k):
    a=np.array([r[k] for r in rows],dtype=float)
    return float(np.mean(a[np.isfinite(a)])) if np.isfinite(a).any() else np.nan
def ratio(rows,n,d,min_d):
    x=np.array([r[n] for r in rows],float);y=np.array([r[d] for r in rows],float)
    ok=np.isfinite(x)&np.isfinite(y)
    return float(x[ok].sum()/y[ok].sum()) if y[ok].sum()>=min_d else np.nan
def attrs(bio,adp,p,y,cutoff):
    b=bio.get(p,{})
    birth=b.get("birth_date")
    age=cutoff.year-birth.year-int((cutoff.month,cutoff.day)<(birth.month,birth.day)) if pd.notna(birth) else np.nan
    rookie=b.get("rookie_season",np.nan)
    experience=y-rookie if pd.notna(rookie) and rookie<=y else np.nan
    dp=b.get("draft_pick",np.nan);dy=b.get("draft_year",np.nan)
    known=int(pd.notna(dp) and dp>0 and pd.notna(dy) and dy<=y)
    val=adp.get((y,p),np.nan)
    return dict(age=age,experience=experience,draft_pick_log=np.log1p(dp) if known else np.nan,drafted_known=known,
      adp_log=np.log1p(val) if pd.notna(val) else np.nan,market_known=int(pd.notna(val)))
def features(hist,w,y,game,cutoff,bio,adp):
    """Prior-only by construction; never use target or later game rows."""
    rows=[]
    for p,allrows in hist.items():
        h=[r for r in allrows if w-4<=r["week"]<w]
        if len(h)<2:continue
        h=sorted(h,key=lambda r:r["week"])
        last=h[-1];pos=last["position"];t=last["team"];lastw=last["week"]
        if pos not in POS or any(r["position"]!=pos for r in h):continue
        if not (lastw==w-1 or (lastw==w-2 and t and (w-1,t) not in game)):continue
        if not t:continue
        recent=[r for r in h if r["week"]>=w-2];old=[r for r in h if r["week"]<w-2]
        before=[r for r in h if r["week"]<lastw]
        if recent and max(r["fantasy_points_ppr"] for r in recent)<START[pos]:
            cohort="emerging"
        elif lastw==w-1 and last["fantasy_points_ppr"]>=SPIKE[pos] and len(before)>=2 and max(r["fantasy_points_ppr"] for r in before)<START[pos]:
            cohort="spike"
        else:continue
        # Explicitly no assumed free ownership. Only last observed team as schedule proxy.
        games3=sum((j,t) in game for j in range(w,w+3))
        if games3<2:continue
        sr2=[r for r in recent if r["team"]==t];so2=[r for r in old if r["team"]==t]
        same4=int(all(r["team"]==t for r in h))
        ppr2=mean(recent,"fantasy_points_ppr");ppr4=mean(h,"fantasy_points_ppr");oldp=mean(old,"fantasy_points_ppr")
        # Missing weeks are not silently interpreted as zero opportunities.
        comparable=len(recent)==2 and len(old)==2
        sharecomp=comparable and len(sr2)==2 and len(so2)==2
        opp2=mean(recent,"opp");opp4=mean(h,"opp");oppold=mean(old,"opp")
        tdp=mean(recent,"td_ppr")
        x=dict(season=y,week=w,cutoff=cutoff.isoformat(),pid=p,name=last["player_display_name"],position=pos,team=t,cohort=cohort,
          rb=int(pos=="RB"),te=int(pos=="TE"),ppr2=ppr2,ppr4=ppr4,last_ppr=last["fantasy_points_ppr"],old_ppr=oldp,
          records2=len(recent),records4=len(h),games3=games3,last_gap=w-1-lastw,
          carry2=mean(recent,"carries"),target2=mean(recent,"targets"),opp2=opp2,opp4=opp4,
          opp_change=opp2-oppold if comparable else np.nan,opp_floor=min(r["opp"] for r in recent) if len(recent)==2 else np.nan,
          share2=mean(sr2,"share"),share_change=mean(sr2,"share")-mean(so2,"share") if sharecomp else np.nan,
          peer_share2=1-mean(sr2,"share") if sr2 else np.nan,
          teammate_opp_change=mean(sr2,"peer_opp")-mean(so2,"peer_opp") if sharecomp else np.nan,same_team4=same4,
          non_td_eff=ratio(h,"non_td","opp",5),td_ppr2=tdp,air_yards_per_target=ratio(h,"air","targets",3),
          yards_per_carry=ratio(h,"rushing_yards","carries",5),
          ppr_change=ppr2-oldp if comparable else np.nan,td_fraction=tdp/max(ppr2,1.) if np.isfinite(tdp) and np.isfinite(ppr2) else np.nan,
          max_source_week=lastw,**attrs(bio,adp,p,y,cutoff))
        rows.append(x)
    return rows
def outcomes(z,w,pos,obs,p):
    a=[obs.get((j,p),np.nan) for j in range(w,w+3)]
    observed=sum(np.isfinite(x) for x in a)
    hits=[w+i for i,x in enumerate(a) if np.isfinite(x) and x>=START[pos]]
    documented=int(len(hits)>=2)
    unresolved=int(not documented and len(hits)+(3-observed)>=2)
    # A strict early catch is scored only if the immediate week is observed BELOW
    # threshold and both subsequent weeks are starter-level.
    strict=int(documented and np.isfinite(a[0]) and a[0]<START[pos] and len(hits)==2 and hits[0]>w)
    return dict(actual0=a[0],actual1=a[1],actual2=a[2],documented=documented,unresolved=unresolved,
      recorded_outcomes=observed,first_hit=hits[0] if hits else np.nan,second_hit=hits[1] if len(hits)>=2 else np.nan,strict_early=strict,
      resolved_nondurable=int(not documented and not unresolved))
def build_year(raw,y,schedule,bio,adp):
    z=prepare(raw);game,first=v2.kickoff_index(schedule,y)
    hist=defaultdict(list);obs={(int(r.week),r.pid):float(r.fantasy_points_ppr) for r in z.itertuples()};allrows=[]
    for w in range(1,15):
        if w in WEEKS:
            cutoff=aq.waiver_cutoff(first[w])
            prior=max(t for (wk,_),t in game.items() if wk==w-1)
            if prior+pd.Timedelta(hours=6)<=cutoff:
                f=features(hist,w,y,game,cutoff,bio,adp)
                # Mutation check per decision: adding arbitrary future rows to history cannot change features.
                if w==8:
                    future=defaultdict(list,{p:list(q) for p,q in hist.items()})
                    for p,rows in future.items():
                        v=rows[-1].copy();v["week"]=w;v["fantasy_points_ppr"]=99999.;v["opp"]=99999.;rows.append(v)
                    pd.testing.assert_frame_equal(pd.DataFrame(f),pd.DataFrame(features(future,w,y,game,cutoff,bio,adp)))
                for x in f:allrows.append({**x,**outcomes(z,w,x["position"],obs,x["pid"])})
        for x in z[z.week.eq(w)].to_dict("records"):hist[x["pid"]].append(x)
    return pd.DataFrame(allrows)
def estimator():return make_pipeline(SimpleImputer(strategy="median",add_indicator=True,keep_empty_features=True),StandardScaler(),LogisticRegression(C=1.,max_iter=2000,random_state=0))
def grade(g,m):
    if not len(g):return {}
    y=g.documented;v=g[m]
    return dict(n=len(g),hits=int(y.sum()),unresolved=int(g.unresolved.sum()),base_rate=float(y.mean()),mean_score=float(v.mean()),
      brier=float(brier_score_loss(y,v)),logloss=float(log_loss(y,v,labels=[0,1])),
      ap=float(average_precision_score(y,v)) if y.sum() else None,auc=float(roc_auc_score(y,v)) if y.nunique()==2 else None)
def score(frame):
    out=[];fits=[];coeffs=[]
    for cohort,z in frame.groupby("cohort"):
        for y in EVAL:
            tr=z[z.season.lt(y)];te=z[z.season.eq(y)].copy()
            assert tr.season.max()<te.season.min() and tr.documented.nunique()==2
            for m,cols in MODELS.items():
                est=estimator();est.fit(tr[cols],tr.documented)
                te[m]=est.predict_proba(te[cols])[:,1]
                assert np.isfinite(te[m]).all()
                if y==2025:
                    names=est[0].get_feature_names_out(cols);weights=est[-1].coef_[0]
                    coeffs += [dict(cohort=cohort,model=m,feature=n,standardized_coefficient=float(v)) for n,v in zip(names,weights)]
            te["prior_rate"]=te.position.map(tr.groupby("position").documented.mean())
            # Non-probabilistic frozen benchmark. No fit on evaluation outcomes.
            te["opportunity"]=.65*te.opp2+.35*te.opp_floor.fillna(te.opp2)
            fits.append(dict(cohort=cohort,season=y,train_years=sorted(tr.season.unique()),train_n=len(tr),train_hits=int(tr.documented.sum()),test_n=len(te)))
            out.append(te)
    return pd.concat(out,ignore_index=True),fits,pd.DataFrame(coeffs)
def shortlist(g,method,mode="high"):
    rows=[]
    for (cohort,y),z in g.groupby(["cohort","season"]):
        last={}
        for (w,pos),grp in z.groupby(["week","position"],sort=True):
            avail=grp[grp.pid.map(lambda p:w-last.get(p,-100)>=COOLDOWN)]
            h=avail.sort_values([method,"pid"],ascending=[mode=="low",True]).head(K)
            for r in h.to_dict("records"):
                last[r["pid"]]=w;rows.append({**r,"policy":method,"mode":mode})
    return pd.DataFrame(rows)
def alert_grade(q):
    if not len(q):return {}
    hits=q[q.documented.eq(1)];resolved=q[q.unresolved.eq(0)]
    events=hits[["season","pid","first_hit","second_hit"]].drop_duplicates()
    return dict(alerts=len(q),hits=len(hits),unresolved=int(q.unresolved.sum()),resolved_nondurable=int(q.resolved_nondurable.sum()),
      hit_rate=float(q.documented.mean()),resolved_hit_rate=float(resolved.documented.mean()) if len(resolved) else None,
      unique_hit_pairs=len(events),strict_early=int(q.strict_early.sum()),before_first_hit=int(hits.first_hit.gt(hits.week).sum()))
def scopes(g):
    return [("2021-24",g[g.season.le(2024)]),("2025",g[g.season.eq(2025)]),*[(str(y),q) for y,q in g[g.season.lt(2025)].groupby("season")]]
def bootstrap_brier(g,a,b,seed=613):
    # Paired row loss difference, sampled by player-season clusters, not iid weeks.
    if not len(g):return {}
    q=g.assign(delta=(g[a]-g.documented)**2-(g[b]-g.documented)**2)
    cl=q.groupby(["season","pid"]).delta.agg(["sum","size"]).to_numpy(float)
    rng=np.random.default_rng(seed);boots=[]
    for _ in range(1000):
        sample=cl[rng.integers(0,len(cl),len(cl))]
        boots.append(sample[:,0].sum()/sample[:,1].sum())
    return dict(clusters=len(cl),delta=float(q.delta.mean()),p025=float(np.quantile(boots,.025)),p975=float(np.quantile(boots,.975)))
def indicator_bins(frame):
    # Fixed, interpretable slices. Rate comparisons are descriptive/confounded, not causal.
    bins=[];rules={
      "opportunity gain >= 3":lambda g:g.opp_change.ge(3),
      "opportunity gain <= 0":lambda g:g.opp_change.le(0),
      "share increase >= 10 pp":lambda g:g.share_change.ge(.10),
      "share non-increase":lambda g:g.share_change.le(0),
      "age <= 25":lambda g:g.age.le(25),
      "age >= 28":lambda g:g.age.ge(28),
      "recent 8+ weighted opportunities":lambda g:g.opp2.ge(8),
      "recent < 5 weighted opportunities":lambda g:g.opp2.lt(5),
      "recent TD points >= half PPR":lambda g:g.td_fraction.ge(.5),
      "recent TD points < quarter PPR":lambda g:g.td_fraction.lt(.25),
    }
    for (c,p),g in frame.groupby(["cohort","position"]):
        for scope,h in scopes(g)[:2]:
            for label,fn in rules.items():
                q=h[fn(h)];bins.append(dict(cohort=c,position=p,scope=scope,indicator=label,n=len(q),hits=int(q.documented.sum()),unresolved=int(q.unresolved.sum()),rate=float(q.documented.mean()) if len(q) else None))
    return pd.DataFrame(bins)
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--source",default=".");ap.add_argument("--output",default="fi_breakout_frontier");args=ap.parse_args()
    root=Path(args.source).resolve();out=Path(args.output).resolve();out.mkdir(parents=True,exist_ok=True);os.chdir(root)
    old=Path("fi_draft_research");exp=Path("fi_draft_expanded")
    assert sha(old/"summary.json")=="ffef4703e3d056255edaada29a91a618f2954f75a5753d74567b514303247bdf"
    assert sha(exp/"summary.json")=="db431d5179c5cb198cd4d95f1f5ddcb7e2f25649aa4667e3f9e525da53d7f78e"
    mf=json.loads((old/"summary.json").read_text())
    for n in ["schedule.csv","master.csv"]:assert sha(old/n)==mf["receipts"][n]["sha256"]
    master=pd.read_csv(old/"master.csv",usecols=["gsis_id","birth_date","rookie_season","draft_year","draft_pick"])
    assert master.gsis_id.is_unique
    master["birth_date"]=pd.to_datetime(master.birth_date,errors="coerce")
    bio=master.set_index("gsis_id").to_dict("index")
    schedule=pd.read_csv(old/"schedule.csv",low_memory=False)
    market=draft.verified_inputs()
    z=market[market.pid.notna()][["season","pid","adp"]].copy()
    assert not z.duplicated(["season","pid"]).any()
    adp=z.set_index(["season","pid"]).adp.to_dict()
    pieces=[]
    for y in YEARS:
        raw=sr.load_weeks(y);f=build_year(raw,y,schedule,bio,adp)
        assert f.max_source_week.lt(f.week).all()
        assert not f.duplicated(["season","week","pid"]).any()
        print("YEAR",y,len(f),f.groupby("cohort").documented.agg(["size","sum"]).to_dict("index"),flush=True)
        pieces.append(f)
    frame=pd.concat(pieces,ignore_index=True)
    assert not set(["actual0","actual1","actual2","documented","strict_early","unresolved","first_hit","second_hit"])&set(sum(MODELS.values(),[]))
    scored,fits,coeffs=score(frame)
    prob=[];ci=[];alerts=[];alert_stats=[]
    for (cohort,),g in scored.groupby(["cohort"]):
        for scope,h in scopes(g):
            for position,q in [("ALL",h),*list(h.groupby("position"))]:
                for m in (*MODELS,"prior_rate"):
                    prob.append(dict(cohort=cohort,scope=scope,position=position,model=m,selection="all",**grade(q,m)))
                    prob.append(dict(cohort=cohort,scope=scope,position=position,model=m,selection="resolved",**grade(q[q.unresolved.eq(0)],m)))
                if position=="ALL":
                    ci.append(dict(cohort=cohort,scope=scope,model=MAIN,reference="market_recent",**bootstrap_brier(q,MAIN,"market_recent")))
        # Every method has same maximum capacity and cooldown; actual realized capacity is reported.
        for m in (*MODELS,"opportunity","ppr2"):
            for mode in ["high"]+(["low"] if cohort=="spike" else []):
                a=shortlist(g,m,mode);alerts.append(a)
                for scope,h in scopes(a):
                    for position,q in [("ALL",h),*list(h.groupby("position"))]:
                        alert_stats.append(dict(cohort=cohort,scope=scope,position=position,policy=m,mode=mode,**alert_grade(q)))
    alerts=pd.concat(alerts,ignore_index=True)
    bins=indicator_bins(scored)
    for q,n in [(frame,"panel"),(scored,"scored"),(alerts,"alerts"),(coeffs,"coefficients"),(bins,"indicator-bins")]:q.to_csv(out/f"{n}.csv.gz",index=False,compression={"method":"gzip","mtime":0})
    report=dict(experiment="FI-EDGE-001",status="EXPLORATORY_HISTORICAL_ONLY",seasons=list(YEARS),evaluation=list(EVAL),replication_year=2025,
      windows=list(WEEKS),target="documented >=2 starter-level weeks of next 3",start=START,spike=SPIKE,feature_sets=MODELS,primary_challenger=MAIN,
      primary_reference="market_recent",prob_metrics=prob,alert_metrics=alert_stats,paired_brier=ci,coverage=frame.groupby(["season","cohort"]).documented.agg(["size","sum"]).reset_index().to_dict("records"),
      fits=fits,capacity=K,cooldown=COOLDOWN,mutation_pass=True,
      file_sha={p.name:sha(p) for p in out.glob("*.csv.gz")})
    (out/"summary.json").write_text(json.dumps(cleanjson(report),indent=2,allow_nan=False)+"\n")
    print("RESEARCH_DONE",len(frame),len(scored),flush=True)
    for c in ["emerging","spike"]:
        print(c,"2025 PROB")
        for x in prob:
            if x["cohort"]==c and x["scope"]=="2025" and x["position"]=="ALL" and x["selection"]=="all":print(x["model"], x["n"],x["hits"],round(x["brier"],5),round(x["ap"],4))
        print(c,"2025 ALERTS")
        for x in alert_stats:
            if x["cohort"]==c and x["scope"]=="2025" and x["position"]=="ALL":print(x["policy"],x["mode"],x["alerts"],x["hits"],x["strict_early"],x["unresolved"])
if __name__=="__main__":main()
