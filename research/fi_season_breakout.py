"""FI-SEASON-006: walk-forward breakout probability research on synthetic free pools.
Only documented production is the primary target; unknown outcomes are not scored
as zero PPR. Reused historical seasons, no live or ESPN superiority claim.
"""
from collections import Counter
from pathlib import Path
import json, hashlib
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.metrics import brier_score_loss, log_loss, average_precision_score
import fi_season_replay as s
import fi_season_availability as a
import fi_season_continuity as c
import fi_season_lineup_timing as l
import fi_season_acquisition as aq
from fi_draft_baseline import clean

OUT=Path("fi_season_breakout")
ACQ=Path("fi_season_acquisition")
ACQ_MANIFEST=Path("data/fi_draft_research/season-acquisition-run-50359412473-1.json")
POS=("RB","WR","TE")
START={"RB":12.,"WR":12.,"TE":10.}
SPIKE={"RB":15.,"WR":15.,"TE":12.}
YEARS=range(2018,2025)
TEST_YEARS=range(2021,2025)
WEEKS=range(5,13)
BASE=["rb","te","ppr2","ppr4","last_points","max2"]
AVAIL=BASE+["history4","recent2","gap","team_known","games3","dated_out","dated_report"]
ROLE=AVAIL+["carry2","target2","opp4","opp_change","opp_floor","snap2","snap_change","snap_known2","snap_known_old"]
MODELS={"recent_model":BASE,"availability_model":AVAIL,"role_model":ROLE}
RANKS=("recent_model","availability_model","role_model","recent_points","opportunity")
BINS=[0,.05,.10,.20,.30,.50,1.000001]

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def features(h,sp,w,free_count,n,teammap,sched,reports,cutoff):
    # h and sp may contain later rows in tests; filter before developing any feature.
    h=h[h.week.lt(w)&h.week.ge(w-4)].copy()
    sp=sp[sp.week.lt(w)&sp.week.ge(w-4)].copy()
    assert h.empty or h.week.max()<w
    h=h[h.position.isin(POS)]
    pairs={(int(r.week),str(r.pid)):(r.team,float(r.offense_pct)) for r in sp.itertuples()}
    rows=[]
    for p,z in h.groupby("player_id"):
        p=str(p)
        if free_count.get(p,0)*2<n or len(z)<2:continue
        z=z.sort_values("week");last=z.iloc[-1];pos=last.position
        if not z.position.eq(pos).all():continue
        latest=int(last.week);t=teammap.get(p)
        if latest!=w-1 and not (latest==w-2 and t is not None and (w-1,t) not in sched):continue
        q=z[z.week.ge(w-2)];old=z[z.week.lt(w-2)]
        if q.empty or q.fantasy_points_ppr.max()>=SPIKE[pos]:continue
        op=.65*z.carries+1.5*z.targets
        newop=op[z.week.ge(w-2)]
        oldop=op[z.week.lt(w-2)]
        # Time-normalized role exposure; absent records remain explicit counts.
        v=[];u=[]
        for r in z.itertuples():
            item=pairs.get((int(r.week),p))
            if item and item[0]==a.team(r.team if "team" in z else r.recent_team):
                (v if r.week>=w-2 else u).append(item[1])
        report=reports.get(p)
        dated=bool(report and report[2]<cutoff-l.MARGIN and report[0]==t)
        rows.append(dict(pid=p,position=pos,rb=int(pos=="RB"),te=int(pos=="TE"),
          free_rooms=free_count[p],rooms=n,ppr2=float(q.fantasy_points_ppr.sum()/2),
          ppr4=float(z.fantasy_points_ppr.sum()/4),last_points=float(last.fantasy_points_ppr),
          max2=float(q.fantasy_points_ppr.max()),history4=len(z),recent2=len(q),gap=w-1-latest,
          team_known=int(t is not None),games3=sum((j,t) in sched for j in range(w,w+3)) if t is not None else 0,
          dated_out=int(dated and report[1]=="out"),dated_report=int(dated),
          carry2=float(q.carries.sum()/2),target2=float(q.targets.sum()/2),opp4=float(op.sum()/4),
          opp_change=float((newop.sum()-oldop.sum())/2),opp_floor=float(newop.min()) if len(newop)==2 else 0.,
          snap2=float(sum(v)/len(v)) if v else 0.,snap_change=float(np.mean(v)-np.mean(u)) if v and u else 0.,
          snap_known2=len(v),snap_known_old=len(u),opportunity=float(newop.sum()/2),
          latest_week=latest,team=t or "",cutoff=cutoff.isoformat()))
    return pd.DataFrame(rows)

