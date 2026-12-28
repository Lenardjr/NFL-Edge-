"""Historical, post-season research audit. Never imported by the decision engine."""
from pathlib import Path
import hashlib
import pandas as pd

FILE=Path(__file__).parent/"data/fi_draft_upside_research/draft-audit-2020-25.csv"
SHA="41b0d3641bd7bfba20cb9b596ddc868cd18d446e04d177c9d1e5d4be6be8c12b"
KEY=["season","position","price_bucket"]
def load_audit(path=FILE):
    if hashlib.sha256(Path(path).read_bytes()).hexdigest()!=SHA:raise ValueError("Draft audit snapshot receipt mismatch")
    a=pd.read_csv(path)
    if len(a)!=129 or a.duplicated(KEY).any() or set(a.season)!=set(range(2020,2026)):
        raise ValueError("Draft audit identity mismatch")
    for suffix in ("adp","role"):
        if not ((a[f"adp_{suffix}"]-1)//24).eq(a.price_bucket).all():
            raise ValueError("Price bucket mismatch")
    if a.draft_value_adp.sum()!=16 or a.draft_value_role.sum()!=18:
        raise ValueError("Draft audit result mismatch")
    return a
def audit_view(a,season="All",position="All",scope="All"):
    q=a.copy()
    if season!="All":q=q[q.season.eq(int(season))]
    if position!="All":q=q[q.position.eq(position)]
    if scope=="Changed selections":q=q[q.player_id_adp.ne(q.player_id_role)]
    if scope=="Challenger event gains":q=q[q.draft_value_role.eq(1)&q.draft_value_adp.eq(0)]
    if scope=="Challenger event losses":q=q[q.draft_value_role.eq(0)&q.draft_value_adp.eq(1)]
    q["price_range"]=q.price_bucket.map(lambda x:f"{24*x+1}–{24*x+24}")
    return q
