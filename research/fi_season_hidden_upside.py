"""FI-SEASON-011: prior-season estimated durable upside and shortlist expansion.
Historical research only; no actual fantasy ownership or prospective recommendations.
"""
from collections import defaultdict
from pathlib import Path
import copy,json
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.metrics import average_precision_score, brier_score_loss
import fi_season_backup_insurance as bi
from fi_season_backup_insurance import lv,s,a,c,v2,l,aq,comp,clean,sha,group_board,inputs,update,deep_draft,adaptive_values,TIERS,YEARS,DEPTHS

OUT=Path("fi_season_hidden_upside")
PRIOR=Path("fi_season_backup_insurance")
PRIOR_SHA="88af250ad208d2e6d49b2ae5d88a680f816f71d9c13cd9c4ddf0c35289c15183"
ARMS=("baseline","opportunity","reserve_surplus","starter_only","upside_fixed","reserve_expanded","upside_expanded")
COMPS=(("opportunity","baseline"),("reserve_surplus","baseline"),("starter_only","reserve_surplus"),("upside_fixed","reserve_surplus"),("reserve_expanded","reserve_surplus"),("upside_expanded","reserve_expanded"),("upside_expanded","upside_fixed"),("upside_expanded","reserve_surplus"),("upside_expanded","baseline"))
START={"RB":12.,"WR":12.,"TE":10.}
BASE=["rb","te","ppr2","ppr4","last","count4","count2"]
ROLE=BASE+["opp2","opp4","opp_change","opp_floor","share2","share_change","leader_gap","team_known","games2"]
EXTRA_COUNT=3

def observations(raw):
    """Weighted opportunities and same-position share from scoring rows only."""
    teams=l.stat_team(raw);obs={};total=defaultdict(float);members=defaultdict(list)
    for r in raw.itertuples():
        if r.position not in START:continue
        w=int(r.week);p=str(r.player_id);t=teams[w,p];pos=r.position
        op=.65*float(r.carries)+1.5*float(r.targets)
        key=(w,t,pos)
        obs[w,p]=(w,pos,t,float(r.fantasy_points_ppr),op)
        if t:total[key]+=op;members[key].append((p,op))
    result={}
    for (w,p),row in obs.items():
        _,pos,t,pts,op=row;key=(w,t,pos)
        den=total[key]
        share=op/den if den>0 else 0.
        leader=max((v for q,v in members[key] if q!=p),default=0.)/den if den>0 else 0.
        result[w,p]=(*row,share,leader)
    return result

def features(hist,w,game):
    """Only prior rows are used, even if callers supply future observations."""
    h=[r for r in hist if w-4<=r[0]<w]
    if len(h)<2:return None
    h=sorted(h);last,pos,t,*_=h[-1]
    if pos not in START or any(r[1]!=pos for r in h):return None
    if not (last==w-1 or (last==w-2 and t and (w-1,t) not in game)):return None
    recent=[r for r in h if r[0]>=w-2];old=[r for r in h if r[0]<w-2]
    if not recent or max(r[3] for r in recent)>=START[pos]:return None
    # Same-team observations only for share features; absence is not inferred activity.
    newshare=[r[5] for r in recent if t and r[2]==t]
    oldshare=[r[5] for r in old if t and r[2]==t]
    share=float(np.mean(newshare)) if newshare else 0.
    return dict(position=pos,rb=int(pos=="RB"),te=int(pos=="TE"),ppr2=sum(r[3] for r in recent)/2,
      ppr4=sum(r[3] for r in h)/4,last=h[-1][3],count4=len(h),count2=len(recent),
      opp2=sum(r[4] for r in recent)/2,opp4=sum(r[4] for r in h)/4,
      opp_change=(sum(r[4] for r in recent)-sum(r[4] for r in old))/2,
      opp_floor=min(r[4] for r in recent) if len(recent)==2 else 0.,
      share2=share,share_change=share-float(np.mean(oldshare)) if oldshare and newshare else 0.,
      leader_gap=h[-1][6]-h[-1][5] if t else 0.,team_known=int(bool(t)),
      games2=sum((j,t) in game for j in (w+1,w+2)),latest=last,team=t or "")

