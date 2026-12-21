"""FI-SEASON-009: league-specific reserve surplus and prior-season forecast adaptation.
Historical research, no actual ownership or production recommendations.
"""
from collections import Counter,defaultdict
from pathlib import Path
import copy,hashlib,json
from unittest.mock import patch
import numpy as np
import pandas as pd
import fi_season_replay as s
import fi_season_availability as a
import fi_season_continuity as c
import fi_season_continuity_v2 as v2
import fi_season_lineup_timing as l
import fi_season_acquisition as aq
import fi_season_competitive as comp
from fi_draft_baseline import clean

OUT=Path("fi_season_league_value")
ARMS=("baseline","opportunity","reserve_surplus","adaptive_surplus")
COMPS=(("opportunity","baseline"),("reserve_surplus","opportunity"),("adaptive_surplus","reserve_surplus"),("reserve_surplus","baseline"),("adaptive_surplus","baseline"))
TIERS=("recorded","continuity_bye","extended_sensitivity")
YEARS=range(2021,2025); DEPTHS=(2,5); ALPHAS=(0.,.25,.5,.75,1.)
STYLES=("recent","opportunity","patient","periodic")
REPL_COUNT=5
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

ORIG_LEGAL=s.d.legal
def deep_legal(i,owner,counts,remaining,stock,req,flex,groups):
    # Deep archived boards can run out despite immediate slot legality.
    # Before every pick, ensure the remaining inventory can still fill every
    # roster, positional requirements, non-QB flex, and QB cap. No outcomes.
    if not ORIG_LEGAL(i,owner,counts,remaining,stock,req,flex,groups):return False
    rounds=int(counts[owner].sum()+remaining+1)
    g=groups[i];cnt=counts.copy();cnt[owner,g]+=1
    left=stock.copy();left[g]-=1
    fixed=np.maximum(0,req-cnt)
    flex_need=np.maximum(0,flex-np.maximum(0,cnt[:,1:]-req[1:]).sum(1))
    optional=rounds-cnt.sum(1)-fixed.sum(1)-flex_need
    if (optional<0).any() or (left<fixed.sum(0)).any():return False
    nonqb=int(left[1:].sum()-fixed[:,1:].sum()-flex_need.sum())
    if nonqb<0:return False
    qbleft=int(left[0]-fixed[:,0].sum())
    qbcap=int(np.minimum(optional,2-np.maximum(cnt[:,0],req[0])).sum())
    return nonqb+min(qbleft,qbcap)>=optional.sum()

def deep_draft(board,fmt,seat,noise,policy,repls):
    with patch.object(s.d,"legal",deep_legal):
        return s.full_draft(board,fmt,seat,noise,policy,repls)

def group_board(z,y,fmt):
    board,rr,_=s.d.make_board(z[z.season.eq(y)],fmt)
    keys=[s.key_for(r) for r in rr.itertuples()]
    groups={k:board.positions[board.group[i]] for i,k in enumerate(keys)}
    prior={k:float(board.projections["blend"][i])/17 for i,k in enumerate(keys)}
    return board,keys,groups,prior

def inputs(raw,fmt):
    u={(int(r.week),str(r.player_id)):(float(r.attempts),float(r.carries),float(r.targets)) for r in raw.itertuples()}
    assert all(np.isfinite(v).all() and min(v)>=0 for v in u.values())
    return s.weekly_records(raw,fmt),u

def update(w,weekly,rawkey,groups,history,usage):
    for p,(pos,score) in weekly.get(w,{}).items():
        if p not in groups:groups[p]=pos
        if groups[p]==pos:
            history[p].append((w,score));usage[p].append((w,*rawkey[(w,p)]))