def outcome(p,pos,w,out):
    arr=[out.get((j,p),np.nan) for j in range(w,w+3)]
    hits=[w+i for i,v in enumerate(arr) if np.isfinite(v) and v>=START[pos]]
    miss=sum(not np.isfinite(v) for v in arr)
    return dict(documented=int(len(hits)>=2),unresolved=int(len(hits)<2 and len(hits)+miss>=2),
      observed=3-miss,first_hit=hits[0] if hits else np.nan,second_hit=hits[1] if len(hits)>=2 else np.nan,
      actual0=arr[0],actual1=arr[1],actual2=arr[2])

def snap_pct(y,master,games,prev):
    path=c.PREV/"raw"/f"snap_{y}.csv"
    receipt=next(q for q in prev["sources"] if q["season"]==y)["snap"]
    if sha(path)!=receipt["sha256"]:raise ValueError("Snap receipt")
    raw=pd.read_csv(path,low_memory=False)
    x=master[["pfr_id","gsis_id"]].dropna().drop_duplicates()
    x=x[~x.duplicated("pfr_id",False)&~x.duplicated("gsis_id",False)]
    raw=raw[raw.season.eq(y)&raw.game_type.eq("REG")].merge(x,on=None,left_on="pfr_player_id",right_on="pfr_id",how="inner",validate="many_to_one")
    raw=raw.rename(columns={"gsis_id":"pid"})
    raw=raw[~raw.duplicated(["pid","week"],False)].copy()
    raw["team"]=raw.team.map(a.team)
    raw["offense_pct"]=pd.to_numeric(raw.offense_pct,errors="coerce")
    raw=raw[raw.offense_pct.between(0,1)]
    ok=[games.get((int(r.week),r.team))==r.game_id for r in raw.itertuples()]
    return raw.loc[ok,["pid","week","team","offense_pct"]]

def verify_ownership(z,frozen,moves,initial,fmt,y):
    board,rr,_=s.d.make_board(z[z.season.eq(y)],fmt)
    keys=[s.key_for(r) for r in rr.itertuples()]
    n=fmt["teams"];repls={m:s.d.replacement(board,fmt,m) for m in s.d.FIELDS}
    rooms={}
    for seat in range(n):
        rng=np.random.default_rng(np.random.SeedSequence([20261218,y,n,seat]))
        noise=np.maximum(.5,board.adp+rng.normal(size=len(board.adp))*board.std)
        draft,_=s.full_draft(board,fmt,seat,noise,"market_value" if n==8 else "starter_scarcity",repls)
        all_rosters=[[keys[i] for i in team] for team in draft]
        active=list(all_rosters[seat]);opp={p for k,r in enumerate(all_rosters) if k!=seat for p in r}
        assert active==initial[initial.seat.eq(seat+1)].iloc[0].roster.split("|")
        room={}
        for w in range(1,s.WEEKS+1):
            # Store before the recorded transaction in week w.
            room[w]=set(active)|opp
            m=moves[moves.seat.eq(seat+1)&moves.week.eq(w)]
            assert len(m)<=1
            if len(m):
                r=m.iloc[0];assert r["drop"] in active and r["add"] not in room[w]
                active=[p for p in active if p!=r["drop"]]+[r["add"]]
            expect=frozen[frozen.seat.eq(seat+1)&frozen.week.eq(w)]
            assert len(expect)==1 and active==expect.iloc[0].roster.split("|")
            assert not set(active)&opp
        rooms[seat]=room
    return rooms

def event_key(r):
    return (int(r.season),r.pid,int(r.first_hit),int(r.second_hit))

