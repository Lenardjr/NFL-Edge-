"""FI-TRADE-001 — one-for-one trade and retention-risk synthetic replay.

Synthetic roster rooms and mutual base-utility acceptance proxy; not actual
offers, transaction logs, market trade prices or fantasy league wins.
"""
from dataclasses import replace
from pathlib import Path
import json
import numpy as np
import pandas as pd
import fi_acquisition as a
import fi_waiver_breakouts as w

OUT=Path("fi_trade")
MODELS=("hold","recent","opportunity","roster_value","robust_retention")
SEED=20261217
MIN_BOTH=1.0
MIN_ROBUST=1.0


def utility(r,b,fmt):
    return a.roster_utility(r,b,fmt)[2]


def trade_choices(b,fmt,own,peer,protected_own=(),protected_peer=()):
    own=tuple(own);peer=tuple(peer)
    if not a.legal(own,b,fmt) or not a.legal(peer,b,fmt) or set(own)&set(peer):
        raise ValueError("Invalid trade rosters")
    pr1=set(protected_own);pr2=set(protected_peer)
    if not pr1.issubset(own) or not pr2.issubset(peer):raise ValueError("Unowned protected player")
    # Four plausible ranking assumptions; alternate versions use no actual
    # or future stats. These are sensitivity scenarios, not calibrated odds.
    variants={"base":b,"recent":replace(b,proj=np.maximum(b.recent,0)),
              "prior4":replace(b,proj=np.maximum(b.prior,0)),
              "opportunity":replace(b,proj=np.maximum(b.opp,0))}
    own_base={k:utility(own,x,fmt) for k,x in variants.items()}
    peer_base=utility(peer,b,fmt)
    own_starters={i for j in range(3) for i in a.lineup(own,b,fmt,j)}
    q=[];legal=0
    for out in sorted(set(own)-pr1):
        for inc in sorted(set(peer)-pr2):
            r=tuple(i for i in own if i!=out)+(inc,)
            p=tuple(i for i in peer if i!=inc)+(out,)
            if not a.legal(r,b,fmt) or not a.legal(p,b,fmt):continue
            if set(r)&set(p) or set(r)|set(p)!=set(own)|set(peer):raise ValueError("Trade conservation")
            legal+=1
            gain=utility(r,b,fmt)-own_base["base"]
            counter=utility(p,b,fmt)-peer_base
            # Same deterministic mutual-benefit proxy for ALL trade policies.
            if gain<MIN_BOTH or counter<MIN_BOTH:continue
            deltas={"base":gain}
            for k,x in variants.items():
                if k!="base":deltas[k]=utility(r,x,fmt)-own_base[k]
            q.append(dict(incoming=inc,outgoing=out,roster=r,peer=p,
                value=gain,counter=counter,robust=min(deltas.values()),deltas=deltas,
                recent=float(b.recent[inc]-b.recent[out]),opportunity=float(b.opp[inc]-b.opp[out]),
                starter_out=out in own_starters))
    hold=dict(incoming=None,outgoing=None,roster=own,peer=peer,value=0.,counter=0.,robust=0.,deltas={k:0. for k in variants},recent=0.,opportunity=0.,starter_out=False)
    choice={"hold":hold}
    for st,key,threshold in [("recent","recent",1e-8),("opportunity","opportunity",1e-8),("roster_value","value",MIN_BOTH),("robust_retention","robust",MIN_ROBUST)]:
        best=max(q,key=lambda x:(x[key],x["value"],-x["incoming"],-x["outgoing"]),default=hold)
        choice[st]=best if best[key]>=threshold else hold
    return choice,dict(legal_pairs=legal,mutually_beneficial=len(q),robust_pairs=sum(x["robust"]>=MIN_ROBUST for x in q))


def plan(r,b,fmt,absent=None):
    return [a.lineup(r,b,fmt,j,None if absent is None else absent[j]) for j in range(3)]


def self_test():
    fmt={"teams":2,"required":{"RB":1,"REC":1},"flex":1,"bench":2}
    val=np.array([18,17,16,6,5,6,5,18,17,16.],float)
    group=("RB","RB","RB","REC","REC","RB","RB","REC","REC","REC")
    b=a.Board(tuple(str(i) for i in range(10)),tuple(str(i) for i in range(10)),group,
              tuple("WR" if g=="REC" else "RB" for g in group),val,val,val,val,np.ones((3,10),bool))
    own=tuple(range(5));peer=tuple(range(5,10))
    c,d=trade_choices(b,fmt,own,peer)
    assert d["mutually_beneficial"]>0 and c["roster_value"]["value"]>=1 and c["robust_retention"]["robust"]>=1
    assert c["roster_value"]["counter"]>=1
    for r in c.values():
        assert set(r["roster"]).isdisjoint(r["peer"]) and set(r["roster"])|set(r["peer"])==set(range(10))
    assert all(r["incoming"] is None for r in trade_choices(b,fmt,own,peer,protected_own=own)[0].values())
    # Reverse alternative projection preferences; base still sees a mutual
    # trade, but robust must not trade if one sensitivity contradicts it.
    diff=val.copy();diff[:3]=30;diff[3:5]=1;diff[5:7]=0;diff[7:]=1
    c,_=trade_choices(replace(b,prior=diff),fmt,own,peer)
    assert c["roster_value"]["incoming"] is not None and c["robust_retention"]["incoming"] is None
    assert not hasattr(b,"actual")
    a.self_test()
    print("MUTUAL_TRADE_LEGALITY_AND_RETENTION_TESTS_PASS",flush=True)