def fit_upside(raw_by_year,schedule):
    panel=[]
    for y,raw in raw_by_year.items():
        obs=observations(raw);game,_=v2.kickoff_index(schedule,y);hist=defaultdict(list)
        for w in range(1,13):
            if w>=5 and max(t for (wk,_),t in game.items() if wk==w-1)+pd.Timedelta(hours=6)<=aq.waiver_cutoff(min(t for (wk,_),t in game.items() if wk==w)):
                for p,h in hist.items():
                    x=features(h,w,game)
                    if x is None:continue
                    pos=x["position"];th=START[pos]
                    future=[obs.get((j,p)) for j in range(w,w+3)]
                    pts=[r[3] if r is not None else np.nan for r in future]
                    hits=[np.isfinite(v) and v>=th for v in pts[1:]]
                    documented=int(all(hits))
                    unresolved=int(not documented and all(hit or not np.isfinite(v) for hit,v in zip(hits,pts[1:])))
                    early=int(documented and np.isfinite(pts[0]) and pts[0]<th)
                    rolejump=int(documented and all(r is not None and r[2]==x["team"] and r[5]>=x["share2"]+.10 for r in future[1:]) and bool(x["team"]))
                    panel.append(dict(season=y,week=w,pid=p,**x,actual0=pts[0],actual1=pts[1],actual2=pts[2],
                      documented=documented,unresolved=unresolved,strict_early=early,share_jump=rolejump,
                      future_floor=min(pts[1:]) if documented else np.nan))
            for (wk,p),r in obs.items():
                if wk==w:hist[p].append(r)
    f=pd.DataFrame(panel);f.to_csv(OUT/"upside_training_panel.csv",index=False)
    scores=[];fits=[]
    for y in YEARS:
        tr=f[f.season.lt(y)];te=f[f.season.eq(y)].copy()
        assert tr.season.max()<y
        # Documented sustained breakout, not imputed zero points or certain injury outcomes.
        assert tr.documented.nunique()==2
        for name,cols in [("recent_model",BASE),("role_model",ROLE)]:
            est=make_pipeline(StandardScaler(),LogisticRegression(C=1.,max_iter=2000,random_state=0))
            est.fit(tr[cols],tr.documented)
            te[name]=est.predict_proba(te[cols])[:,1]
        floors=tr[tr.documented.eq(1)].groupby("position").future_floor.mean().to_dict()
        assert set(floors)==set(START)
        te["floor"]=te.position.map(floors)
        fits.append(dict(season=y,training_seasons=sorted(tr.season.unique()),training_rows=len(tr),training_hits=int(tr.documented.sum()),floors=floors))
        scores.append(te)
    scores=pd.concat(scores,ignore_index=True)
    scores.to_csv(OUT/"upside_scored.csv",index=False)
    diagnostics=[]
    for (pos,),g in scores.groupby(["position"]):
        for scope,h in [("all",g),("resolved",g[g.unresolved.eq(0)]),*[(str(y),q) for y,q in g.groupby("season")]]:
            for name in ("recent_model","role_model"):
                diagnostics.append(dict(position=pos,scope=scope,model=name,n=len(h),hits=int(h.documented.sum()),strict_early=int(h.strict_early.sum()),
                 unresolved=int(h.unresolved.sum()),share_jumps=int(h.share_jump.sum()),mean_probability=float(h[name].mean()),
                 brier=float(brier_score_loss(h.documented,h[name])),ap=float(average_precision_score(h.documented,h[name])) if h.documented.sum() else None))
    lookup={(int(r.season),int(r.week),r.pid):(float(r.role_model),float(r.floor)) for r in scores.itertuples()}
    return lookup,fits,diagnostics,scores