def alert_metrics(df,method):
    rows=[]
    # Independent policies, equal capacity, identical three-week cooldown.
    for (fmt,y),year in df.groupby(["format","season"]):
        last={}
        for (w,pos),g in year.groupby(["week","position"],sort=True):
            q=g[[w-last.get(p,-100)>=3 for p in g.pid]].sort_values([method,"pid"],ascending=[False,True]).head(1)
            if q.empty:continue
            r=q.iloc[0].to_dict();last[r["pid"]]=w
            r["method"]=method;rows.append(r)
    return pd.DataFrame(rows)

def grade(g,method):
    y=g.documented.to_numpy(int);p=g[method].to_numpy(float)
    return dict(n=len(g),hits=int(y.sum()),base_rate=float(y.mean()),mean_prediction=float(p.mean()),
        brier=float(brier_score_loss(y,p)),logloss=float(log_loss(y,p,labels=[0,1])),
        average_precision=float(average_precision_score(y,p)) if y.sum() else None,
        unresolved=int(g.unresolved.sum()))

def run_models(frame):
    pieces=[];fits=[]
    for fmt,g in frame.groupby("format"):
        for y in TEST_YEARS:
            train=g[g.season.lt(y)];test=g[g.season.eq(y)].copy()
            assert len(train)>0 and len(test)>0 and train.season.max()<test.season.min()
            for m,cols in MODELS.items():
                est=make_pipeline(StandardScaler(),LogisticRegression(C=1.,max_iter=2000,random_state=0))
                est.fit(train[cols],train.documented)
                test[m]=est.predict_proba(test[cols])[:,1]
            test["prior_rate"]=test.position.map(train.groupby("position").documented.mean()).fillna(train.documented.mean())
            test["recent_points"]=test.ppr2
            fits.append(dict(format=fmt,year=y,training_seasons=sorted(train.season.unique()),training_rows=len(train),test_rows=len(test),train_hits=int(train.documented.sum())))
            pieces.append(test)
    scored=pd.concat(pieces,ignore_index=True)
    result=[];cal=[];alert_all=[];alert_stats=[]
    for (fmt,),g in scored.groupby(["format"]):
        for m in (*MODELS,"prior_rate"):
            for scope,x in [("all",g),("resolved",g[g.unresolved.eq(0)]),*[(str(y),q) for y,q in g.groupby("season")]]:
                result.append(dict(format=fmt,model=m,scope=scope,**grade(x,m)))
            bins=pd.cut(g[m],BINS,right=False,include_lowest=True)
            for b,q in g.groupby(bins,observed=True):
                cal.append(dict(format=fmt,model=m,bin=str(b),n=len(q),prediction=float(q[m].mean()),actual=float(q.documented.mean())))
    for m in RANKS:
        alerts=alert_metrics(scored,m);alert_all.append(alerts)
        for fmt,g in scored.groupby("format"):
            selected=alerts[alerts.format.eq(fmt)]
            for scope,pool,q in [("all",g,selected),*[(str(y),h,selected[selected.season.eq(y)]) for y,h in g.groupby("season")]]:
                hits=q[q.documented.eq(1)]
                possible={event_key(r) for r in pool[pool.documented.eq(1)].itertuples()}
                captured={event_key(r) for r in hits.itertuples()}
                alert_stats.append(dict(format=fmt,method=m,scope=scope,alerts=len(q),hits=len(hits),unresolved=int(q.unresolved.sum()),
                   precision=float(q.documented.mean()),resolved_precision=float(q[q.unresolved.eq(0)].documented.mean()),
                   eligible_hit_pairs=len(possible),captured_hit_pairs=len(captured),pair_recall=len(captured)/len(possible) if possible else None,
                   before_first_hit=int(hits.first_hit.gt(hits.week).sum()),mean_lead=float((hits.first_hit-hits.week).mean())))
    return scored,pd.concat(alert_all,ignore_index=True),fits,result,cal,alert_stats

