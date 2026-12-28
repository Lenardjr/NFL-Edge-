"""Read-only archive for potential future contributors; not claim advice."""
import hashlib
from pathlib import Path
import pandas as pd

DEFAULT=Path(__file__).parent/"data/fi_waiver_research/waiver-demo-2024-w12.csv"
SHA="44096225de9a8c6c3b6a6cd6047156efc8e5f0c390c7269b9e1a7b4b32565f6a"
KEY=["season","week","pid","cutoff","position"]
FIELDS=KEY+["games2","ppr2","opp2","opp_change","share2","share_change","watch_rank","position_pool"]
def load_watchlist(board,path=DEFAULT):
    if hashlib.sha256(Path(path).read_bytes()).hexdigest()!=SHA:
        raise ValueError("Waiver snapshot receipt mismatch")
    w=pd.read_csv(path,dtype={"pid":str,"watch_rank":"Int64","position_pool":"Int64"})
    if set(w.columns)!=set(FIELDS) or len(w)!=198 or not w.pid.is_unique:
        raise ValueError("Waiver snapshot schema mismatch")
    if not w.games2.isin([1,2]).all():
        raise ValueError("Unexpected future schedule count")
    for pos,n in {"RB":53,"WR":69,"TE":36}.items():
        r=w[w.position.eq(pos)&w.games2.eq(2)]
        if len(r)!=n or set(r.watch_rank)!=set(range(1,n+1)) or not r.position_pool.eq(n).all():
            raise ValueError("Waiver rank mismatch")
    if not w.loc[w.games2.eq(1),["watch_rank","position_pool"]].isna().all().all():
        raise ValueError("Schedule-gap players should not be ranked")
    if len(board[KEY].merge(w[KEY],on=KEY,validate="one_to_one"))!=len(w):
        raise ValueError("Weekly and waiver snapshots don't match")
    return w

def free_watchlist(annotated_board,watch,position="All"):
    a=annotated_board[annotated_board.ownership.eq("Confirmed free")].merge(watch,on=KEY,how="inner",validate="one_to_one")
    if position!="All":a=a[a.position.eq(position)]
    a["schedule_note"]="Two future games scheduled (proxy)"
    a.loc[a.games2.eq(1),"schedule_note"]="Future schedule gap — monitor only"
    a["weekly_note"]=a.outlook
    a.loc[a.status.eq("bye_proxy"),"weekly_note"]="Possible current bye — not a start"
    return a.sort_values(["position","watch_rank","pid"],na_position="last")
