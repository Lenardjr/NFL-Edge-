"""FI-PRODUCT-003: date-qualified 2025 player profiles, depth and opportunity ledger.
Display only; no current model changes or target-season scoring inputs.
"""
from pathlib import Path
import argparse, hashlib, json, re, unicodedata
import numpy as np
import pandas as pd

CUT=pd.Timestamp("2025-08-25T00:00:00Z")
YEAR=2025
SKILL=["QB","RB","WR","TE"]
MAP={"FB":"RB"}
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def norm(s):
    return re.sub("[^a-z0-9]","",unicodedata.normalize("NFKD",str(s)).encode("ascii","ignore").decode().lower())
def team(t):return {"OAK":"LV","SD":"LAC","STL":"LA","LAR":"LA","JAC":"JAX","WSH":"WAS"}.get(t,t)
def age_at(value):
    try:t=pd.Timestamp(value)
    except Exception:return np.nan
    if pd.isna(t) or t.year<1970 or t.date()>CUT.date():return np.nan
    return CUT.year-t.year-int((CUT.month,CUT.day)<(t.month,t.day))
def source(root):
    old=root/"fi_draft_research";exp=root/"fi_draft_expanded";back=root/"fi_draft_backfield_ci"
    original=json.loads((old/"summary.json").read_text());manifest=json.loads((back/"summary.json").read_text())
    assert sha(old/"summary.json")=="ffef4703e3d056255edaada29a91a618f2954f75a5753d74567b514303247bdf"
    assert sha(exp/"summary.json")=="db431d5179c5cb198cd4d95f1f5ddcb7e2f25649aa4667e3f9e525da53d7f78e"
    # Compare committed prior receipt when supplied in CI or local archive.
    stored=json.loads((root/"data/fi_draft_research/backfield-run-50849960133-1.json").read_text())
    assert manifest==stored
    receipts={}
    def check(p,r):
        h=sha(p);assert h==r["sha256"],p;receipts[p.name]=h;return p
    master=pd.read_csv(check(old/"master.csv",original["receipts"]["master.csv"]),low_memory=False)
    adp=check(old/"adp_2025.json",original["receipts"]["adp_2025.json"])
    meta=json.loads(adp.read_bytes())["meta"];assert pd.Timestamp(meta["start_date"],tz="UTC")==CUT
    assert meta["type"]=="PPR" and meta["teams"]==12
    rawboard=pd.DataFrame(json.loads(adp.read_bytes())["players"])
    rawboard=rawboard[rawboard.position.isin(SKILL)]
    board=pd.read_csv(exp/"expanded_join.csv",dtype={"pid":str})
    board=board[board.season.eq(YEAR)][["player_id","pid","name","position","adp","position_rank","identity_status"]]
    pairs=board.merge(rawboard[["player_id","name","position","adp"]],on="player_id",suffixes=("","_raw"),validate="one_to_one")
    assert len(pairs)==len(board)==len(rawboard)==206 and pairs.name.eq(pairs.name_raw).all() and pairs.position.eq(pairs.position_raw).all()
    np.testing.assert_allclose(pairs.adp,pairs.adp_raw,rtol=0,atol=1e-10)
    rec=next(x for x in manifest["depth_audit"] if x["season"]==YEAR)
    dep=pd.read_csv(check(back/"depth_raw/depth_charts_2025.csv.gz",rec["receipt"]),low_memory=False)
    hist=[]
    fields=["player_id","season","week","season_type","team","position","fantasy_points_ppr","attempts","carries","targets","receptions","rushing_yards","receiving_yards","passing_yards","passing_tds","rushing_tds","receiving_tds"]
    for y in (2022,2023,2024):
        name=f"weekly_{y}.csv"
        w=pd.read_csv(check(old/name,original["receipts"][name]),usecols=fields,low_memory=False)
        assert set(w.season)=={y}
        w=w[w.season_type.eq("REG")&w.week.between(1,17)&w.player_id.notna()].copy()
        assert w.week.nunique()==17 and not w.duplicated(["player_id","week"]).any()
        assert np.isfinite(w[fields[6:]]).all().all()
        w["team"]=w.team.map(team)
        w["room_pos"]=w.position.replace(MAP)
        w["opp"]=w.attempts+w.carries+w.targets
        w["hit30"]=w.fantasy_points_ppr.ge(30)
        w["hit40"]=w.fantasy_points_ppr.ge(40)
        hist.append(w)
    return master,board,dep,pd.concat(hist,ignore_index=True),receipts

