"""FI-EDGE-009 — preseason breakout timing cohort through week 16.
Historical chronological replay; documented starter production, NOT ADP value.
2027 candidate screen is provisional, not projected ownership or final draft rank.
"""
from pathlib import Path
import argparse, base64, gzip, hashlib, json, os
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, average_precision_score
import fi_draft_upside as du
import fi_breakout_frontier as f

POS=("QB","RB","WR","TE")
START={"QB":18.,"RB":12.,"WR":12.,"TE":10.}
HISTORY_SHA="d665fbca24c1c38ae66579efdbbb77034b640cec697a041023c81c373d3caac1"
CURRENT_SHA="ad773df97fd5370704cadddb81ae1b593087259b95d8ef9c451439c35f91e3c8"
PROJECTION_SHA="d394504da64e47b65be8dc26f0901d937d79c11a30050713afaccf5051b1f3a8"
CURRENT_PROJECTION=Path("data/fi_edge_research/fi-edge-009-2026-usage-projection.json")
FEATURE_YEARS=range(2018,2027);EVAL=range(2022,2027)
K=5;WIN=6;CUT=16;LATE=11;MIN_RECORDS=6;MIN_LATE=3
COLS=["player_id","player_display_name","season","week","season_type","position","team","attempts","carries","targets","passing_tds","rushing_tds","receiving_tds","fantasy_points_ppr"]
POINTS=["is_qb","is_rb","is_te","age","experience","records","late_records","ppg","late_ppg","ppg_change","starts","late_starts"]
ROLE=["mean_opp","late_opp","opp_change","late_share","share_change","late_peer_gap","late_opp_floor","late_carries","late_targets"]
EFF=["nontd_eff","late_nontd_eff","td_fraction","late_td_fraction"]
MODELS={"points_model":POINTS,"role_model":POINTS+ROLE,"full_model":POINTS+ROLE+EFF}

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def load_current():
    # Exact original capture used locally; CI uses immutable verified projection.
    raw=Path("fi_scare_level/raw/weekly_2026.csv")
    if raw.exists():
        assert sha(raw)==CURRENT_SHA
        q=pd.read_csv(raw,usecols=COLS,low_memory=False)
        q=q[q.season_type.eq("REG")&q.week.le(CUT)&q.position.isin(POS)&q.player_id.notna()][COLS]
        q=q.sort_values(["week","player_id"]).reset_index(drop=True)
        data=q.to_csv(index=False).encode()
        h=hashlib.sha256(data).hexdigest()
        obj=dict(source_sha256=CURRENT_SHA,projection_sha256=h,rows=len(q),columns=COLS,payload=base64.b64encode(gzip.compress(data,mtime=0)).decode())
        if CURRENT_PROJECTION.exists():
            old=json.loads(CURRENT_PROJECTION.read_text())
            assert old["projection_sha256"]==h
        else:
            CURRENT_PROJECTION.parent.mkdir(parents=True,exist_ok=True)
            CURRENT_PROJECTION.write_text(json.dumps(obj,separators=(",",":"))+"\n")
    obj=json.loads(CURRENT_PROJECTION.read_text())
    assert obj["source_sha256"]==CURRENT_SHA and obj["columns"]==COLS
    data=gzip.decompress(base64.b64decode(obj["payload"],validate=True))
    assert hashlib.sha256(data).hexdigest()==obj["projection_sha256"]==PROJECTION_SHA
    from io import BytesIO
    q=pd.read_csv(BytesIO(data),low_memory=False)
    assert len(q)==obj["rows"] and list(q.columns)==COLS
    assert q.week.le(CUT).all() and q.season.eq(2026).all()
    return q,obj["projection_sha256"]

