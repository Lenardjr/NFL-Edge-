"""FI-SEASON-010: backup insurance vs fixed reserve credit. Research only."""
from collections import defaultdict
from pathlib import Path
import copy,json
import numpy as np
import pandas as pd
import fi_season_league_value as lv
from fi_season_league_value import s,a,c,v2,l,aq,comp,clean,sha,group_board,inputs,update,deep_draft,adaptive_values,TIERS,YEARS,DEPTHS

OUT=Path("fi_season_backup_insurance")
ARMS=("baseline","opportunity","reserve_surplus","starter_only","insurance","insurance_access")
COMPS=(("opportunity","baseline"),("reserve_surplus","baseline"),("reserve_surplus","opportunity"),("starter_only","reserve_surplus"),("insurance","starter_only"),("insurance","reserve_surplus"),("insurance_access","insurance"),("insurance_access","reserve_surplus"),("insurance_access","baseline"))
PRIOR=Path("fi_season_league_value")
PRIOR_SHA="b366c4d3f94e6d818d3652b4f4eb2f13287a3c0095e43ac4e27f35b2a7da297a"

def bucket(h,w):return "regular" if sum(w-4<=x[0]<w for x in h)>=3 else "limited"

def fit_risk(raw_by_year,schedule):
    # Previous-season labels ONLY; recorded absence is not injury or official inactivity.
    panel=[]
    for y,raw in raw_by_year.items():
        game,_=v2.kickoff_index(schedule,y)
        team=l.stat_team(raw);hist=defaultdict(list)
        for w in range(1,15):
            if w>=5 and max(t for (wk,_),t in game.items() if wk==w-1)+pd.Timedelta(hours=6)<=aq.waiver_cutoff(min(t for (wk,_),t in game.items() if wk==w)):
                for p,h in hist.items():
                    if len(h)<2:continue
                    last,pos,club=h[-1]
                    if not club or not (last==w-1 or (last==w-2 and (w-1,club) not in game)):continue
                    for j in range(min(3,15-w)):
                        if (w+j,club) not in game:continue
                        observed=team.get((w+j,p))
                        if observed is not None and observed!=club:continue
                        panel.append(dict(season=y,week=w,pid=p,position=pos,bucket=bucket(h,w),horizon=j,missing=int((w+j,p) not in team)))
            for r in raw[raw.week.eq(w)].itertuples():
                p=str(r.player_id);pos=str(r.position)
                if pos in ("QB","RB","WR","TE"):hist[p].append((w,pos,team.get((w,p))))
    f=pd.DataFrame(panel);f.to_csv(OUT/"absence_training_panel.csv",index=False)
    fit={};receipts=[];validation=[]
    for y in YEARS:
        tr=f[f.season.lt(y)];te=f[f.season.eq(y)].copy()
        assert tr.season.max()<y
        for (pos,j),g in tr.groupby(["position","horizon"]):
            prior=float(g.missing.mean())
            for b in ("regular","limited"):
                q=g[g.bucket.eq(b)];p=(q.missing.sum()+20*prior)/(len(q)+20)
                fit[y,pos,j,b]=float(p)
                receipts.append(dict(season=y,position=pos,horizon=int(j),bucket=b,n=len(q),missing=int(q.missing.sum()),prob=float(p),training_seasons=sorted(tr.season.unique())))
        te["prediction"]=[fit[y,r.position,r.horizon,r.bucket] for r in te.itertuples()]
        for (pos,j),g in te.groupby(["position","horizon"]):
            validation.append(dict(season=y,position=pos,horizon=int(j),n=len(g),observed=float(g.missing.mean()),predicted=float(g.prediction.mean()),brier=float(np.mean((g.prediction-g.missing)**2))))
    return fit,receipts,validation