def depth_snapshot(raw,master):
    d=raw.copy();d["stamp"]=pd.to_datetime(d.dt,utc=True,errors="raise")
    d=d[d.stamp.lt(CUT)].copy()
    d=d[d.stamp.eq(d.groupby("team").stamp.transform("max"))].copy()
    assert len(d)==3214 and d.team.nunique()==32 and d.stamp.lt(CUT).all()
    assert master.gsis_id.is_unique and master.espn_id.dropna().is_unique and d.espn_id.notna().all()
    known=master.set_index("gsis_id").espn_id
    cross=master.dropna(subset=["espn_id"]).set_index("espn_id").gsis_id
    espn=d.espn_id.map(cross)
    competing=d.gsis_id.notna()&espn.notna()&d.gsis_id.ne(espn)
    # Raw identities must not contradict the matching unique master crosswalk.
    assert not competing.any()
    d["identity_source"]=np.where(d.gsis_id.notna(),"depth GSIS",np.where(espn.notna(),"unique ESPN crosswalk","ESPN only — bio unresolved"))
    d["pid"]=d.gsis_id.fillna(espn)
    d["profile_id"]=["gsis:"+p if pd.notna(p) else "espn:"+str(int(e)) for p,e in zip(d.pid,d.espn_id)]
    d["team"]=d.team.map(team)
    d["team_conflict"]=d.groupby("profile_id").team.transform("nunique").gt(1)
    assert d.team.nunique()==32 and d.profile_id.notna().all()
    cols=["profile_id","pid","espn_id","player_name","team","pos_grp","pos_abb","pos_name","pos_slot","pos_rank","dt","identity_source","team_conflict"]
    return d[cols].sort_values(["team","pos_grp","pos_abb","pos_rank","pos_slot","profile_id"]).reset_index(drop=True)

def build_profiles(d,board,master,hist):
    # preserve all chart identities, all market entries, and explicit ambiguity.
    rows=[]
    for key,g in d.groupby("profile_id"):
        pids=g.pid.dropna().unique();assert len(pids)<=1
        teams=sorted(g.team.unique())
        rows.append(dict(profile_id=key,pid=pids[0] if len(pids) else None,
            player_name=g.player_name.iloc[0],team=teams[0] if len(teams)==1 else None,
            depth_teams=" / ".join(teams),depth_positions=" / ".join(sorted(g.pos_abb.unique())),
            depth_status="conflicting team entries" if len(teams)>1 else "timestamped depth chart",
            depth_as_of=g.dt.max()))
    p=pd.DataFrame(rows)
    market=[]
    for r in board.itertuples():
        q=d[d.pid.eq(r.pid)&d.pos_abb.eq(r.position)] if pd.notna(r.pid) else d.iloc[0:0]
        method="archived GSIS"
        if pd.isna(r.pid):
            # Suffix-preserving exact normalized name and matching position in dated source.
            q=d[d.player_name.map(norm).eq(norm(r.name))&d.pos_abb.eq(r.position)]
            method="unique dated depth name + position (display only)"
        ids=q.profile_id.unique()
        if len(ids)==1:key=ids[0]
        elif len(ids)>1:raise ValueError("Ambiguous snapshot join "+r.name)
        else:
            key="gsis:"+r.pid if pd.notna(r.pid) else "adp:"+str(r.player_id)
            if key not in set(p.profile_id):
                p=pd.concat([p,pd.DataFrame([dict(profile_id=key,pid=r.pid,player_name=r.name,depth_status="not found in dated chart")])],ignore_index=True)
            method="archived GSIS; depth position unverified" if pd.notna(r.pid) else "unresolved ADP identity"
        market.append(dict(profile_id=key,adp_id=r.player_id,adp_name=r.name,adp_position=r.position,
            adp=r.adp,pos_adp=r.position_rank,adp_link_method=method))
    market=pd.DataFrame(market)
    assert len(market)==206 and market.profile_id.is_unique
    p=p.merge(market,on="profile_id",how="left",validate="one_to_one")
    bio=master[["gsis_id","birth_date","rookie_season","draft_year","draft_round","draft_pick","draft_team","college_name","height","weight"]].rename(columns={"gsis_id":"pid"})
    p=p.merge(bio,on="pid",how="left",validate="many_to_one")
    p["age"]=p.birth_date.map(age_at)
    p["seasons_since_rookie"]=np.where(p.rookie_season.le(YEAR),YEAR-p.rookie_season,np.nan)
    p.loc[p.draft_year.gt(YEAR),["draft_year","draft_round","draft_pick","draft_team"]]=np.nan
    p.loc[p.rookie_season.gt(YEAR),["rookie_season","seasons_since_rookie"]]=np.nan
    # Recorded master height/weight are not guaranteed dated to 2025; never model features.
    # All statistics strictly from completed 2022–24 W1–17, including zero-point records.
    h=hist.groupby(["player_id","season"]).agg(ppr=("fantasy_points_ppr","sum"),records=("week","nunique"),
        attempts=("attempts","sum"),carries=("carries","sum"),targets=("targets","sum"),receptions=("receptions","sum"),
        pass_yards=("passing_yards","sum"),rush_yards=("rushing_yards","sum"),rec_yards=("receiving_yards","sum"),
        pass_td=("passing_tds","sum"),rush_td=("rushing_tds","sum"),rec_td=("receiving_tds","sum"),
        opp=("opp","sum"),games30=("hit30","sum"),games40=("hit40","sum")).reset_index()
    h["ppg_recorded"]=h.ppr/h.records
    h=h.rename(columns={"player_id":"pid"})
    p=p.sort_values(["adp","player_name","profile_id"],na_position="last").reset_index(drop=True)
    stats=p.loc[p.pid.notna(),["profile_id","pid"]].merge(h,on="pid",how="inner",validate="one_to_many")
    assert not stats.duplicated(["profile_id","season"]).any()
    return p,stats.drop(columns="pid").sort_values(["profile_id","season"]).reset_index(drop=True)