def read_source():
    old=Path("fi_draft_research");exp=Path("fi_draft_expanded")
    a=json.loads((old/"summary.json").read_text());e=json.loads((exp/"summary.json").read_text())
    assert sha(old/"summary.json")=="ffef4703e3d056255edaada29a91a618f2954f75a5753d74567b514303247bdf"
    assert sha(exp/"summary.json")=="db431d5179c5cb198cd4d95f1f5ddcb7e2f25649aa4667e3f9e525da53d7f78e"
    master=old/"master.csv";assert sha(master)==a["receipts"]["master.csv"]["sha256"]
    bio=pd.read_csv(master,usecols=["gsis_id","birth_date","rookie_season"]).dropna(subset=["gsis_id"]).set_index("gsis_id")
    assert bio.index.is_unique
    bio["birth_date"]=pd.to_datetime(bio.birth_date,errors="coerce")
    hist=Path("fi_scare_level/player-history.csv.gz");assert sha(hist)==HISTORY_SHA
    z=pd.read_csv(hist);assert not z.duplicated(["season","week","pid"]).any()
    z=z[z.week.le(CUT)&z.season.between(2018,2026)].copy()
    sources={"master":sha(master),"history":HISTORY_SHA};w={}
    for y in FEATURE_YEARS:
        if y==2026:
            q,h=load_current();sources["weekly_2026_projection"]=h
        else:
            name=f"weekly_{y}.csv";p=(old if y>=2021 else exp/"raw_older")/name
            r=(a["receipts"] if y>=2021 else e["new_receipts"])[name];assert sha(p)==r["sha256"];sources[name]=r["sha256"]
            q=pd.read_csv(p,usecols=COLS,low_memory=False)
        q=q[q.season_type.eq("REG")&q.week.le(CUT)&q.position.isin(POS)&q.player_id.notna()].copy()
        assert q.season.eq(y).all() and not q.duplicated(["player_id","week"]).any()
        assert np.isfinite(q[COLS[7:]].to_numpy(float)).all()
        w[y]=q
    return w,z,bio,sources

def make_features(q,bio,y):
    # Discard later weeks even when called with arbitrary appended outcomes.
    q=q[q.season.eq(y)&q.week.le(CUT)].copy()
    q["opp"]=np.where(q.position.eq("QB"),q.attempts+q.carries,.65*q.carries+1.5*q.targets)
    q["tdpts"]=4*q.passing_tds+6*(q.rushing_tds+q.receiving_tds)
    q["nontd"]=q.fantasy_points_ppr-q.tdpts
    q["start"]=q.fantasy_points_ppr.ge(q.position.map(START))
    room=q.groupby(["week","team","position"]).opp.transform("sum")
    q["share"]=(q.opp/room).where(room.gt(0))
    q=q.sort_values(["week","team","position","opp","player_id"],ascending=[1,1,1,0,1])
    r=q.groupby(["week","team","position"],sort=False).opp
    first=r.transform("first");second=r.transform(lambda x:x.iloc[1] if len(x)>1 else 0.)
    q["peer_gap"]=q.opp-np.where(r.cumcount().eq(0),second,first)
    out=[]
    for pid,g in q.sort_values(["player_id","week"]).groupby("player_id",sort=False):
        pos=g.iloc[-1].position
        # If position changes within year, do not interpret inconsistent thresholds.
        if g.position.nunique()!=1 or len(g)<MIN_RECORDS or g.start.sum()>=WIN:continue
        late=g[g.week.ge(LATE)];early=g[g.week.lt(LATE)]
        if len(late)<MIN_LATE or len(early)<3:continue
        team=g.iloc[-1].team
        # Volume/competition changes use same-team observations only.
        tl=late[late.team.eq(team)];te=early[early.team.eq(team)]
        def rate(a,num,den,minimum=10):
            s=a[den].sum();return a[num].sum()/s if s>=minimum else np.nan
        row=dict(feature_year=y,target_year=y+1,pid=pid,name=g.iloc[-1].player_display_name,position=pos,team=team,
            max_source_week=int(g.week.max()),is_qb=int(pos=="QB"),is_rb=int(pos=="RB"),is_te=int(pos=="TE"),
            age=np.nan,experience=np.nan,records=len(g),late_records=len(late),ppg=g.fantasy_points_ppr.mean(),
            late_ppg=late.fantasy_points_ppr.mean(),ppg_change=late.fantasy_points_ppr.mean()-early.fantasy_points_ppr.mean(),
            starts=int(g.start.sum()),late_starts=int(late.start.sum()),mean_opp=g.opp.mean(),late_opp=late.opp.mean(),
            opp_change=tl.opp.mean()-te.opp.mean() if len(tl)>=3 and len(te)>=3 else np.nan,
            late_share=tl.share.mean() if len(tl)>=3 else np.nan,
            share_change=tl.share.mean()-te.share.mean() if len(tl)>=3 and len(te)>=3 else np.nan,
            late_peer_gap=tl.peer_gap.mean() if len(tl)>=3 else np.nan,late_opp_floor=late.opp.quantile(.25),
            late_carries=late.carries.mean(),late_targets=late.targets.mean(),nontd_eff=rate(g,"nontd","opp"),
            late_nontd_eff=rate(late,"nontd","opp"),td_fraction=rate(g,"tdpts","fantasy_points_ppr",20),
            late_td_fraction=rate(late,"tdpts","fantasy_points_ppr",15))
        if pid in bio.index:
            b=bio.loc[pid]
            if pd.notna(b.birth_date):row["age"]=(pd.Timestamp(f"{y}-12-31")-b.birth_date).days/365.2425
            if pd.notna(b.rookie_season) and b.rookie_season<=y:row["experience"]=y-b.rookie_season
        out.append(row)
    return pd.DataFrame(out).sort_values(["position","pid"]).reset_index(drop=True)

