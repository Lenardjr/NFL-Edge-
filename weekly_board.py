"""Historical weekly outlook display and user-supplied ownership comparisons."""
from pathlib import Path
import hashlib
import pandas as pd
import numpy as np

DEFAULT=Path(__file__).parent/"data/fi_weekly_research/weekly-demo-2024-w12.csv"
SHA="4efcf9b3743264d567ad67d04663407f32c98c7dd44f1a6cd210258aa7f594d0"
POSITIONS=("QB","RB","WR","TE")
LOW={"QB":12.,"RB":8.,"WR":8.,"TE":6.}

def load_board(path=DEFAULT):
    data=Path(path).read_bytes()
    if hashlib.sha256(data).hexdigest()!=SHA:raise ValueError("Weekly snapshot receipt mismatch")
    q=pd.read_csv(path,dtype={"pid":str},keep_default_na=True)
    assert len(q)==541 and q.pid.is_unique and q.projection.notna().sum()==278
    assert set(q.position)==set(POSITIONS) and set(q.season)=={2024} and set(q.week)=={12}
    assert q.cutoff.nunique()==1 and not any("actual" in x for x in q)
    ranked=q.projection.notna()
    assert (q.loc[ranked,"status"]=="scheduled_proxy").all() and q.loc[ranked,"records"].ge(2).all()
    assert np.isfinite(q.loc[ranked,["projection","p20","p80","p90"]]).all().all()
    assert (q.loc[ranked,"p20"]<=q.loc[ranked,"p80"]).all() and (q.loc[ranked,"p80"]<=q.loc[ranked,"p90"]).all()
    return q

def annotated(board,own=(),opponent=(),free=(),other=()):
    masks=[set(x) for x in (own,opponent,free,other)]
    if any(masks[i]&masks[j] for i in range(4) for j in range(i+1,4)):raise ValueError("Ownership categories overlap")
    if not set.union(set(),*masks)<=set(board.pid):raise ValueError("Unknown player ID")
    q=board.copy()
    for name,s in zip(("Your roster","Opponent","Confirmed free","Other rostered"),masks):
        q.loc[q.pid.isin(s),"ownership"]=name
    q["ownership"]=q.ownership.fillna("Unassigned") if "ownership" in q else "Unassigned"
    q["rank"]=pd.Series(pd.NA,index=q.index,dtype="Int64")
    r=q[q.projection.notna()].sort_values(["position","projection","pid"],ascending=[True,False,True])
    q.loc[r.index,"rank"]=r.groupby("position").cumcount().add(1).astype("Int64")
    q["outlook"]="Verify status / history"
    q.loc[q.status.eq("bye_proxy"),"outlook"]="Possible bye — verify"
    good=q.projection.notna()
    q.loc[good,"outlook"]="Historical estimate"
    q.loc[good&q.p20.lt(q.position.map(LOW)),"outlook"]="Downside watch"
    return q

def alternatives(board,selected,minimum=0.):
    p=board[board.pid.eq(selected)]
    if len(p)!=1:raise ValueError("Unknown compare player")
    a=p.iloc[0]
    if a.ownership!="Your roster":raise ValueError("Select a player from your roster")
    r=board[board.position.eq(a.position)&board.ownership.eq("Confirmed free")&board.projection.notna()].copy()
    r["projection_gap"]=r.projection-a.projection
    r["lower_range_gap"]=r.p20-a.p20
    r["ceiling_gap"]=r.p90-a.p90
    # An unranked starter means no evidence of a numeric upgrade. Offer viewable
    # candidates only, no guessed baseline or auto-add recommendation.
    if np.isfinite(a.projection):r=r[r.projection_gap.ge(minimum)]
    return r.sort_values(["projection","pid"],ascending=[False,True])