def self_test():
    cutoff=pd.Timestamp("2024-10-09T16:00Z")
    h=pd.DataFrame([dict(player_id="p",position="RB",team="DET",week=w,fantasy_points_ppr=4.,carries=5.,targets=2.) for w in range(1,8)])
    sp=pd.DataFrame([dict(pid="p",team="DET",week=w,offense_pct=.4) for w in range(1,8)])
    args=(5,{"p":4},8,{"p":"DET"},{(w,"DET"):"x" for w in range(1,8)},{},cutoff)
    x=features(h,sp,*args);assert len(x)==1
    altered=h.copy();altered.loc[altered.week.ge(5),"fantasy_points_ppr"]=999.
    sn=sp.copy();sn.loc[sn.week.ge(5),"offense_pct"]=.99
    pd.testing.assert_frame_equal(x,features(altered,sn,*args))
    assert outcome("p","RB",5,{(5,"p"):12,(6,"p"):14})["documented"]==1
    assert outcome("p","RB",5,{(5,"p"):4})["unresolved"]==1
    assert outcome("p","RB",5,{(5,"p"):4,(6,"p"):4})["unresolved"]==0
    no=features(h,sp,5,{"p":3},8,{"p":"DET"},{},{},cutoff)
    assert no.empty
    print("BREAKOUT_TIME_POOL_MISSINGNESS_TESTS_PASS",flush=True)