class Week(bi.Week):
    def __init__(self,groups,base,role,adaptive,fmt,horizon,eligible,w,upside=None):
        super().__init__(groups,base,role,adaptive,fmt,horizon,eligible,w)
        upside=upside or {}
        self.prob=np.array([upside.get(p,(0.,0.))[0] for p in self.ids])
        self.floor=np.array([upside.get(p,(0.,0.))[1] for p in self.ids])
        self.extra=[]
        self.extra_value=self.prob*np.maximum(0.,self.floor-self.values["role"])

    def extra_shortlist(self,free,short):
        # Additional options only for expanded focal policies; opponents stay fixed.
        more=[]
        for g in range(len(self.req)):
            pool=[self.idx[p] for p in free if p not in short and self.group[self.idx[p]]==g and self.extra_value[self.idx[p]]>0]
            more.extend(self.ids[i] for i in sorted(pool,key=lambda i:(-self.extra_value[i],self.ids[i]))[:EXTRA_COUNT])
        return sorted(more)

    def upside_utility(self,mat,market):
        base=self.surplus(mat,"role",market)
        gr=self.group[mat];vv=self.values["role"][mat];bonus=np.zeros(len(mat))
        for j,unavail in enumerate(self.block):
            if j==0:continue # no immediate-breakout bonus
            val=np.where(unavail[mat],-np.inf,vv);points,mask=self.starters(gr,val)
            # Only eligible future bench players. Upgrade one player to the
            # estimated conditional sustained production floor; reoptimize.
            rows,slots=np.where(~mask&np.isfinite(val)&(self.prob[mat]>0)&(self.floor[mat]>vv))
            if not len(rows):continue
            alt=val[rows].copy();idx=mat[rows,slots]
            alt[np.arange(len(rows)),slots]=self.floor[idx]
            after,_=self.starters(gr[rows],alt)
            # First-order additive marginal premium; joint promotions not modeled.
            bonus+=np.bincount(rows,weights=self.prob[idx]*np.maximum(after-points[rows],0.),minlength=len(mat))
        return base+bonus/len(self.block)

    def propose(self,roster,short,arm,market,hurdle=1.):
        if arm=="reserve_expanded":
            return super().propose(roster,sorted(set(short)|set(self.extra)),"reserve_surplus",market,hurdle)
        if arm not in ("upside_fixed","upside_expanded"):
            return super().propose(roster,short,arm,market,hurdle)
        if arm=="upside_expanded":short=sorted(set(short)|set(self.extra))
        if not short:return []
        orig=np.array([self.idx[p] for p in roster]);r=len(orig);cand=np.array([self.idx[p] for p in short])
        rep=np.repeat(cand,r);drops=np.tile(np.arange(r),len(cand))
        mat=np.tile(orig,(len(rep),1));mat[np.arange(len(rep)),drops]=rep
        gr=self.group[mat]
        counts=np.stack([(gr==j).sum(1) for j in range(len(self.req))],axis=1)
        ok=(counts>=self.req).all(1)&(counts[:,self.qb]<=2)&((counts-self.req).sum(1)-(counts[:,self.qb]-self.req[self.qb])>=self.flex)
        mat,rep,drops=mat[ok],rep[ok],drops[ok]
        if not len(mat):return []
        gain=self.upside_utility(mat,market)-self.upside_utility(orig[None,:],market)[0]
        order=sorted(np.flatnonzero(gain>hurdle+1e-8),key=lambda i:(-round(float(gain[i]),10),self.ids[rep[i]],roster[drops[i]]))
        result=[];seen=set()
        for i in order:
            p=self.ids[rep[i]]
            if p in seen:continue
            result.append(dict(add=p,drop=roster[drops[i]],gain=float(gain[i])))
            seen.add(p)
            if len(result)==comp.MAX_CLAIMS:break
        return result

def settle_room(state,ctx,focal,arm,priority,enabled,y):
    free=ctx.eligible-{p for r in state["teams"] for p in r}
    short=ctx.shortlist(free,set()) if enabled else []
    ctx.extra=ctx.extra_shortlist(free,short) if enabled and arm.endswith("expanded") else []
    assert not set(ctx.extra)&set(short) and set(ctx.extra)<=free
    logs,market=lv.settle_room(state,ctx,focal,arm,priority,enabled,y)
    q=logs[focal];q["added_from_expansion"]=q["add"] in ctx.extra;q["extra_candidates"]=len(ctx.extra)
    return logs,market

def test():
    bi.test()
    fmt={"required":{"QB":1,"RB":1,"REC":1},"flex":1}
    g={"q":"QB","r":"RB","a":"REC","b":"REC","x":"REC","d":"REC"}
    v={"q":12.,"r":10.,"a":8.,"b":5.,"x":4.,"d":3.}
    h=[set(),set(),set()]
    ctx=Week(g,v,v,v,fmt,h,{"x","d"},5,{"x":(.5,16.)})
    mat=np.array([[ctx.idx[p] for p in q] for q in [["q","r","a","b","x"],["q","r","a","b","d"]]])
    market=np.zeros((3,3))
    b=ctx.surplus(mat,"role",market);u=ctx.upside_utility(mat,market)
    assert u[0]>b[0] and u[1]==b[1]
    assert ctx.extra_shortlist({"x","d"},[])==["x"]
    ctx.block[1:,ctx.idx["x"]]=True
    assert np.allclose(ctx.upside_utility(mat,market),ctx.surplus(mat,"role",market))
    hist=[(w,"RB","T",4.,5.,.2,.8) for w in range(1,8)]
    game={(w,"T"):1 for w in range(1,9)}
    assert features(hist,5,game)==features(hist[:4],5,game)
    print("UPSIDE_TIME_ROSTER_EXPANSION_TESTS_PASS",flush=True)