def add_cohort(frame,z):
    # Separate first-three-season development from a return to former production.
    # Use only documented preceding seasons, not future outcomes; don't infer
    # "never proven" for veterans whose careers predate the archive.
    peak={}
    for (pid,y),g in z.groupby(["pid","season"]):
        for pos in POS:
            peak[(pid,int(y),pos)]=int(g.ppr.ge(START[pos]).sum())
    cohort=[];past=[]
    for r in frame.itertuples():
        previous=max([peak.get((r.pid,y,r.position),0) for y in range(2018,r.feature_year)] or [0])
        past.append(previous)
        if previous>=WIN:cohort.append("rebound")
        elif pd.notna(r.experience) and 0<=r.experience<=2 and r.feature_year-r.experience>=2018:cohort.append("development")
        else:cohort.append("uncertain_or_veteran")
    return frame.assign(profile=cohort,past_peak_starts=past)
def label(frame,z):
    # Next-season documented starter outcomes; no missing points fabricated.
    lookup={(int(y),p):g for (y,p),g in z.groupby(["season","pid"])}
    out=[]
    for r in frame.itertuples():
        row={}
        for horizon in (1,2):
            y=r.feature_year+horizon
            if y>2026:
                row.update({f"hit{horizon}":np.nan,f"early{horizon}":np.nan,f"starts{horizon}":np.nan,f"known{horizon}":np.nan,f"unknown{horizon}":np.nan,f"points{horizon}":np.nan});continue
            g=lookup.get((y,r.pid),z.iloc[:0]);known=g.ppr.notna()
            starts=int(g.ppr.ge(START[r.position]).sum())
            row.update({f"hit{horizon}":int(starts>=WIN),f"early{horizon}":int((g.week.le(8)&g.ppr.ge(START[r.position])).sum()>=3),
                        f"starts{horizon}":starts,f"known{horizon}":int(known.sum()),f"unknown{horizon}":int((~known).sum()),
                        f"points{horizon}":float(g.loc[known,"ppr"].sum()) if known.any() else np.nan})
        out.append(row)
    return pd.concat([frame.reset_index(drop=True),pd.DataFrame(out)],axis=1)