def main():
    self_test();OUT.mkdir(exist_ok=True);l.OUT=OUT
    manifest=json.loads(ACQ_MANIFEST.read_text())
    assert manifest==json.loads((ACQ/"summary.json").read_text())
    cont=json.loads(l.MANIFEST.read_text());assert cont==json.loads((l.CONT/"summary.json").read_text())
    prev=json.loads(c.PREV_MANIFEST.read_text());assert prev==json.loads((c.PREV/"summary.json").read_text())
    old=json.loads(a.ORIGINAL.read_text());assert old==json.loads((a.FROZEN/"summary.json").read_text())
    frozen=pd.read_csv(ACQ/"rosters.csv",keep_default_na=False);frozen=frozen[frozen.policy.eq("active_baseline")]
    moves=pd.read_csv(ACQ/"moves.csv",keep_default_na=False);moves=moves[moves.policy.eq("active_baseline")]
    ini=pd.read_csv(a.FROZEN/"rosters.csv",keep_default_na=False);ini=ini[ini.week.eq(1)&ini.arm.eq("adaptive_waiver")]
    assert len(frozen)==1960
    oldmanifest=json.loads((s.d.OLD/"summary.json").read_text())
    sp=s.d.OLD/"schedule.csv";mp=s.d.OLD/"master.csv";a.verify_file(sp,oldmanifest);a.verify_file(mp,oldmanifest)
    schedule=pd.read_csv(sp,low_memory=False);master=pd.read_csv(mp,low_memory=False)
    role=json.loads(c.ROLE_MANIFEST.read_text());assert role==json.loads((c.ROLE/"summary.json").read_text())
    assert sha(c.ROLE/"trades.csv")==role["receipts"]["trades.csv"]["sha256"]
    events,cross,_=c.trades(pd.read_csv(c.ROLE/"trades.csv",low_memory=False),master)
    z=s.d.verified_inputs();pieces=[];checks=0;skips=[]
    for y in YEARS:
        raw=s.load_weeks(y).sort_values(["week","player_id"])
        universe=set(raw.player_id.astype(str))|{s.key_for(r) for r in z[z.season.eq(y)].itertuples()}
        roster,clubs,snaps,inj,game,sched,dates,reports=l.audit_sources(prev,cont,y,master,schedule,universe,raw,events,cross)
        snap=snap_pct(y,master,sched,prev);teams=l.stat_team(raw);out=l.recorded_outcomes(raw)
        room_by_fmt={}
        for fmt_name,fmt in s.d.FORMATS.items():
            filt=lambda t:t[t.season.eq(y)&t.format.eq(fmt_name)]
            room_by_fmt[fmt_name]=verify_ownership(z,filt(frozen),filt(moves),filt(ini),fmt,y)
            checks+=fmt["teams"]
        for w in WEEKS:
            first=min(t for (wk,_),t in game.items() if wk==w);cut=aq.waiver_cutoff(first)
            last=max(t for (wk,_),t in game.items() if wk==w-1)
            if last+pd.Timedelta(hours=6)>cut:skips.append((y,w));continue
            prior=raw[raw.week.lt(w)&raw.week.ge(w-4)&raw.position.isin(POS)]
            ids=set(prior.player_id.astype(str))
            pr={k:v for k,v in roster.items() if k[0]<w}
            pt={k:v for k,v in teams.items() if k[0]<w}
            rep={p:r for (wk,p),r in reports.items() if wk==w and r[2]<cut-l.MARGIN}
            teammap={p:l.eligible_team(w,p,pr,pt,game,rep.get(p),cut,events) for p in ids}
            for fmt_name,rooms in room_by_fmt.items():
                free={p:sum(p not in room[w] for room in rooms.values()) for p in ids}
                feat=features(prior,snap,w,free,len(rooms),teammap,sched,rep,cut)
                if feat.empty:continue
                feat=feat.assign(season=y,week=w,format=fmt_name)
                labels=pd.DataFrame([outcome(r.pid,r.position,w,out) for r in feat.itertuples()])
                pieces.append(pd.concat([feat,labels],axis=1))
        print("BREAKOUT_SEASON_COMPLETE",y,flush=True)
    assert checks==140
    f=pd.concat(pieces,ignore_index=True);assert not f.duplicated(["format","season","week","pid"]).any()
    assert f.latest_week.lt(f.week).all() and np.isfinite(f[ROLE].to_numpy()).all()
    scored,alerts,fits,metrics,cal,alert_stats=run_models(f)
    f.to_csv(OUT/"candidate_features_and_labels.csv",index=False)
    scored.to_csv(OUT/"walk_forward_predictions.csv",index=False)
    alerts.to_csv(OUT/"alerts.csv",index=False)
    report=clean(dict(experiment="FI-SEASON-006",status="EXPLORATORY_WALK_FORWARD_BREAKOUT",source_acquisition_run=50359412473,
       verified_draft_rooms=checks,source_artifact_file_sha256={p:sha(ACQ/p) for p in ["rosters.csv","moves.csv","summary.json"]},
       candidate_rows=len(f),unique_player_weeks=len(f.drop_duplicates(["season","week","pid"])),test_rows=len(scored),
       unique_test_player_weeks=len(scored.drop_duplicates(["season","week","pid"])),skipped_cutoffs=skips,
       fits=fits,metrics=metrics,calibration=cal,alerts=alert_stats,feature_sets=MODELS,tests_passed=True,
       limits=["Fixed synthetic ownership: actual pre-waiver focal active-baseline roster from previous-week state, reconstructed static opponent draft rosters. Candidate unowned in >= half rooms per format; not representative actual availability.",
       "Weeks 5–12, completed weeks before Wednesday cutoff, six-hour completion buffer, retrospective schedule and injury modification timestamps. No current-week scores or snap features. Two prior recorded rows within four weeks; last-week observation or prior bye; no recent scoring spike at 15 PPR RB/WR or 12 TE.",
       "Primary target documented >=2 of next 3 calendar weeks hitting 12 PPR RB/WR or 10 TE. No imputed missing points; unresolved possible positives reported, resolved-only sensitivity conditional on outcomes. Probability of documented target, not latent true breakout.",
       "Independent format-specific fixed logistic models trained only on prior seasons (2018-20 warmup, 2021-24 walk-forward). Probability calibration measured, not assumed; no holdout untouched by previous project research.",
       "Top one per position per week with common three-week cooldown; event recall uses unique first-two-hit week pairs among eligible candidates rather than all NFL breakouts. No transactions implied.",
       "Repeated player weeks, overlapping future horizons, formats and seasons not independent. No causal lineup, championship, real-world ESPN or betting superiority."]))
    (OUT/"summary.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
    print("BREAKOUT_CANDIDATES",len(f),"TEST",len(scored),flush=True)
    print("METRICS",json.dumps([q for q in report["metrics"] if q["scope"]=="all"]),flush=True)
    print("ALERTS",json.dumps([q for q in report["alerts"] if q["scope"]=="all"]),flush=True)

if __name__=="__main__":main()