def grade_additions(cl,r,scores):
    moves=cl[cl.focal&cl.moved].copy()
    cols=["season","week","pid","role_model","floor","documented","strict_early","unresolved","share_jump"]
    moves=moves.merge(scores[cols],left_on=["season","week","add"],right_on=["season","week","pid"],how="left",validate="many_to_one")
    rosters={(int(q.season),q.format,int(q.seat),int(q.week),q.policy):(set(q.roster.split("|")),set(q.starters.split("|"))) for q in r.itertuples()}
    retained=[];used=[]
    for q in moves.itertuples():
        paths=[rosters[q.season,q.format,q.seat,j,q.policy] for j in (q.week+1,q.week+2)]
        retained.append(all(q.add in x[0] for x in paths));used.append(any(q.add in x[1] for x in paths))
    moves["retained_both"]=retained;moves["started_future"]=used
    moves.to_csv(OUT/"acquisition_upside_receipts.csv",index=False)
    results=[]
    for (fmt,arm),g in moves.groupby(["format","policy"]):
        scored=g[g.role_model.notna()];hits=scored[scored.strict_early.eq(1)]
        results.append(dict(format=fmt,policy=arm,moves=len(g),low_prior_scored=len(scored),documented=int(scored.documented.sum()),strict_early=len(hits),
          unique_early=int(hits[["season","week","add"]].drop_duplicates().shape[0]),early_retained=int(hits.retained_both.sum()),early_started=int(hits.started_future.sum()),
          unresolved=int(scored.unresolved.sum()),share_jump=int(scored.share_jump.sum()),expanded_adds=int(g.added_from_expansion.eq(True).sum())))
    return results

def summarize(f):
    res=[];common=[]
    for (tier,fmt,arm,ref),g in f.groupby(["tier","format","arm","reference"]):
        for scope,h in [("all",g),("transactions",g[g.week.le(12)]),("followthrough",g[g.week.gt(12)])]:
            q=h[h.delta.notna()];annual=q.groupby("season").delta.mean()
            complete=q.groupby(["season","seat"]).delta.agg(["size","sum"]);complete=complete[complete["size"].eq(h.week.nunique())]
            res.append(dict(tier=tier,format=fmt,arm=arm,reference=ref,scope=scope,attempts=len(h),resolved=len(q),mean=float(q.delta.mean()),changed=int(q.changed.sum()),by_year=annual.to_dict(),positive_years=int(annual.gt(1e-8).sum()),complete_rooms=len(complete),complete_mean_sum=float(complete["sum"].mean())))
    for (tier,fmt),g in f.groupby(["tier","format"]):
        for scope,h in [("all",g),("transactions",g[g.week.le(12)]),("followthrough",g[g.week.gt(12)])]:
            q=h.pivot(index=["season","seat","week"],columns=["arm","reference"],values="delta").dropna()
            common.append(dict(tier=tier,format=fmt,scope=scope,n=len(q),attempts=h[["season","seat","week"]].drop_duplicates().shape[0],
               means=[dict(arm=x,reference=y,mean=float(q[(x,y)].mean()),by_year=q[(x,y)].groupby("season").mean().to_dict()) for x,y in COMPS]))
    return res,common