class Week(lv.Week):
    def __init__(self,groups,base,role,adaptive,fmt,horizon,eligible,w,risk=None):
        super().__init__(groups,base,role,adaptive,fmt,horizon,eligible,w)
        self.risk=np.zeros(self.block.shape) if risk is None else np.array([[risk[j,p] for p in self.ids] for j in range(len(horizon))])
        self.access=0.; self.fallback=np.zeros((len(horizon),len(self.req)))

    def starters(self,gr,val):
        rr=np.arange(len(val))[:,None];start=np.zeros(val.shape,bool)
        for g,n in enumerate(self.req):
            q=np.where(gr==g,val,-np.inf)
            ix=np.argsort(-q,axis=1,kind="stable")[:,:n]
            start[rr,ix]|=np.isfinite(q[rr,ix])
        q=np.where(~start&(gr!=self.qb),val,-np.inf)
        ix=np.argsort(-q,axis=1,kind="stable")[:,:self.flex]
        start[rr,ix]|=np.isfinite(q[rr,ix])
        return np.where(start,val,0.).sum(1),start

    def insured(self,mat,arm):
        gr=self.group[mat];vv=self.values["role"][mat];total=np.zeros(len(mat))
        for j,unavail in enumerate(self.block):
            val=np.where(unavail[mat],-np.inf,vv)
            points,mask=self.starters(gr,val)
            if arm=="starter_only":
                total+=points;continue
            # Only first-order, one unavailable starter at a time. No joint shocks.
            rows,slots=np.where(mask)
            sv=val[rows].copy();sg=gr[rows];sv[np.arange(len(rows)),slots]=-np.inf
            after,_=self.starters(sg,sv)
            loss=np.maximum(points[rows]-after,0.)
            if arm=="insurance_access" and j>0 and self.access>0:
                g=gr[rows,slots];fallback=self.fallback[j,g]
                with_repl,_=self.starters(np.column_stack([sg,g]),np.column_stack([sv,np.where(fallback>0,fallback,-np.inf)]))
                recover=np.minimum(loss,np.maximum(with_repl-after,0.))
                loss-=self.access*recover
            penalty=np.bincount(rows,weights=self.risk[j,mat[rows,slots]]*loss,minlength=len(mat))
            total+=points-penalty
        return total/len(self.block)

    def propose(self,roster,short,arm,market,hurdle=1.):
        if arm in ("baseline","opportunity","reserve_surplus","adaptive_surplus"):
            return super().propose(roster,short,arm,market,hurdle)
        if not short:return []
        orig=np.array([self.idx[p] for p in roster]);r=len(orig);cand=np.array([self.idx[p] for p in short])
        rep=np.repeat(cand,r);drops=np.tile(np.arange(r),len(cand))
        mat=np.tile(orig,(len(rep),1));mat[np.arange(len(rep)),drops]=rep
        gr=self.group[mat]
        counts=np.stack([(gr==j).sum(1) for j in range(len(self.req))],axis=1)
        ok=(counts>=self.req).all(1)&(counts[:,self.qb]<=2)&((counts-self.req).sum(1)-(counts[:,self.qb]-self.req[self.qb])>=self.flex)
        mat,rep,drops=mat[ok],rep[ok],drops[ok]
        if not len(mat):return []
        gain=self.insured(mat,arm)-self.insured(orig[None,:],arm)[0]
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
    submits,wins=state.get("access_counts",(0,0))
    ctx.access=(2+wins)/(4+submits)
    if arm=="insurance_access" and enabled:
        free=ctx.eligible-{p for r in state["teams"] for p in r}
        # Exclude the entire shared shortlist: the proxy cannot double count
        # acquired players, and is deliberately conservative.
        ctx.fallback,_=ctx.market(free-set(ctx.shortlist(free,set())),"role")
    logs,market=lv.settle_room(state,ctx,focal,arm,priority,enabled,y)
    q=logs[focal];q["prior_claim_access"]=ctx.access
    state["access_counts"]=(submits+int(q["claims"]>0),wins+int(q["moved"]))
    return logs,market