def opportunity(d,p,hist):
    """Confirmed snapshot movement, not invented free workload. Unknown stays unknown."""
    prev=hist[hist.season.eq(2024)&hist.room_pos.isin(SKILL)]
    room=prev.groupby(["team","room_pos","player_id"],as_index=False).opp.sum().rename(columns={"player_id":"pid","team":"prior_team","room_pos":"position","opp":"prior_opp"})
    membership=p[p.pid.notna()].set_index("pid").team
    assert membership.index.is_unique
    room["snapshot_team"]=room.pid.map(membership)
    room["status"]=np.select([room.snapshot_team.isna(),room.prior_team.eq(room.snapshot_team)],["unknown","retained"],default="documented elsewhere in snapshot")
    room["departed"]=room.prior_opp.where(room.status.eq("documented elsewhere in snapshot"),0.)
    room["retained"]=room.prior_opp.where(room.status.eq("retained"),0.)
    room["unknown"]=room.prior_opp.where(room.status.eq("unknown"),0.)
    out=room.groupby(["prior_team","position"])[["prior_opp","departed","retained","unknown"]].sum().reset_index().rename(columns={"prior_team":"team"})
    inc=room.groupby(["snapshot_team","position"]).departed.sum().reset_index().rename(columns={"snapshot_team":"team","departed":"incoming_prior_opp"})
    out=out.merge(inc,on=["team","position"],how="left",validate="one_to_one")
    out["incoming_prior_opp"]=out.incoming_prior_opp.fillna(0)
    assert len(out)==128 and np.allclose(out.prior_opp,out.departed+out.retained+out.unknown)
    assert np.isclose(out.departed.sum(),out.incoming_prior_opp.sum())
    out["departed_share"]=out.departed/out.prior_opp;out["unknown_share"]=out.unknown/out.prior_opp
    return out.sort_values(["team","position"]).reset_index(drop=True),room.sort_values(["prior_team","position","prior_opp"],ascending=[True,True,False]).reset_index(drop=True)

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--source",default=".");ap.add_argument("--output",default="fi_player_scouting");a=ap.parse_args()
    out=Path(a.output);out.mkdir(parents=True,exist_ok=True)
    master,board,raw,hist,receipts=source(Path(a.source))
    d=depth_snapshot(raw,master);p,s=build_profiles(d,board,master,hist);r,l=opportunity(d,p,hist)
    files={"profiles-2025.csv":p,"depth-2025.csv":d,"history-2022-24.csv":s,"team-opportunity-2025.csv":r,"opportunity-ledger-2025.csv":l}
    for name,x in files.items():x.to_csv(out/name,index=False,float_format="%.5f")
    m=p[p.adp_id.notna()]
    # prove post-cutoff source rows cannot change the snapshot; no target season scores are opened.
    mutated=raw.copy();after=pd.to_datetime(mutated.dt,utc=True).ge(CUT);mutated.loc[after,"player_name"]="FUTURE MUTATION"
    pd.testing.assert_frame_equal(d,depth_snapshot(mutated,master))
    report=dict(experiment="FI-PRODUCT-003",cutoff=str(CUT),snapshot_min=d.dt.min(),snapshot_max=d.dt.max(),
        profiles=len(p),depth_entries=len(d),teams=d.team.nunique(),depth_identities=d.profile_id.nunique(),
        age_coverage=int(p.age.notna().sum()),adp_profiles=len(m),adp_age_coverage=int(m.age.notna().sum()),
        adp_depth_coverage=int(m.depth_as_of.notna().sum()),adp_depth_link_recovered=int(m.adp_link_method.str.startswith("unique dated").sum()),
        no_adp_depth_profiles=int(p.adp_id.isna().sum()),no_adp_skill_profiles=int(p.adp_id.isna().mul(p.depth_positions.fillna("").str.split(" / ").map(lambda a:bool(set(a)&set(SKILL)))).sum()),
        conflict_profiles=int(p.depth_status.eq("conflicting team entries").sum()),unknown_age_profiles=int(p.age.isna().sum()),
        historical_profile_seasons=len(s),room_rows=len(r),past_only_mutation="PASS",source_sha256=receipts,
        file_sha256={name:sha(out/name) for name in files})
    (out/"summary.json").write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps(report,indent=2))
if __name__=="__main__":main()
