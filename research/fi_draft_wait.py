"""FI-DRAFT-007: round-two RB now-vs-wait, paired synthetic draft states.
Archived 2018–25 outcomes grade decisions only. New rooms, reused seasons.
"""
from dataclasses import dataclass
from pathlib import Path
import json
import numpy as np
import pandas as pd
import fi_draft_decisions as d
from fi_draft_baseline import clean

OUT = Path("fi_draft_wait")
SEED = 20261221
INNER_DRAWS = 24
REPS = 2
STRATEGIES = ("greedy_rb", "two_pick_rb", "adp_rb")
KEY = ["season", "format", "seat", "rep"]

@dataclass
class Room:
    board: d.Board
    fmt: dict
    counts: np.ndarray
    stock: np.ndarray
    available: np.ndarray
    rosters: list
    order: tuple
    k: int = 0

    @classmethod
    def new(cls, board, fmt):
        n = fmt["teams"]
        req = d.required(fmt)
        rounds = int(req.sum()+fmt["flex"]+fmt["bench"])
        return cls(board, fmt, np.zeros((n,len(req)),int),
                   np.bincount(board.group,minlength=len(req)),
                   np.ones(len(board.adp),bool), [[] for _ in range(n)],
                   tuple(i for r in range(rounds) for i in (range(n) if r%2==0 else range(n-1,-1,-1))))

    def copy(self):
        return Room(self.board,self.fmt,self.counts.copy(),self.stock.copy(),
                    self.available.copy(),[r.copy() for r in self.rosters],self.order,self.k)

    def eligible(self):
        owner=self.order[self.k]
        req=d.required(self.fmt)
        remaining=len(self.order)//self.fmt["teams"]-len(self.rosters[owner])-1
        # Legality depends only on position + availability. Exactly equivalent to d.legal.
        allowed=np.zeros(len(req),bool)
        for p in range(len(req)):
            a=np.flatnonzero(self.available & (self.board.group==p))
            if len(a):
                allowed[p]=d.legal(int(a[0]),owner,self.counts,remaining,self.stock,req,self.fmt["flex"],self.board.group)
        return self.available & allowed[self.board.group]

    def window(self):
        return np.flatnonzero(self.eligible())[:2*self.fmt["teams"]].tolist()

    def pick(self,i):
        owner=self.order[self.k];p=self.board.group[i]
        if not self.available[i]:raise ValueError("duplicate pick")
        self.available[i]=False
        self.counts[owner,p]+=1;self.stock[p]-=1
        self.rosters[owner].append(int(i));self.k+=1

    def advance(self,focal,ordering):
        while self.k<len(self.order) and self.order[self.k]!=focal:
            a=self.eligible()[ordering]
            if not a.any():raise ValueError("No legal opponent")
            self.pick(int(ordering[np.argmax(a)]))

    def finish(self,focal,ordering,repl):
        while self.k<len(self.order):
            self.advance(focal,ordering)
            if self.k<len(self.order):
                cand=self.window();self.pick(greedy(self,focal,cand,repl))
        assert all(d.deficit(c,d.required(self.fmt),self.fmt["flex"])==0 for c in self.counts)
        return self.rosters[focal]


def value(room, roster, repl):
    b=room.board
    return d.utility(roster,b.group,b.projections["blend"],d.required(room.fmt),room.fmt["flex"],repl)

def bonus(room, i, repl):
    return .02*max(0.,room.board.projections["blend"][i]-repl[room.board.group[i]])

def greedy(room,focal,cand,repl):
    r=room.rosters[focal]
    return max(cand,key=lambda i:value(room,[*r,i],repl)+bonus(room,i,repl))

def noisy_orders(board,rng,n):
    return np.argsort(np.maximum(.5,board.adp[None,:]+rng.normal(size=(n,len(board.adp)))*board.std[None,:]),axis=1,kind="stable")

def lookahead(room,focal,cand,repl,orders):
    """Same independent inner rankings for each alternative; no realized room noise."""
    r=room.rosters[focal]
    scores=np.empty((len(cand),len(orders)))
    survive=np.zeros((len(cand),len(orders),len(cand)),bool)
    next_ids=np.empty((len(cand),len(orders)),int)
    for a,i in enumerate(cand):
        cache={}
        for s,order in enumerate(orders):
            future=room.copy();future.pick(i);future.advance(focal,order)
            legal=future.window()
            # Candidate scoring only depends on fixed focal roster and second player.
            for j in legal:
                if j not in cache:cache[j]=value(room,[*r,i,j],repl)+bonus(room,j,repl)
            j=max(legal,key=cache.__getitem__)
            scores[a,s]=cache[j]+bonus(room,i,repl)
            next_ids[a,s]=j
            survive[a,s]=future.available[cand]
    return scores,survive,next_ids