def fit_alpha(z,raw_by_year,schedule):
    # Prior-season-only estimates of one-week recorded PPR. Fixed grid; no
    # in-season fitting, no use of draft/roster outcomes or future seasons.
    samples=[];fit={};receipts=[]
    for y in range(2018,2025):
        raw=raw_by_year[y];game,_=v2.kickoff_index(schedule,y)
        for fname,fmt in s.d.FORMATS.items():
            _,_,groups,prior=group_board(z,y,fmt)
            hist=defaultdict(list);usage=defaultdict(list);weekly,keys=inputs(raw,fmt)
            for w in range(1,13):
                prev=s.forecasts(prior,groups,hist,w)
                first=min(t for (wk,_),t in game.items() if wk==w)
                enabled=w>=5 and max((t for (wk,_),t in game.items() if wk==w-1),default=first)+pd.Timedelta(hours=6)<=aq.waiver_cutoff(first)
                if enabled:
                    for p,(pos,actual) in weekly.get(w,{}).items():
                        h=hist.get(p,[])
                        if p not in groups or groups[p]!=pos or len(h)<2 or h[-1][0]!=w-1:continue
                        proxy=aq.projected_opportunity(usage[p],pos)
                        if proxy is None:continue
                        samples.append(dict(season=y,format=fname,group=pos,week=w,pid=p,base=prev[p],proxy=proxy,actual=actual))
                update(w,weekly,keys,groups,hist,usage)
    f=pd.DataFrame(samples)
    for y in YEARS:
        training=f[f.season.lt(y)]
        assert training.season.max()<y
        for (fmt,pos),g in training.groupby(["format","group"]):
            mse=[float(np.mean((g.base+al*(g.proxy-g.base)-g.actual)**2)) for al in ALPHAS]
            alpha=ALPHAS[int(np.argmin(mse))]
            fit[(y,fmt,pos)]=alpha
            receipts.append(dict(test_season=y,format=fmt,group=pos,training_seasons=sorted(g.season.unique()),n=len(g),alpha=alpha,mse={str(al):m for al,m in zip(ALPHAS,mse)}))
    f.to_csv(OUT/"forecast_training_panel.csv",index=False)
    return fit,receipts

def adaptive_values(base,groups,usage,fit,y,fname):
    vals=dict(base)
    for p,pos in groups.items():
        proxy=aq.projected_opportunity(usage.get(p,[]),pos)
        if proxy is not None:
            alpha=fit[(y,fname,pos)]
            vals[p]=(1-alpha)*base[p]+alpha*proxy
    return vals