def fit_predict(tr,te,fields):
    assert tr.target_year.max()<=te.feature_year.min()
    x,y=du.matrix(tr,te,fields)
    mod=LogisticRegression(C=.25,solver="lbfgs",max_iter=1500,tol=1e-9)
    mod.fit(x,tr.hit1.astype(int));return mod.predict_proba(y)[:,1]

def evaluate(frame):
    result=[]
    for y in list(EVAL)+[2027]:
        tr=frame[frame.target_year.lt(y)&frame.hit1.notna()]
        te=frame[frame.target_year.eq(y)].copy()
        assert tr.target_year.max()<y and te.max_source_week.le(CUT).all()
        te["late_points"]=te.late_ppg
        for m,fields in MODELS.items():
            te[m]=fit_predict(tr,te,fields)
            # no current target-year labels used in predictors
            np.testing.assert_array_equal(te[m],fit_predict(tr,te.assign(hit1=99999,points1=99999),fields))
        result.append(te)
    return pd.concat(result,ignore_index=True)

def summarize(pred):
    m=[];picks=[]
    for (y,p),g in pred.groupby(["target_year","position"]):
        for method in ("late_points",*MODELS):
            q=g.sort_values([method,"pid"],ascending=[False,True]).head(K)
            picks.append(q.assign(method=method))
    p=pd.concat(picks,ignore_index=True)
    for scope,g in [("2022-25",p[p.target_year.between(2022,2025)]),("2026",p[p.target_year.eq(2026)]),("2022-26",p[p.target_year.between(2022,2026)])]:
        for (method,),q in g.groupby(["method"]):
            for pos,t in [("ALL",q),*list(q.groupby("position"))]:
                m.append(dict(scope=scope,position=pos,method=method,alerts=len(t),hits=int(t.hit1.sum()),early_hits=int(t.early1.sum()),
                    no_record=int(t.known1.eq(0).sum()),played_unknown=int(t.unknown1.sum()),
                    mean_documented_starts=float(t.starts1.mean()),mean_recorded_points=float(t.points1.mean()),
                    following_year_only=int(((t.hit1==0)&(t.hit2==1)).sum()),two_year_observed=int(t.hit2.notna().sum())))
    metrics=[]
    for scope,g in [("2022-25",pred[pred.target_year.between(2022,2025)]),("2026",pred[pred.target_year.eq(2026)]),("2022-26",pred[pred.target_year.between(2022,2026)])]:
        for model in MODELS:
            metrics.append(dict(scope=scope,model=model,n=len(g),hits=int(g.hit1.sum()),
                                brier=float(brier_score_loss(g.hit1,g[model])),ap=float(average_precision_score(g.hit1,g[model]))))
    return m,metrics,p
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--source",default=".");ap.add_argument("--output",default="fi_edge_breakout_timing")
    a=ap.parse_args();out=Path(a.output).resolve();out.mkdir(parents=True,exist_ok=True);os.chdir(Path(a.source).resolve())
    w,z,bio,sources=read_source()
    fs=[]
    for y in FEATURE_YEARS:
        q=w[y];x=make_features(q,bio,y);fs.append(x)
        if y==2024:
            zz=q.head(1).assign(week=17,fantasy_points_ppr=999999,carries=999999)
            pd.testing.assert_frame_equal(x,make_features(pd.concat([q,zz],ignore_index=True),bio,y))
    frame=label(add_cohort(pd.concat(fs,ignore_index=True),z),z)
    pred=evaluate(frame);metrics,prob,picks=summarize(pred)
    # Follow-up stratification after broad results; same frozen outcome, feature
    # sets and equal shortlist cap; no promotion from this retrospective analysis.
    # Train distinct developmental model on known first-three-season profiles.
    devframe=frame[frame.profile.eq("development")].copy()
    dpred=evaluate(devframe);dmetrics,dprob,dpicks=summarize(dpred)
    # Show rebound and ambiguous cases as separate profiles, not named sleepers.
    scope_counts=[dict(profile=p,target_year=int(y),n=len(g),hits=int(g.hit1.sum()) if y<2027 else None)
                  for (p,y),g in frame.groupby(["profile","target_year"])]
    # Descriptive second-year development target, not fitted or claimed as a one-year hit.
    delayed=[]
    for y,g in frame[frame.hit2.notna()].groupby("target_year"):
        delayed.append(dict(first_target=int(y),n=len(g),one_year=int(g.hit1.sum()),second_year_only=int(((g.hit1==0)&(g.hit2==1)).sum())))
    watch=dpicks[dpicks.target_year.eq(2027)].copy()
    cols=["name","position","team","profile","pid","age","experience","records","starts","late_starts","ppg","late_ppg","ppg_change","late_opp","opp_change","late_share","share_change","points_model","role_model","full_model","method"]
    watch=watch[cols]
    summary=f.cleanjson(dict(experiment="FI-EDGE-009",status="DEVELOPMENT_NO_PROMOTION",source_digests=sources,
          settings={"through_week":CUT,"late_weeks":[LATE,CUT],"min_records":MIN_RECORDS,"min_late":MIN_LATE,"min_early":3,
          "prior_starts_max":WIN-1,"target_starts":WIN,"thresholds":START,"top_per_position":K,"models":MODELS,"EVAL":list(EVAL)},
          candidate_counts=[dict(target_year=int(y),candidates=len(g),documented_hits=int(g.hit1.sum()) if y<2027 else None,
                                no_record=int(g.known1.eq(0).sum()) if y<2027 else None) for y,g in frame.groupby("target_year")],
          shortlist_metrics=metrics,probability_metrics=prob,delayed_breakouts=delayed,
          watchlist=watch.to_dict("records"),mutation_pass=True,
          developmental={"definition":"Known NFL experience 0-2 seasons with archive covering rookie year; no prior season with 6 documented starter weeks through W16. Posthoc subgroup, separately refit with unchanged frozen settings.",
              "counts":scope_counts,"shortlist_metrics":dmetrics,"probability_metrics":dprob},
          limitations=["Reused development years, 2026 influenced case selection; not independent holdout.",
          "Documented six starter-threshold games through W16; missed/unobserved games are not fabricated as zero.",
          "Candidate pool includes NFL skill players with prior regular-season records, not real free ownership or price.",
          "2027 screen is before offseason personnel moves, current draft ADP, and injury/role evidence; not a draft recommendation.",
          "Raw model scores not certified calibrated probabilities. No causal or competitive advantage claim."]))
    (out/"summary.json").write_text(json.dumps(summary,indent=2,allow_nan=False)+"\n")
    compact={k:v for k,v in summary.items() if k!="shortlist_metrics"}
    compact["shortlist_metrics"]=[q for q in summary["shortlist_metrics"] if q["position"]=="ALL"]
    compact["developmental"]={**summary["developmental"],"shortlist_metrics":[q for q in dmetrics if q["position"]=="ALL"]}
    (out/"compact-receipt.json").write_text(json.dumps(f.cleanjson(compact),separators=(",",":"),allow_nan=False)+"\n")
    for n,t in [("cohort",frame),("scored",pred),("picks",picks),("development-scored",dpred),("development-picks",dpicks),("watchlist",watch)]:
        t.to_csv(out/(n+".csv.gz"),index=False,compression={"method":"gzip","mtime":0},float_format="%.8f")
    print(json.dumps(f.cleanjson({"candidate_counts":summary["candidate_counts"],"shortlists":[q for q in metrics if q["position"]=="ALL"],
        "probability_metrics":prob,"development_shortlists":[q for q in dmetrics if q["position"]=="ALL"],"delayed_breakouts":delayed,"watchlist":watch[watch.method.eq("role_model")].to_dict("records")}),indent=2),flush=True)
if __name__=="__main__":main()