def run_year(p,s,y):
    rows=[];diags=[]
    sched=s[s.season.eq(y)&s.game_type.eq("REG")]
    for week in w.season_weeks(s,y):
        h=a.histories(p,week)
        for fn,fmt in a.FORMATS.items():
            b=a.board(h,sched,week,fmt)
            rng=np.random.default_rng(np.random.SeedSequence([SEED,y,week,fmt["teams"]]))
            rooms,_=a.league_rooms(b,fmt,rng)
            focal=sorted(rng.choice(fmt["teams"],4,replace=False).tolist())
            for seat in focal:
                peer_seat=int(rng.choice([i for i in range(fmt["teams"]) if i!=seat]))
                own=rooms[seat];other=rooms[peer_seat]
                choices,diag=trade_choices(b,fmt,own,other)
                key=dict(season=y,week=int(week),format=fn,seat=int(seat+1),peer_seat=int(peer_seat+1))
                diags.append(dict(**key,**diag))
                # All actions locked before outcome matrix; actuals only score.
                actual=a.outcome_matrix(p,b,week)
                abs1=[];abs2=[]
                for j in range(3):
                    l1=a.lineup(own,b,fmt,j);l2=a.lineup(other,b,fmt,j)
                    abs1.append(int(rng.choice(l1)) if l1 else None)
                    abs2.append(int(rng.choice(l2)) if l2 else None)
                normal={m:plan(d["roster"],b,fmt) for m,d in choices.items()}
                stress={m:plan(d["roster"],b,fmt,abs1) for m,d in choices.items()}
                peers={m:plan(d["peer"],b,fmt) for m,d in choices.items()}
                # To isolate retention cost, also compare directly with the
                # base roster-aware choice; identical starts cancel.
                for st,d in choices.items():
                    n=a.exact_delta(normal[st],normal["hold"],actual)
                    sh=a.exact_delta(stress[st],stress["hold"],actual)
                    c=a.exact_delta(peers[st],peers["hold"],actual)
                    rows.append(dict(**key,strategy=st,moved=d["incoming"] is not None,
                        incoming=b.ids[d["incoming"]] if d["incoming"] is not None else None,
                        outgoing=b.ids[d["outgoing"]] if d["outgoing"] is not None else None,
                        incoming_name=b.names[d["incoming"]] if d["incoming"] is not None else None,
                        outgoing_name=b.names[d["outgoing"]] if d["outgoing"] is not None else None,
                        starter_out=d["starter_out"],projected_gain=d["value"],projected_peer_gain=d["counter"],
                        worst_projection_gain=d["robust"],normal_vs_hold=n,stress_vs_hold=sh,peer_vs_hold=c,
                        relative_vs_hold=n-c if np.isfinite([n,c]).all() else np.nan,
                        normal_vs_roster=a.exact_delta(normal[st],normal["roster_value"],actual),
                        stress_vs_roster=a.exact_delta(stress[st],stress["roster_value"],actual)))
    return rows,diags


def summarize(z,diag):
    key=["format","season","week","seat","peer_seat"]
    fields=("normal_vs_hold","stress_vs_hold","peer_vs_hold","relative_vs_hold","normal_vs_roster","stress_vs_roster")
    common={}
    for f in ("normal_vs_hold","stress_vs_hold","peer_vs_hold","relative_vs_hold"):
        wide=z.pivot(index=key,columns="strategy",values=f)
        common[f]=set(wide.dropna().index)
    out=[]
    for (fmt,st),g in z.groupby(["format","strategy"]):
        for f in fields:
            c=f.replace("_vs_roster","_vs_hold")
            for sample in ("pairwise","common"):
                h=g if sample=="pairwise" else g[[tuple(r) in common[c] for r in g[key].itertuples(index=False,name=None)]]
                for span,q in [("all",h),("moved",h[h.moved]),("2023_25",h[h.season.ge(2023)])]:
                    d=q[q[f].notna()]
                    v=d[f];years=d.groupby("season")[f].mean()
                    out.append(dict(format=fmt,strategy=st,contrast=f,sample=sample,span=span,attempts=len(q),resolved=len(v),
                        mean_edge=float(v.mean()),median_edge=float(v.median()),higher_rate=float(v.gt(1e-8).mean()),
                        loss_rate=float(v.lt(-1e-8).mean()),tie_rate=float(v.abs().le(1e-8).mean()),
                        downside_10pct=float(v.quantile(.1)),mean_loss=float(v[v.lt(-1e-8)].mean()),
                        equal_year_mean=float(years.mean()),positive_years=int(years.gt(1e-8).sum()),years=len(years)))
    usage=[]
    for (fmt,st),q in z.groupby(["format","strategy"]):
        usage.append(dict(format=fmt,strategy=st,scenarios=len(q),moves=int(q.moved.sum()),starter_releases=int(q.starter_out.sum()),
                          gain=float(q.projected_gain.mean()),peer_gain=float(q.projected_peer_gain.mean()),worst_gain=float(q.worst_projection_gain.mean())))
    retention=[]
    p=z[z.strategy.eq("roster_value")].merge(z[z.strategy.eq("robust_retention")],on=key,suffixes=("_base","_risk"),validate="one_to_one")
    for fmt,g in p.groupby("format"):
        h=g[g.moved_base&~g.moved_risk]
        for f in ["normal_vs_hold","stress_vs_hold","relative_vs_hold"]:
            v=h[f+"_base"].dropna()
            retention.append(dict(format=fmt,contrast=f,base_proposed_robust_held=len(h),resolved=len(v),harmful_avoided=int(v.lt(-1e-8).sum()),
                             profitable_forgone=int(v.gt(1e-8).sum()),tied=int(v.abs().le(1e-8).sum()),mean_base_edge=float(v.mean())))
    return out,usage,retention,{f:len(q) for f,q in common.items()}