class Week(comp.Week):
    def __init__(self,groups,base,role,adaptive,fmt,horizon,eligible,w):
        super().__init__(groups,base,role,fmt,horizon,eligible,{},w)
        self.values["adaptive"]=np.array([adaptive[p] for p in self.ids])
        self.order["adaptive"]={g:sorted((p for p in eligible if groups[p]==g),key=lambda p:(-adaptive[p],p)) for g in self.positions}

    def market(self,free,which):
        # Frozen pre-claim pool, positional median of best five available.
        # Missing replacement group explicitly uses zero floor and count.
        vals=[];counts=[]
        for unavailable in self.block:
            row=[];ns=[]
            for g in self.positions:
                chosen=[]
                for p in self.order[which][g]:
                    if p in free and not unavailable[self.idx[p]]:
                        chosen.append(self.values[which][self.idx[p]])
                        if len(chosen)==REPL_COUNT:break
                ns.append(len(chosen));row.append(max(0.,float(np.median(chosen))) if chosen else 0.)
            vals.append(row);counts.append(ns)
        return np.array(vals),np.array(counts)

    def surplus(self,mat,which,market):
        # Select identical required/FLEX starters by forecast, preserve group
        # identity in reserve credit. A plentiful free-agent alternative is
        # not treated as equally valuable bench depth.
        gr=self.group[mat];vv=self.values[which][mat];total=np.zeros(len(mat))
        rr=np.arange(len(mat))[:,None]
        for j,unavailable in enumerate(self.block):
            val=np.where(unavailable[mat],-np.inf,vv)
            start=np.zeros(mat.shape,bool)
            for g,n in enumerate(self.req):
                q=np.where(gr==g,val,-np.inf)
                ix=np.argsort(-q,axis=1,kind="stable")[:,:n]
                start[rr,ix]|=np.isfinite(q[rr,ix])
            q=np.where(~start&(gr!=self.qb),val,-np.inf)
            ix=np.argsort(-q,axis=1,kind="stable")[:,:self.flex]
            start[rr,ix]|=np.isfinite(q[rr,ix])
            starter=np.where(start,val,0.).sum(1)
            reserve=np.where(~start&np.isfinite(val),np.maximum(val-market[j][gr],0.),0.).sum(1)
            total+=starter+aq.BENCH_WEIGHT*reserve
        return total/len(self.block)

    def propose(self,roster,short,arm,market,hurdle=1.):
        if not short:return []
        which={"baseline":"base","opportunity":"role","reserve_surplus":"role","adaptive_surplus":"adaptive"}[arm]
        orig=np.array([self.idx[p] for p in roster]);r=len(orig);cand=np.array([self.idx[p] for p in short])
        rep=np.repeat(cand,r);drops=np.tile(np.arange(r),len(cand))
        mat=np.tile(orig,(len(rep),1));mat[np.arange(len(rep)),drops]=rep
        gr=self.group[mat]
        counts=np.stack([(gr==j).sum(1) for j in range(len(self.req))],axis=1)
        ok=(counts>=self.req).all(1)&(counts[:,self.qb]<=2)&((counts-self.req).sum(1)-(counts[:,self.qb]-self.req[self.qb])>=self.flex)
        mat,rep,drops=mat[ok],rep[ok],drops[ok]
        if not len(mat):return []
        if arm.endswith("surplus"):
            gain=self.surplus(mat,which,market)-self.surplus(orig[None,:],which,market)[0]
        else:gain=self.utilities(mat,which)-self.utilities(orig[None,:],which)[0]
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
    teams=state["teams"];owned={p for r in teams for p in r};free=ctx.eligible-owned
    short=ctx.shortlist(free,set()) if enabled else []
    role_market,role_count=ctx.market(free,"role") if enabled else (None,None)
    adaptive_market,adaptive_count=ctx.market(free,"adaptive") if enabled and arm=="adaptive_surplus" else (None,None)
    claims=[];styles=[]
    for i,r in enumerate(teams):
        if i==focal:
            pol=arm;style="focal";hurdle=1.;active=enabled
        else:
            style=STYLES[(i+focal+y)%len(STYLES)]
            pol="opportunity" if style=="opportunity" else "baseline"
            hurdle=2. if style=="patient" else 1.
            active=enabled and (style!="periodic" or (ctx.w+i+y)%2==0)
        styles.append(style)
        m=adaptive_market if pol=="adaptive_surplus" else role_market
        claims.append(ctx.propose(r,short,pol,m,hurdle) if active else [])
    top=Counter(q[0]["add"] for q in claims if q)
    result,win=comp.settle(teams,claims,priority,free)
    state["teams"]=result
    logs=[]
    for i,r in enumerate(result):
        assert len(r)==len(teams[i]) and s.signature(r,{p:ctx.positions[ctx.group[ctx.idx[p]]] for p in r},ctx.fmt)
        m=win.get(i,{});q=claims[i]
        logs.append(dict(manager=i+1,focal=i==focal,style=styles[i],claims=len(q),first_claim=q[0]["add"] if q else "",
           submitted="|".join(x["add"]+":"+x["drop"] for x in q),top_contested=bool(q and top[q[0]["add"]]>1),first_lost=bool(q and (not m or m["rank"]>1)),
           moved=bool(m),add=m.get("add",""),drop=m.get("drop",""),rank=m.get("rank",0),gain=m.get("gain",0.),priority=priority.index(i)+1))
    market=[]
    if enabled:
        for j,g in enumerate(ctx.positions):
            # Common fixed-opportunity scale for room scarcity comparison,
            # separately report adaptive replacement rates when used.
            market.append(dict(group=g,free_in_pool=sum(ctx.positions[ctx.group[ctx.idx[p]]]==g for p in free),replacement=float(role_market[:,j].mean()),
                  replacement_count_min=int(role_count[:,j].min()),adaptive_replacement=float(adaptive_market[:,j].mean()) if adaptive_market is not None else np.nan))
    return logs,market

