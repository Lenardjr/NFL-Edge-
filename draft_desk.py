"""NFL Edge historical draft desk. No target-season outcomes or live player feed."""
from pathlib import Path
import hashlib
import numpy as np
import pandas as pd

DATA=Path(__file__).resolve().parent/"data/fi_draft_research/draft-desk-2025.csv"
SHA256="5bd7453b6f297b392dfaa9aa28c371af3caa3eb33810c7fe085995a4a55ab63c"
FIELDS=("player_id","name","position","adp","position_rank","draft_std","market","blend","ridge_history","role_all","previous_points","prior_recorded_weeks","prior_opp_per_record","late_opp_change","prior_non_td_ppr_per_opp","history_available","context_available","peer_departed_share","peer_arrived_share","confirmed_drafted_rookie","nfl_pick")
FORMATS={
 "8-team · WR/TE combined":{"teams":8,"required":{"QB":1,"RB":2,"REC":2},"flex":1,"bench":2},
 "12-team · Separate TE":{"teams":12,"required":{"QB":1,"RB":2,"WR":2,"TE":1},"flex":1,"bench":2},
}
FIELD_NAMES={"market":"Market + roster value","blend":"75/25 market + prior points","ridge_history":"History ridge challenger"}
DETAIL_FIELDS={"market":"ADP-derived PPR forecast","blend":"75/25 market + prior points","ridge_history":"History ridge forecast","role_all":"Role/context challenger forecast","previous_points":"Prior-season PPR","prior_recorded_weeks":"Prior recorded weeks","prior_opp_per_record":"Prior opportunities / recorded game","late_opp_change":"Late minus early opportunities / game","prior_non_td_ppr_per_opp":"Prior non-TD PPR / opportunity","peer_departed_share":"Departed peer opportunity share","peer_arrived_share":"Arrived peer opportunity share","nfl_pick":"NFL draft pick (if mapped)"}

def load_board(path=DATA):
    path=Path(path)
    if hashlib.sha256(path.read_bytes()).hexdigest()!=SHA256:raise ValueError("Frozen preseason board digest mismatch")
    f=pd.read_csv(path)
    if tuple(f.columns)!=FIELDS or len(f)!=206 or f.player_id.duplicated().any():raise ValueError("Invalid board")
    if not np.isfinite(f[["adp","draft_std","market","blend","ridge_history","role_all"]].to_numpy()).all():raise ValueError("Missing board forecasts")
    if not f.position.isin(["QB","RB","WR","TE"]).all():raise ValueError("Unknown position")
    return f.sort_values(["adp","player_id"]).reset_index(drop=True)