def clean(x):
    if isinstance(x,dict):return {k:clean(v) for k,v in x.items()}
    if isinstance(x,list):return [clean(v) for v in x]
    if isinstance(x,(float,np.floating)) and not np.isfinite(x):return None
    return x


def main():
    self_test();raw=OUT/"raw";raw.mkdir(parents=True,exist_ok=True)
    receipts={}
    def load(name,path):
        dst=raw/name;r=w.download(dst,path);r.pop("resolved_url",None);receipts[name]=r
        return pd.read_csv(dst,low_memory=False)
    s=load("schedule.csv","schedules/games.csv")
    rs=[];ds=[]
    for y in w.YEARS:
        p=w.player_rows(load(f"player_{y}.csv",f"stats_player/stats_player_week_{y}.csv"),y)
        z,d=run_year(p,s,y);rs.extend(z);ds.extend(d);print("TRADE_SEASON",y,len(d),flush=True)
    z=pd.DataFrame(rs);diag=pd.DataFrame(ds)
    metrics,usage,retention,common=summarize(z,diag)
    out=clean(dict(experiment="FI-TRADE-001",status="SYNTHETIC_TRADE_RETENTION_REPLAY",seasons=list(w.YEARS),formats=a.FORMATS,
        methods=list(MODELS),scenarios=len(diag),decisions=len(z),mutual_min_projected_utility=MIN_BOTH,robust_min_worst_case=MIN_ROBUST,
        common_resolved=common,usage=usage,retention_audit=retention,metrics=metrics,receipts=receipts,
        pool=[dict(format=fmt,scenarios=len(g),legal_pair_mean=float(g.legal_pairs.mean()),mutual_possible=int(g.mutually_beneficial.gt(0).sum()),robust_possible=int(g.robust_pairs.gt(0).sum())) for fmt,g in diag.groupby("format")],
        limitations=["Synthetic independently reconstructed skill rosters from previous four calendar weeks; four focal seats each week, one random different counterparty per seat. Same pair for all policies. No actual trades or market trade-price series.",
          "Each policy may hold; legal swaps preserve both roster sizes and fixed positional minima; no duplicate ownership. Explicit protected IDs respected when provided. QB/K/DST, keeper, draft picks, package trades, IR, vetoes, FAAB and real acceptance behavior omitted.",
          "Common gate requires each roster's blended projected three-week utility gain >=1 (80% planned lineup, 20% one-starter-removed average); synthetic mutual benefit not actual agreement.",
          "Robust retention maximizes minimum focal roster utility change across blend, recent PPR, prior-four PPR and opportunity alternatives; each must improve by >=1. Alternatives are sensitivity assumptions, not calibrated uncertainty or probabilities.",
          "Same frozen blended projections and historical schedule week labels select static starters for all strategies; stress removes same random hold starter from focal roster each week. Prior team labels and missing history can bias; no actual injury adjustment.",
          "Shared player-starts cancel; unresolved differing outcomes never zero-imputed. Relative edge subtracts counterparty improvement, not actual head-to-head league result. Repeated scenarios and seasons share actuals; no independent trial inference or prospective promotion."]))
    z.to_csv(OUT/"decisions.csv",index=False);diag.to_csv(OUT/"scenarios.csv",index=False)
    (OUT/"summary.json").write_text(json.dumps(out,indent=2,allow_nan=False))
    print("TRADE_RESULTS",json.dumps([x for x in metrics if x["span"]=="all" and x["sample"]=="common" and x["contrast"]=="normal_vs_hold"],default=str),flush=True)

if __name__=="__main__":main()