def test():
    comp.self_test()
    fmt={"required":{"QB":1,"RB":1,"REC":1},"flex":1}
    g={"q":"QB","r":"RB","a":"REC","b":"REC","z":"REC","x":"RB","q2":"QB"}
    v={"q":12.,"r":10.,"a":8.,"b":5.,"z":14.,"x":15.,"q2":4.}
    ctx=Week(g,v,v,v,fmt,[set(),{"r"},{"a","z"}],{"z","x","q2"},5)
    r=["q","r","a","b"];mat=np.array([[ctx.idx[p] for p in r]])
    zero=np.zeros((3,3))
    assert np.allclose(ctx.surplus(mat,"role",zero),ctx.utilities(mat,"role"))
    expensive=np.full((3,3),100.)
    assert ctx.surplus(mat,"role",expensive)[0]<=ctx.surplus(mat,"role",zero)[0]
    m,n=ctx.market({"z","x","q2"},"role")
    assert m[0,2]==14 and m[2,2]==0 and n[2,2]==0
    q=ctx.propose(r,["z","x"],"reserve_surplus",m)
    assert all(x["gain"]>1 for x in q)
    print("REPLACEMENT_AND_SURPLUS_TESTS_PASS",flush=True)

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
    test();OUT.mkdir(exist_ok=True);l.OUT=OUT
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
    fit,receipts=fit_alpha(z,raw_by_year,schedule)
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
                ctx=Week(groups,base,role,av,fmt,horizon,eligible,w)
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
            print("LEAGUE_VALUE_FORMAT_COMPLETE",y,fmt_name,flush=True)
    assert draft_checks==80 and deep_checks==80
    f=pd.DataFrame(pairlog);cl=pd.DataFrame(claimslog);r=pd.DataFrame(rosterlog);m=pd.DataFrame(markets)
    assert len(r)==6400 and len(f)==24000
    res,common=summarize(f);diag=[];scarcity=[]
    for (fmt,arm,style),g in cl[cl.enabled].groupby(["format","policy","style"]):
        diag.append(dict(format=fmt,policy=arm,style=style,manager_weeks=len(g),submitted=int(g.claims.gt(0).sum()),moved=int(g.moved.sum()),contested=int(g.top_contested.sum()),first_lost=int(g.first_lost.sum()),fallback=int(g["rank"].gt(1).sum()),no_claim=int(g.claims.eq(0).sum())))
    for (fmt,arm,group),g in m.groupby(["format","policy","group"]):
        scarcity.append(dict(format=fmt,policy=arm,group=group,n=len(g),mean_free=float(g.free_in_pool.mean()),mean_replacement=float(g.replacement.mean()),mean_adaptive_replacement=float(g.adaptive_replacement.mean()),zero_group_weeks=int(g.replacement_count_min.eq(0).sum())))
    f.to_csv(OUT/"paired.csv",index=False);r.to_csv(OUT/"focal_rosters.csv",index=False);cl.to_csv(OUT/"claims.csv",index=False);m.to_csv(OUT/"replacement_market.csv",index=False)
    report=clean(dict(experiment="FI-SEASON-009",status="EXPLORATORY_LEAGUE_VALUE",tests_passed=True,shallow_draft_checks=draft_checks,deep_draft_checks=deep_checks,
      roster_weeks=len(r),paired_contrasts=len(f),claim_rows=len(cl),skipped_cutoffs=skips,alpha_fit=receipts,comparisons=res,common=common,claims=diag,scarcity=scarcity,
      limits=["2021–24 reused historical seasons, 80 paired shallow draft rooms plus 80 five-bench rooms. Same draft seeds and policy, deeper rooms redrafted with three extra bench slots and preseason global remaining-inventory feasibility guard; not same ownership. W3–4 common warmup, W5–12 transactions, W5–14 scoring. No moves W13–14.",
      "All competitors persistent, one successful claim/week, rotating priority and three fallback claims; fixed deterministic mix of recent, opportunity, patient (>2 utility gain), periodic (alternate weeks). Not actual managers or FAAB. Common shortlist top 3 per group by base, fixed and adaptive model.",
      "Fixed marginal utility = three-week starter points + 20% bench raw forecast, reserve-surplus = same starting utility plus 20% of positive bench excess over top-five median eligible unowned positional forecast by room/week/horizon. Empty replacement group zero floor, no guaranteed acquisition. Tie deterministic, no watch bonus.",
      "Adaptive group opportunity blending alpha grid 0/.25/.5/.75/1 selected on earlier seasons' recorded next-week PPR MSE, eligible prior history with last-week game and 2 records; no missing labels as zeros; conditional on recorded production and not specifically free agents, no test-season fitting. Same base lineup selector, no manipulation of outcome support.",
      "Common-support paired recorded/inferred/sensitivity outcome grading; correlated rooms and formats, missing data, retrospective injury/team timestamps and schedules. No actual league ownership, no independent ESPN superiority, no season-title inference. No live actions."]))
    (OUT/"summary.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
    print("LEAGUE_VALUE_COMPLETE",len(r),len(f),len(cl),flush=True)
    print("COMMON",json.dumps([x for x in report["common"] if x["tier"]=="recorded" and x["scope"]=="all"]),flush=True)
if __name__=="__main__":main()