def main():
    test();OUT.mkdir(exist_ok=True);l.OUT=OUT;lv.OUT=OUT
    cont=json.loads(l.MANIFEST.read_text());assert cont==json.loads((l.CONT/"summary.json").read_text())
    prev=json.loads(c.PREV_MANIFEST.read_text());assert prev==json.loads((c.PREV/"summary.json").read_text())
    old=json.loads(a.ORIGINAL.read_text());assert old==json.loads((a.FROZEN/"summary.json").read_text())
    ini=pd.read_csv(a.FROZEN/"rosters.csv",keep_default_na=False);ini=ini[ini.week.eq(1)&ini.arm.eq("adaptive_waiver")]
    om=json.loads((s.d.OLD/"summary.json").read_text());sp=s.d.OLD/"schedule.csv";mp=s.d.OLD/"master.csv";a.verify_file(sp,om);a.verify_file(mp,om)
    schedule=pd.read_csv(sp,low_memory=False);master=pd.read_csv(mp,low_memory=False)
    rolemanifest=json.loads(c.ROLE_MANIFEST.read_text());assert rolemanifest==json.loads((c.ROLE/"summary.json").read_text())
    assert sha(c.ROLE/"trades.csv")==rolemanifest["receipts"]["trades.csv"]["sha256"]
    events,cross,_=c.trades(pd.read_csv(c.ROLE/"trades.csv",low_memory=False),master)
    z=s.d.verified_inputs();raw_by_year={y:s.load_weeks(y).sort_values(["week","player_id"]) for y in range(2018,2025)}
    fit,receipts=lv.fit_alpha(z,raw_by_year,schedule)
    upfit,upreceipts,updiag,upscores=fit_upside(raw_by_year,schedule)
    print("UPSIDE_FIT_COMPLETE",len(upscores),flush=True)
    print("ALPHA_FIT_COMPLETE",flush=True)
    claimslog=[];rosterlog=[];pairlog=[];markets=[];draft_checks=0;deep_checks=0;skips=[]
    for y in YEARS:
        raw=raw_by_year[y]
        universe=set(raw.player_id.astype(str))|{s.key_for(r) for r in z[z.season.eq(y)].itertuples()}
        roster,clubs,snaps,inj,game,sched,dates,report=l.audit_sources(prev,cont,y,master,schedule,universe,raw,events,cross)
        tstat=l.stat_team(raw);out=l.recorded_outcomes(raw);cache={}
        def actual(w,p,tier):
            if (w,p) in out:return out[(w,p)]
            k=(w,p)
            if k not in cache:
                ev=a.evidence(w,p,roster,snaps,cross,sched,True);co,_=c.continuity(w,p,ev,roster,clubs,dates,cross,events);il=c.out_label(w,p,ev,roster,inj,dates,cross)
                cache[k]=(ev,co,il)
            return 0. if c.accept(tier,*cache[k]) else np.nan
        for fname,template in s.d.FORMATS.items():
          for depth in DEPTHS:
            fmt=copy.deepcopy(template);fmt["bench"]=depth;fmt_name=f"{fname}_b{depth}"
            board,keys,groups,prior=group_board(z,y,fmt)
            n=fmt["teams"];repls={m:s.d.replacement(board,fmt,m) for m in s.d.FIELDS}
            warm={};states={}
            for seat in range(n):
                rng=np.random.default_rng(np.random.SeedSequence([20261218,y,n,seat]))
                noise=np.maximum(.5,board.adp+rng.normal(size=len(board.adp))*board.std)
                draft_fn=s.full_draft if depth==2 else deep_draft
                draft,_=draft_fn(board,fmt,seat,noise,"market_value" if n==8 else "starter_scarcity",repls)
                room=[[keys[i] for i in team] for team in draft]
                assert len({p for r in room for p in r})==sum(map(len,room)) and all(s.signature(r,groups,fmt) for r in room)
                if depth==2:
                    expected=ini[ini.season.eq(y)&ini.format.eq(fname)&ini.seat.eq(seat+1)].iloc[0].roster.split("|")
                    assert room[seat]==expected;draft_checks+=1
                else:deep_checks+=1
                warm[seat]=comp.initialize(room)
            weekly,rawkey=inputs(raw,fmt);history=defaultdict(list);usage=defaultdict(list)
            for w in range(1,15):
                base=s.forecasts(prior,groups,history,w);role=aq.acquisition_values(base,groups,usage)
                av=adaptive_values(base,groups,usage,fit,y,fname)
                first=min(t for (wk,_),t in game.items() if wk==w);cut=aq.waiver_cutoff(first);enabled=3<=w<=12
                if w>1:
                    last=max(t for (wk,_),t in game.items() if wk==w-1)
                    if last+pd.Timedelta(hours=6)>cut:
                        if enabled:skips.append((y,fmt_name,w))
                        enabled=False
                    assert last+pd.Timedelta(hours=6)<=first-l.MARGIN
                pr={k:v for k,v in roster.items() if k[0]<w};pt={k:v for k,v in tstat.items() if k[0]<w};reps={p:r for (wk,p),r in report.items() if wk==w}
                tw={p:l.eligible_team(w,p,pr,pt,game,reps.get(p),cut,events) for p in groups}
                tl={p:l.eligible_team(w,p,pr,pt,game,reps.get(p),first,events) for p in groups}
                horizon=[]
                for j in range(w,min(w+3,15)):
                    block={p for p,t in tw.items() if t is not None and (j,t) not in sched}
                    if j==w:block|={p for p,r in reps.items() if p in tw and r[1]=="out" and r[2]<cut-l.MARGIN and r[0]==tw[p]}
                    horizon.append(block)
                eligible={p for p,h in history.items() if len(h)>=2 and (h[-1][0]==w-1 or (h[-1][0]==w-2 and tw[p] is not None and (w-1,tw[p]) not in sched))}
                if w==5:
                    for seat in range(n):
                        for arm in ARMS:states[(seat,arm)]=copy.deepcopy(warm[seat])
                ups={p:upfit.get((y,w,p),(0.,0.)) for p in groups}
                # Known dated-out players may have future upside, but current
                # role utility still obeys the same horizon availability masks.
                ctx=Week(groups,base,role,av,fmt,horizon,eligible,w,ups)
                priority=[(y+w+i)%n for i in range(n)]
                if w<5:
                    if enabled:
                        for seat in range(n):settle_room(warm[seat],ctx,seat,"baseline",priority,True,y)
                else:
                    for seat in range(n):
                        chosen={};conflict=False
                        for arm in ARMS:
                            state=states[(seat,arm)];logs,market=settle_room(state,ctx,seat,arm,priority,enabled,y)
                            claimslog.extend(dict(season=y,format=fmt_name,seat=seat+1,week=w,policy=arm,enabled=enabled,**q) for q in logs)
                            markets.extend(dict(season=y,format=fmt_name,seat=seat+1,week=w,policy=arm,**q) for q in market)
                            own=state["teams"][seat];tm={p:tl[p] for p in own};plan=l.plan(own,groups,base,fmt,tm,game,w,reps,True);chosen[arm]=plan["starters"]
                            for p,t in tm.items():
                                if t is None:continue
                                ot=tstat.get((w,p));rt,rs=roster.get((w,p),(None,None))
                                if (ot and ot!=t) or (rt and rs in c.CONTRACTED and rt!=t):conflict=True
                            rosterlog.append(dict(season=y,format=fmt_name,seat=seat+1,week=w,policy=arm,roster="|".join(own),starters="|".join(plan["starters"]),empty=len(l.slots(fmt))-len(plan["starters"])))
                        for tier in TIERS:
                            points={p:v for p in {i for q in chosen.values() for i in q} if np.isfinite(v:=actual(w,p,tier))}
                            for aa,bb in COMPS:
                                delta=s.paired_delta(chosen[aa],chosen[bb],points) if not conflict else np.nan
                                pairlog.append(dict(season=y,format=fmt_name,seat=seat+1,week=w,tier=tier,arm=aa,reference=bb,delta=delta,changed=set(chosen[aa])!=set(chosen[bb]),team_conflict=conflict))
                update(w,weekly,rawkey,groups,history,usage)
            print("HIDDEN_UPSIDE_FORMAT_COMPLETE",y,fmt_name,flush=True)
    assert draft_checks==80 and deep_checks==80
    f=pd.DataFrame(pairlog);cl=pd.DataFrame(claimslog);r=pd.DataFrame(rosterlog);m=pd.DataFrame(markets)
    assert len(r)==11200 and len(f)==43200
    assert sha(PRIOR/"focal_rosters.csv")==PRIOR_SHA
    prior=pd.read_csv(PRIOR/"focal_rosters.csv",keep_default_na=False)
    old=prior[prior.policy.isin(ARMS[:4])].reset_index(drop=True)
    new=r[r.policy.isin(ARMS[:4])].reset_index(drop=True)
    pd.testing.assert_frame_equal(old,new,check_dtype=False)
    print("EXACT_CONTROL_ROSTER_REPLICATION",len(old),flush=True)
    res,common=summarize(f);diag=[];scarcity=[]
    added=grade_additions(cl,r,upscores)
    for (fmt,arm,style),g in cl[cl.enabled].groupby(["format","policy","style"]):
        diag.append(dict(format=fmt,policy=arm,style=style,manager_weeks=len(g),submitted=int(g.claims.gt(0).sum()),moved=int(g.moved.sum()),contested=int(g.top_contested.sum()),first_lost=int(g.first_lost.sum()),fallback=int(g["rank"].gt(1).sum()),no_claim=int(g.claims.eq(0).sum())))
    for (fmt,arm,group),g in m.groupby(["format","policy","group"]):
        scarcity.append(dict(format=fmt,policy=arm,group=group,n=len(g),mean_free=float(g.free_in_pool.mean()),mean_replacement=float(g.replacement.mean()),mean_adaptive_replacement=float(g.adaptive_replacement.mean()),zero_group_weeks=int(g.replacement_count_min.eq(0).sum())))
    f.to_csv(OUT/"paired.csv",index=False);r.to_csv(OUT/"focal_rosters.csv",index=False);cl.to_csv(OUT/"claims.csv",index=False);m.to_csv(OUT/"replacement_market.csv",index=False)
    report=clean(dict(experiment="FI-SEASON-011",status="EXPLORATORY_HIDDEN_UPSIDE",control_replication=len(old),upside_fit=upreceipts,upside_validation=updiag,upside_training_sha=sha(OUT/"upside_training_panel.csv"),acquisition_upside=added,training_rows=sum(1 for _ in open(OUT/"upside_training_panel.csv"))-1,test_rows=len(upscores),tests_passed=True,shallow_draft_checks=draft_checks,deep_draft_checks=deep_checks,
      roster_weeks=len(r),paired_contrasts=len(f),claim_rows=len(cl),skipped_cutoffs=skips,alpha_fit=receipts,comparisons=res,common=common,claims=diag,scarcity=scarcity,
      limits=["2021–24 reused historical seasons, 80 paired shallow draft rooms plus 80 five-bench rooms. Same draft seeds and policy, deeper rooms redrafted with three extra bench slots and preseason global remaining-inventory feasibility guard; not same ownership. W3–4 common warmup, W5–12 transactions, W5–14 scoring. No moves W13–14.",
      "All competitors persistent, one successful claim/week, rotating priority and three fallback claims; fixed deterministic mix of recent, opportunity, patient (>2 utility gain), periodic (alternate weeks). Not actual managers or FAAB. Common shortlist top 3 per group by base, fixed and adaptive model.",
      "Fixed marginal utility = three-week starter points + 20% bench raw forecast, reserve-surplus = same starting utility plus 20% of positive bench excess over top-five median eligible unowned positional forecast by room/week/horizon. Empty replacement group zero floor, no guaranteed acquisition. Tie deterministic, no watch bonus.",
      "Four controls exactly reproduced FI-SEASON-010. Focal-only expansion adds up to three extra candidates per roster group ranked by estimated documented sustained-upside probability times conditional floor minus fixed opportunity forecast. Opponents keep old shortlist; comparisons include expansion without extra utility.",
      "RB/WR/TE panel: at least two prior scoring records in preceding four weeks; latest last week or known bye exception; recent recorded production below positional threshold (RB/WR 12 PPR, TE 10). Logistic role/recent models fit prior seasons only; target both W+1 and W+2 score at threshold, no score row imputation. Unknown possible events flagged; documented probability not true breakout probability. Strict early requires recorded W below threshold. Opportunity share is based on scoring-row weighted touches among same NFL position and team, not depth-chart confirmation or snap share.",
      "Upside utility adds first-order expected marginal future starting improvement to reserve-surplus utility only for projected nonstarters in W+1/W+2. Probability times positive lineup improvement when replacing projection with prior-season mean minimum of two documented hit scores; no current premium; no joint promotions, no assumption of guaranteed tenure, no forecast change. Conditional floor is group mean, not guaranteed player-specific result.",
      "Acquisition receipts grade actual focal winning claims after simulation, count repeated synthetic room events separately and deduplicate within format; retention both future rosters and any future starting use. Not actual managers or confirmed injury-driven role transitions.",
      "Common-support paired recorded/inferred/sensitivity outcome grading; correlated rooms and formats, missing data, retrospective injury/team timestamps and schedules. No actual league ownership, no independent ESPN superiority, no season-title inference. No live actions."]))
    (OUT/"summary.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
    print("HIDDEN_UPSIDE_COMPLETE",len(r),len(f),len(cl),flush=True)
    print("COMMON",json.dumps([x for x in report["common"] if x["tier"]=="recorded" and x["scope"]=="all"]),flush=True)
if __name__=="__main__":main()