def test():
    lv.test()
    fmt={"required":{"QB":1,"RB":1,"REC":1},"flex":1}
    g={"q":"QB","r":"RB","a":"REC","b":"REC","q2":"QB","d":"REC"}
    v={"q":12.,"r":10.,"a":8.,"b":5.,"q2":4.,"d":1.}
    ctx=Week(g,v,v,v,fmt,[set(),set()],set(g),5)
    mat=np.array([[ctx.idx[p] for p in r] for r in [["q","r","a","b","q2"],["q","r","a","b","d"]]])
    assert np.allclose(ctx.insured(mat,"insurance"),ctx.insured(mat,"starter_only"))
    ctx.risk[:,ctx.idx["q"]]=.5
    assert ctx.insured(mat,"insurance")[0]>ctx.insured(mat,"insurance")[1]
    ctx.access=1.;ctx.fallback[:,ctx.qb]=8.
    assert np.all(ctx.insured(mat,"insurance_access")>=ctx.insured(mat,"insurance"))
    assert np.all(ctx.insured(mat,"insurance_access")<=ctx.insured(mat,"starter_only"))
    print("INSURANCE_TESTS_PASS",flush=True)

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
    riskfit,riskreceipt,riskvalidation=fit_risk(raw_by_year,schedule)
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
                rawpos={str(r.player_id):str(r.position) for r in raw[raw.week.lt(w)].itertuples()}
                # REC combines WR/TE; use prior observed NFL position where present.
                risk={}
                for j in range(len(horizon)):
                    for p,g in groups.items():
                        pos=rawpos.get(p,g)
                        if pos not in ("QB","RB","WR","TE"):pos="WR"
                        risk[j,p]=riskfit[y,pos,j,bucket(history.get(p,[]),w)]
                ctx=Week(groups,base,role,av,fmt,horizon,eligible,w,risk)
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
            print("BACKUP_INSURANCE_FORMAT_COMPLETE",y,fmt_name,flush=True)
    assert draft_checks==80 and deep_checks==80
    f=pd.DataFrame(pairlog);cl=pd.DataFrame(claimslog);r=pd.DataFrame(rosterlog);m=pd.DataFrame(markets)
    assert len(r)==9600 and len(f)==43200
    assert sha(PRIOR/"focal_rosters.csv")==PRIOR_SHA
    prior=pd.read_csv(PRIOR/"focal_rosters.csv",keep_default_na=False)
    old=prior[prior.policy.isin(ARMS[:3])].reset_index(drop=True)
    new=r[r.policy.isin(ARMS[:3])].reset_index(drop=True)
    pd.testing.assert_frame_equal(old,new,check_dtype=False)
    print("EXACT_CONTROL_ROSTER_REPLICATION",len(old),flush=True)
    res,common=summarize(f);diag=[];scarcity=[]
    for (fmt,arm,style),g in cl[cl.enabled].groupby(["format","policy","style"]):
        diag.append(dict(format=fmt,policy=arm,style=style,manager_weeks=len(g),submitted=int(g.claims.gt(0).sum()),moved=int(g.moved.sum()),contested=int(g.top_contested.sum()),first_lost=int(g.first_lost.sum()),fallback=int(g["rank"].gt(1).sum()),no_claim=int(g.claims.eq(0).sum())))
    for (fmt,arm,group),g in m.groupby(["format","policy","group"]):
        scarcity.append(dict(format=fmt,policy=arm,group=group,n=len(g),mean_free=float(g.free_in_pool.mean()),mean_replacement=float(g.replacement.mean()),mean_adaptive_replacement=float(g.adaptive_replacement.mean()),zero_group_weeks=int(g.replacement_count_min.eq(0).sum())))
    f.to_csv(OUT/"paired.csv",index=False);r.to_csv(OUT/"focal_rosters.csv",index=False);cl.to_csv(OUT/"claims.csv",index=False);m.to_csv(OUT/"replacement_market.csv",index=False)
    report=clean(dict(experiment="FI-SEASON-010",status="EXPLORATORY_BACKUP_INSURANCE",control_replication=len(old),risk_fit=riskreceipt,risk_validation=riskvalidation,risk_training_sha=sha(OUT/"absence_training_panel.csv"),tests_passed=True,shallow_draft_checks=draft_checks,deep_draft_checks=deep_checks,
      roster_weeks=len(r),paired_contrasts=len(f),claim_rows=len(cl),skipped_cutoffs=skips,alpha_fit=receipts,comparisons=res,common=common,claims=diag,scarcity=scarcity,
      limits=["2021–24 reused historical seasons, 80 paired shallow draft rooms plus 80 five-bench rooms. Same draft seeds and policy, deeper rooms redrafted with three extra bench slots and preseason global remaining-inventory feasibility guard; not same ownership. W3–4 common warmup, W5–12 transactions, W5–14 scoring. No moves W13–14.",
      "All competitors persistent, one successful claim/week, rotating priority and three fallback claims; fixed deterministic mix of recent, opportunity, patient (>2 utility gain), periodic (alternate weeks). Not actual managers or FAAB. Common shortlist top 3 per group by base, fixed and adaptive model.",
      "Fixed marginal utility = three-week starter points + 20% bench raw forecast, reserve-surplus = same starting utility plus 20% of positive bench excess over top-five median eligible unowned positional forecast by room/week/horizon. Empty replacement group zero floor, no guaranteed acquisition. Tie deterministic, no watch bonus.",
      "Starter-only discards generic bench credit. Insurance uses expected loss from each single uncertain starter absence and reoptimizes lineup; probabilities are previous-season-only recorded-row absence frequencies, shrunk by group/horizon, keyed to four-week prior participation. Not official inactive/injury probabilities, no joint absence modeling, current missing player risk or availability of reserve players modeled beyond known blocks.",
      "Access policy offsets future-only expected loss with hypothetical same-group replacement from the positional top-five median outside the frozen shared shortlist. Prior successful claim rate with Beta(2,2) shrinkage used as proxy; not probability of a specific future free agent or late swap. No automatic acquisitions, current-week recovery zero.",
      "Fixed forecast and shared shortlist preserve exact prior control rosters. Adaptive forecast only used to define common shortlist, never as focal policy.",
      "Common-support paired recorded/inferred/sensitivity outcome grading; correlated rooms and formats, missing data, retrospective injury/team timestamps and schedules. No actual league ownership, no independent ESPN superiority, no season-title inference. No live actions."]))
    (OUT/"summary.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
    print("BACKUP_INSURANCE_COMPLETE",len(r),len(f),len(cl),flush=True)
    print("COMMON",json.dumps([x for x in report["common"] if x["tier"]=="recorded" and x["scope"]=="all"]),flush=True)
if __name__=="__main__":main()