class Desk:
    def __init__(self,board,fmt,seat):
        self.board=board;self.fmt=fmt;self.seat=seat-1
        self.n=fmt["teams"];self.req=np.array(list(fmt["required"].values()),dtype=int)
        self.groups=tuple(fmt["required"]);self.flex=fmt["flex"]
        self.rounds=int(self.req.sum()+self.flex+fmt["bench"])
        self.order=[s for r in range(self.rounds) for s in (range(self.n) if r%2==0 else range(self.n-1,-1,-1))]
        pos=board.position.replace({"WR":"REC","TE":"REC"}) if "REC" in self.groups else board.position
        self.grp=np.array([self.groups.index(p) for p in pos]);self.ids=board.player_id.astype(int).tolist()
        self.index={p:i for i,p in enumerate(self.ids)}
        self.v={field:board[field].to_numpy(float) for field in FIELD_NAMES}
        self.repl={f:self.replacement(v) for f,v in self.v.items()}
        assert 0<=self.seat<self.n and len(board)>=len(self.order)
    def replacement(self,v):
        ranks=self.req*self.n;ranks[1]+=int(np.ceil(self.n/2));ranks[2]+=int(np.floor(self.n/2))
        return np.array([np.sort(v[self.grp==p])[::-1][rank] for p,rank in enumerate(ranks)])
    def deficit(self,count):
        return int(np.maximum(0,self.req-count).sum()+max(0,self.flex-int(np.maximum(0,count[1:]-self.req[1:]).sum())))
    def state(self,log):
        if len(log)>len(self.order) or len(set(log))!=len(log) or not set(log)<=set(self.ids):raise ValueError("Invalid or duplicate draft picks")
        teams=[[] for _ in range(self.n)];counts=np.zeros((self.n,len(self.req)),int);free=set(range(len(self.ids)))
        for k,id in enumerate(log):
            i=self.index[id];owner=self.order[k]
            teams[owner].append(i);counts[owner,self.grp[i]]+=1;free.remove(i)
        return teams,counts,free
    def legal(self,idx,owner,counts,free,remaining):
        # Same FI-DRAFT-005 legality and QB cap.
        if idx not in free:return False
        p=self.grp[idx];stock=int(sum(self.grp[i]==p for i in free))
        before=max(0,int(self.req[p]-counts[owner,p]));after=max(0,int(self.req[p]-counts[owner,p]-1))
        if stock-1<int(np.maximum(0,self.req[p]-counts[:,p]).sum())-before+after:return False
        if p==0 and counts[owner,p]>=2:return False
        new=counts[owner].copy();new[p]+=1
        return self.deficit(new)<=remaining
    def available(self,log):
        k=len(log)
        if k==len(self.order):return []
        teams,counts,free=self.state(log);owner=self.order[k];remaining=self.rounds-len(teams[owner])-1
        return [i for i in sorted(free) if self.legal(i,owner,counts,free,remaining)]
    def utility(self,roster,field):
        v=self.v[field];r=self.repl[field];extras=[];total=0.
        for p,num in enumerate(self.req):
            a=sorted((float(v[i]) for i in roster if self.grp[i]==p),reverse=True)
            take=min(num,sum(val>r[p] for val in a));total+=sum(a[:take])+(num-take)*r[p]
            if p:extras.extend(a[take:])
        extras.extend([max(r[1:])]*self.flex)
        return total+sum(sorted(extras,reverse=True)[:self.flex])
    def rankings(self,log,field):
        if field not in FIELD_NAMES:raise ValueError("Unknown forecast")
        k=len(log)
        if k==len(self.order):return pd.DataFrame()
        teams,_,_=self.state(log);owner=self.order[k];roster=teams[owner]
        base=self.utility(roster,field);available=self.available(log);window=set(available[:2*self.n])
        rows=[]
        for i in available:
            p=self.board.iloc[i];proj=self.v[field][i];replacement=self.repl[field][self.grp[i]]
            gain=self.utility([*roster,i],field)-base
            tie=.02*max(0.,proj-replacement)
            rows.append(dict(id=int(p.player_id),name=p["name"],position=p.position,adp=float(p.adp),projection=float(proj),
              replacement=float(replacement),marginal=float(gain),score=float(gain+tie),window=i in window,
              adp_rank_gap=float(p.adp-(k+1))))
        return pd.DataFrame(rows).sort_values(["score","adp","id"],ascending=[False,True,True]).reset_index(drop=True) if rows else pd.DataFrame()
    def add(self,log,id):
        if self.index.get(id) not in self.available(log):raise ValueError("Player not available or violates modeled roster rules")
        return [*log,int(id)]
    def auto(self,log,stop_round=None):
        """Choose mean-ADP first legal pick for opponents (or all before mock round)."""
        while len(log)<len(self.order):
            k=len(log);round_number=k//self.n+1
            if self.order[k]==self.seat and (stop_round is None or round_number>=stop_round):break
            available=self.available(log)
            if not available:raise ValueError("No legal picks remain within archived pool")
            log=self.add(log,self.ids[available[0]])
        return log
    def next_pick(self,log,seat=None):
        owner=self.seat if seat is None else seat
        return next((i+1 for i in range(len(log)+1,len(self.order)) if self.order[i]==owner),None)
    def two_pick_scenario(self,log,id,field,target_position=None):
        """Deterministic ADP simulation, NOT a probability of availability."""
        if len(log)>=len(self.order):return None
        owner=self.order[len(log)]
        if owner!=self.seat:raise ValueError("Two-pick scenario requires your turn")
        new=self.add(log,id);new=self.auto(new)
        if len(new)==len(self.order):return None
        if self.order[len(new)]!=self.seat:raise ValueError("Unexpected next turn")
        ranks=self.rankings(new,field)
        if ranks.empty:return None
        choices=ranks[ranks.window]
        if target_position and target_position!="All":
            specific=choices[choices.position.eq(target_position)]
            if len(specific):choices=specific
        best=choices.iloc[0];result=self.add(new,int(best.id))
        teams,_,_=self.state(result)
        return dict(next_pick=len(new)+1,next_id=int(best.id),next_name=best["name"],next_position=best.position,
          expected_lineup=float(self.utility(teams[self.seat],field)),available={self.ids[i] for i in self.available(new)})