def run(z):
    outputs=[];options=[];availability=[];excluded=[]
    for y,g in z.groupby("season"):
        for name,fmt in d.FORMATS.items():
            b,rows,_=d.make_board(g,fmt);n=fmt["teams"];req=d.required(fmt)
            repl=d.replacement(b,fmt,"blend")
            actual=rows.actual.to_numpy(float)
            for focal in range(n):
                for rep in range(REPS):
                    key=dict(zip(KEY,(int(y),name,focal+1,rep)))
                    real=noisy_orders(b,np.random.default_rng(np.random.SeedSequence([SEED,int(y),n,focal,rep,0])),1)[0]
                    inner=noisy_orders(b,np.random.default_rng(np.random.SeedSequence([SEED,int(y),n,focal,rep,1])),INNER_DRAWS)
                    room=Room.new(b,fmt);room.advance(focal,real)
                    room.pick(greedy(room,focal,room.window(),repl));room.advance(focal,real)
                    assert len(room.rosters[focal])==1
                    cand=[i for i in room.window() if b.group[i]==1]
                    if not cand:
                        excluded.append(key);continue
                    first=greedy(room,focal,cand,repl)
                    scores,survive,nextids=lookahead(room,focal,cand,repl,inner)
                    means=scores.mean(axis=1)
                    look=cand[int(np.argmax(means))]
                    split_a=cand[int(np.argmax(scores[:,:INNER_DRAWS//2].mean(axis=1)))]
                    split_b=cand[int(np.argmax(scores[:,INNER_DRAWS//2:].mean(axis=1)))]
                    for a,i in enumerate(cand):
                        # Real synthetic opponent board revealed only after all decisions fixed.
                        branch=room.copy();branch.pick(i);branch.advance(focal,real)
                        real_next=greedy(branch,focal,branch.window(),repl)
                        options.append(dict(**key,round2_pick=room.k+1,first_player=str(b.ids[room.rosters[focal][0]]),
                            player_id=str(b.ids[i]),name=rows.name.iloc[i],adp=b.adp[i],
                            standalone=value(room,[*room.rosters[focal],i],repl)+bonus(room,i,repl),
                            projected_two_pick=means[a],draw_sd=float(scores[a].std(ddof=1)),greedy=i==first,
                            lookahead=i==look,split_agreement=split_a==split_b,
                            realized_next_id=str(b.ids[real_next]),realized_next_name=rows.name.iloc[real_next],
                            modal_next_id=str(b.ids[np.bincount(nextids[a]).argmax()]),
                            actual_two_pick_forecast=value(room,[*room.rosters[focal],i,real_next],repl)+bonus(room,i,repl)+bonus(room,real_next,repl)))
                        for j,w in enumerate(cand):
                            if i==w:continue
                            availability.append(dict(**key,now_id=str(b.ids[i]),wait_id=str(b.ids[w]),
                                simulated_survival=survive[a,:,j].mean(),observed_survival=bool(branch.available[w])))
                    for st,i in zip(STRATEGIES,(first,look,cand[0])):
                        branch=room.copy();branch.pick(i);branch.advance(focal,real)
                        j=greedy(branch,focal,branch.window(),repl);branch.pick(j)
                        roster=branch.finish(focal,real,repl)
                        lineup=d.starters(roster,b,fmt);known=np.isfinite(actual[lineup])
                        outputs.append(dict(**key,strategy=st,round2_id=str(b.ids[i]),round2_name=rows.name.iloc[i],
                            round3_id=str(b.ids[j]),round3_name=rows.name.iloc[j],
                            round2_actual=actual[i],expected_lineup=b.projections["blend"][lineup].sum(),
                            actual_lineup=actual[lineup].sum() if known.all() else np.nan,
                            unresolved=int((~known).sum()),starter_ids="|".join(str(b.ids[k]) for k in lineup),
                            gap=room.order[room.k+1:].index(focal),candidate_count=len(cand),split_agreement=split_a==split_b))
            print("WAIT_COMPLETE",y,name,flush=True)
    return pd.DataFrame(outputs),pd.DataFrame(options),pd.DataFrame(availability),excluded

def summarize(outputs,options,availability,excluded):
    comparisons=[];calibration=[];coverage=[]
    for fmt,h in outputs.groupby("format"):
        a=h.pivot(index=KEY,columns="strategy",values="actual_lineup")
        expected=h.pivot(index=KEY,columns="strategy",values="expected_lineup")
        ids=h.pivot(index=KEY,columns="strategy",values="round2_id")
        common=a.dropna()
        opts=options[options.format.eq(fmt)]
        changed=ids.two_pick_rb.ne(ids.greedy_rb)
        g=h[h.strategy.eq("two_pick_rb")].set_index(KEY)
        coverage.append(dict(format=fmt,states=len(a),common=len(common),changed=int(changed.sum()),
            split_agreement=float(g.split_agreement.mean()),multiple_rb_options=int(g.candidate_count.gt(1).sum()),
            complete_by_policy={s:int(a[s].notna().sum()) for s in STRATEGIES}))
        for ref in ["greedy_rb","adp_rb"]:
            for sample,q in [("common",common),("pairwise",a[[ref,"two_pick_rb"]].dropna()),
                  ("changed_pairwise",a.loc[ids.two_pick_rb.ne(ids[ref]),[ref,"two_pick_rb"]].dropna())]:
                edge=q.two_pick_rb-q[ref];year=edge.groupby(level="season").mean()
                comparisons.append(dict(format=fmt,reference=ref,sample=sample,n=len(edge),mean_edge=edge.mean(),
                    median_edge=edge.median(),win_rate=edge.gt(1e-8).mean(),tie_rate=edge.abs().le(1e-8).mean(),
                    projection_edge=(expected.loc[q.index,"two_pick_rb"]-expected.loc[q.index,ref]).mean(),
                    positive_years=int(year.gt(0).sum()),years=len(year),by_year={str(k):v for k,v in year.items()}))
        alternatives=opts.pivot_table(index=KEY,columns="greedy",values="projected_two_pick",aggfunc="max")
        if False in alternatives and True in alternatives:
            # Availability forecast vs realized synthetic rank/noise; not real-league validation.
            av=availability[availability.format.eq(fmt)].copy()
            if len(av):
                for label,v in [("all",av),*[(str(s),q) for s,q in av.groupby(pd.cut(av.simulated_survival,[-.001,.25,.5,.75,1],include_lowest=True),observed=True)]]:
                    calibration.append(dict(format=fmt,band=label,n=len(v),forecast=v.simulated_survival.mean(),observed=v.observed_survival.mean(),
                        brier=((v.simulated_survival-v.observed_survival.astype(float))**2).mean()))
    return clean(dict(experiment="FI-DRAFT-007",status="EXPLORATORY_REUSED_SEASONS",seed=SEED,inner_draws=INNER_DRAWS,reps_per_seat=REPS,
        source_role_run=49859236730,policies=list(STRATEGIES),attempted_states=len(outputs)//len(STRATEGIES)+len(excluded),
        excluded_no_rb=excluded,coverage=coverage,comparisons=comparisons,availability_calibration=calibration,
        option_rows=len(options),availability_rows=len(availability),
        limitations=["Round two only, RB required within first 2 league rounds of legal mean-ADP options; other rounds use common greedy blend policy.",
            "Both league formats use archived 12-team mock ADP; rooms and player availability are simulated, not actual league observations.",
            "Independent inner draws resample rankings using unconditional ADP dispersion; no posterior conditioning on observed pick sequence beyond current board.",
            "24 draws is modest; split-half diagnoses instability, not statistical confidence. Alternative availability rows share states and outcomes.",
            "Actual grade uses common preseason-selected starters and season-total points, no waivers/injury replacements/weekly lineup or league wins.",
            "2018–25 outcomes reused from prior studies, correlated by season; no independent validation or live recommendation promotion. Missing points not imputed."]))

def self_test(z):
    # Match established full-draft implementation exactly and test per-player eligibility.
    for y in [2018,2025]:
        for fmt in d.FORMATS.values():
            b,_,_=d.make_board(z[z.season.eq(y)],fmt);n=fmt["teams"]
            repls={m:d.replacement(b,fmt,m) for m in d.FIELDS}; req=d.required(fmt)
            for focal in [0,n-1]:
                rng=np.random.default_rng(np.random.SeedSequence([5,y,focal,n]))
                noise=np.maximum(.5,b.adp+rng.normal(size=len(b.adp))*b.std)
                ref,_=d.draft(b,fmt,focal,noise,"blend_value",repls)
                room=Room.new(b,fmt);order=np.argsort(noise,kind="stable")
                assert room.finish(focal,order,repls["blend"])==ref
                room=Room.new(b,fmt);room.advance(focal,order)
                owner=room.order[room.k];rem=len(room.order)//n-len(room.rosters[owner])-1
                assert np.array_equal(room.eligible(),[room.available[i] and d.legal(i,owner,room.counts,rem,room.stock,req,fmt["flex"],b.group) for i in range(len(b.adp))])
                room.pick(greedy(room,focal,room.window(),repls["blend"]));room.advance(focal,order)
                c=[i for i in room.window() if b.group[i]==1]
                if c:
                    inner=noisy_orders(b,np.random.default_rng(1),4)
                    s1,p1,n1=lookahead(room,focal,c,repls["blend"],inner)
                    # Outcome column cannot enter Board or forecasts.
                    b2,_,_=d.make_board(z[z.season.eq(y)].assign(actual=99999.),fmt)
                    other=room.copy();other.board=b2
                    s2,p2,n2=lookahead(other,focal,c,repls["blend"],inner)
                    assert np.array_equal(s1,s2) and np.array_equal(p1,p2) and np.array_equal(n1,n2)
    print("WAIT_PARITY_AND_OUTCOME_INVARIANCE_PASS",flush=True)

def main():
    z=d.verified_inputs();self_test(z);OUT.mkdir(exist_ok=True)
    outputs,options,availability,excluded=run(z)
    summary=summarize(outputs,options,availability,excluded)
    assert summary["attempted_states"]==8*sum(f["teams"] for f in d.FORMATS.values())*REPS
    outputs.to_csv(OUT/"lineups.csv",index=False);options.to_csv(OUT/"options.csv",index=False)
    availability.to_csv(OUT/"availability.csv",index=False)
    (OUT/"summary.json").write_text(json.dumps(summary,indent=2,allow_nan=False))
    print("WAIT_RESULTS",json.dumps(summary),flush=True)

if __name__=="__main__":main()
