"""FI-PRODUCT-002: frozen historical research; no new model fit or roster moves."""
from pathlib import Path
import argparse, hashlib, json
import numpy as np
import pandas as pd

KEY=["season","week","pid"]
F=KEY+["position","team","latest","games2","ppr2","opp2","opp_change","share2","share_change","role_model","recent_model"]
LABELS=["documented","strict_early","unresolved"]
BOARD=KEY+["position","team","last_record","cutoff","status","recent","mean"]
SOURCE_SHA="97ba325554cc5c8a52b53af4afbbd8d8d7b10d2ab557555aae4402aa307025ec"
BOARD_SHA="a7d5c598b8a5a3deac00e31351ca5ac95036bea6f1951c805e3a56df6ab11044"
EXPORT=KEY+["cutoff","position","games2","ppr2","opp2","opp_change","share2","share_change","watch_rank","position_pool"]
def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def align(features, board):
    # whitelist prevents labels and model outcomes from entering ranks
    a=features[F].copy()
    b=board[BOARD].copy()
    assert not a.duplicated(KEY).any() and not b.duplicated(KEY).any()
    z=a.merge(b,on=KEY,how="left",validate="one_to_one",suffixes=("","_board"),indicator=True)
    assert z._merge.eq("both").all() and z.position.eq(z.position_board).all()
    assert z.team.fillna("").eq(z.team_board.fillna("")).all()
    assert z.latest.eq(z.last_record).all() and z.latest.lt(z.week).all()
    assert z.games2.isin([1,2]).all()
    assert np.isfinite(z[["role_model","recent_model","ppr2","opp2","opp_change","share2","share_change"]]).all().all()
    return z.drop(columns=["_merge","position_board","team_board"])

def snapshot(z, demo):
    f=z.query("season==2024 and week==12").copy()
    chk=f.merge(demo[KEY+["position","team","last_record","cutoff"]],on=KEY,validate="one_to_one",suffixes=("","_demo"))
    assert len(f)==len(chk)==198
    for c in ["position","team","last_record","cutoff"]:
        assert chk[c].fillna("").eq(chk[c+"_demo"].fillna("")).all(),c
    f["watch_rank"]=pd.Series(pd.NA,index=f.index,dtype="Int64")
    f["position_pool"]=pd.Series(pd.NA,index=f.index,dtype="Int64")
    r=f[f.games2.eq(2)].sort_values(["position","role_model","pid"],ascending=[True,False,True])
    f.loc[r.index,"watch_rank"]=r.groupby("position").cumcount().add(1).astype("Int64")
    f.loc[r.index,"position_pool"]=r.groupby("position").pid.transform("size").astype("Int64")
    return f[EXPORT].sort_values(KEY).reset_index(drop=True)

def comparison(z, outcomes, funnel):
    # common support: all three rankings see exactly the same free candidates,
    # scheduled now and next two weeks. No changing thresholds on observed labels.
    assert len(funnel)==470800
    room=["season","format","seat","week","reference"]
    assert not funnel.duplicated(room+["pid"]).any()
    f=funnel[funnel.reference.eq("reserve_surplus")].copy()
    v=f.merge(z[KEY+["position","games2","mean","recent","role_model","recent_model"]],on=KEY,validate="many_to_one",suffixes=("_funnel",""))
    assert len(v)==235400 and v.position.eq(v.position_funnel).all()
    for c in ["role_model","recent_model"]:
        np.testing.assert_allclose(v[c],v[c+"_funnel"],atol=1e-10,rtol=0)
    g=v.merge(outcomes[KEY+LABELS],on=KEY,validate="many_to_one",suffixes=("_funnel",""))
    for c in LABELS: assert g[c].eq(g[c+"_funnel"]).all()
    common=g[g.ownership.eq("free")&g.known_blocked.eq(0)&g.games2.eq(2)&g["mean"].notna()].copy()
    group=room+["position"]
    result={}
    for scope,pool in [("confirmed_synthetic_free",common),("prior_actionable_subset",common[common.actionable])]:
        # select using score-only panel; attach labels only after choices frozen
        modelrows={}
        for model in ["recent","recent_model","role_model"]:
            rank=pool[group+["pid",model]].sort_values(group+[model,"pid"],ascending=[True]*len(group)+[False,True])
            choices=rank.drop_duplicates(group)[group+["pid"]]
            judged=choices.merge(outcomes[KEY+LABELS],on=KEY,validate="many_to_one")
            def stats(t):
                return {"alerts":len(t),"unique_player_weeks":len(t.drop_duplicates(KEY)),
                        **{c:int(t[c].sum()) for c in LABELS}}
            modelrows[model]={"all":stats(judged),"by_year":{str(y):stats(t) for y,t in judged.groupby("season")}}
        assert len({m["all"]["alerts"] for m in modelrows.values()})==1
        result[scope]={"candidate_room_rows":len(pool),"models":modelrows}
    return result

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--source",default=".")
    p.add_argument("--demo",default="data/fi_weekly_research/weekly-demo-2024-w12.csv")
    p.add_argument("--output",default="fi_waiver_hub")
    args=p.parse_args(); base=Path(args.source); output=Path(args.output); output.mkdir(parents=True,exist_ok=True)
    ap=base/"fi_season_hidden_upside_ci/upside_scored.csv"
    bp=base/"fi_weekly_board/weekly_replay.csv.gz"
    cp=base/"fi_season_availability_value/candidate_funnel.csv.gz"
    assert sha(ap)==SOURCE_SHA and sha(args.demo)==BOARD_SHA
    a=pd.read_csv(ap,dtype={"pid":str}); b=pd.read_csv(bp,dtype={"pid":str}); c=pd.read_csv(cp,dtype={"pid":str})
    assert len(a)==5885 and len(b)==72603 and b.model.eq("recent").sum()==24201
    assert a.documented.sum()==213 and a.strict_early.sum()==101 and a.unresolved.sum()==1093
    demo=pd.read_csv(args.demo,dtype={"pid":str})
    z=align(a,b[b.model.eq("recent")])
    s=snapshot(z,demo)
    # Changing all outcomes cannot change feature export.
    altered=a.copy()
    for col in LABELS+["actual0","actual1","actual2"]: altered[col]=-999
    pd.testing.assert_frame_equal(s,snapshot(align(altered,b[b.model.eq("recent")]),demo))
    s.to_csv(output/"waiver-demo-2024-w12.csv",index=False,float_format="%.6f")
    receipt={"experiment":"FI-PRODUCT-002","status":"RESEARCH_WATCHLIST_ONLY",
             "source_runs":{"hidden_upside":50821380893,"weekly":52228450016,"availability":50825043439},
             "source_sha256":{x.name:sha(x) for x in [ap,bp,cp,Path(args.demo)]},
             "matched_player_weeks":len(z),"rankable_current":int(z["mean"].notna().sum()),
             "demo_rows":len(s),"demo_two_future_games":int(s.games2.eq(2).sum()),
             "demo_schedule_gap":int(s.games2.ne(2).sum()),
             "demo_rank_pool":s.dropna(subset=["watch_rank"]).groupby("position").size().to_dict(),
             "demo_sha256":sha(output/"waiver-demo-2024-w12.csv"),
             "comparison":comparison(z,a,c),"outcome_mutation_test":"PASS"}
    (output/"summary.json").write_text(json.dumps(receipt,indent=2)+"\n")
    print(json.dumps(receipt,indent=2))
if __name__=="__main__": main()
