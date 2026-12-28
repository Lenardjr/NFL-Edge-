"""FI-DRAFT-010: price-matched draft value and repeat explosive scoring study.
Fixed development replay, not a trained production model. No case registry read.
"""
from pathlib import Path
import argparse, hashlib, json
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
import fi_draft_baseline as base

KEY=["season","player_id"]
POS=("QB","RB","WR","TE")
TOP={"QB":6,"RB":12,"WR":12,"TE":6}
EVAL=range(2020,2026)
MARKET=["log_adp","log_pos_adp"]
ROLE=["prior_total","prior_records","prior_opp_rate","prior_nontd_eff","prior_late_change",
      "prior_late_ppr_change","earlier_peak_total","earlier_peak_opp_rate"]
SPIKE=["prior_30","prior_40","prior_p90","prior_20","prior_max"]
MODELS={"market":MARKET,"role":MARKET+ROLE,"role_spike":MARKET+ROLE+SPIKE}
LABELS=["finish","season_ppr","records","games30","games40","draft_value","repeat30"]
EXPECTED=1728

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def load_inputs(root):
    old=root/"fi_draft_research"; expanded=root/"fi_draft_expanded"
    a=json.loads((old/"summary.json").read_text());e=json.loads((expanded/"summary.json").read_text())
    assert sha(old/"summary.json")=="ffef4703e3d056255edaada29a91a618f2954f75a5753d74567b514303247bdf"
    assert sha(expanded/"summary.json")=="db431d5179c5cb198cd4d95f1f5ddcb7e2f25649aa4667e3f9e525da53d7f78e"
    receipts={}
    def check(path,record):
        actual=sha(path);assert actual==record["sha256"],path
        receipts[path.name]=actual;return path
    master=pd.read_csv(check(old/"master.csv",a["receipts"]["master.csv"]),low_memory=False)
    sched=pd.read_csv(check(old/"schedule.csv",a["receipts"]["schedule.csv"]),low_memory=False)
    ind=base.identity(master)
    boards=[]
    for y in range(2016,2026):
        name=f"adp_{y}.json"
        p=check((old if y>=2022 else expanded/"raw_older")/name,
                (a["receipts"] if y>=2022 else e["new_receipts"])[name])
        first=pd.to_datetime(sched.loc[sched.season.eq(y)&sched.game_type.eq("REG"),"gameday"]).min()
        v,meta=base.parse_adp(json.loads(p.read_bytes()),y,first,ind)
        assert len(v)>0 and pd.Timestamp(meta["end_date"])<first
        boards.append(v)
    draft=pd.concat(boards,ignore_index=True)
    assert len(draft)==EXPECTED and not draft.duplicated(KEY).any()
    # Reconstruct identities/cost from raw archived inputs, reconcile with prior panel.
    archived=pd.read_csv(expanded/"expanded_join.csv",dtype={"pid":str})
    cols=KEY+["name","position","adp","position_rank","pid","identity_status"]
    d=draft[cols].sort_values(KEY).reset_index(drop=True);q=archived[cols].sort_values(KEY).reset_index(drop=True)
    d["pid"]=d.pid.fillna("");q["pid"]=q.pid.fillna("")
    pd.testing.assert_frame_equal(d,q,check_dtype=False,atol=1e-10,rtol=0)
    histories=[]
    for y in range(2015,2026):
        name=f"weekly_{y}.csv"
        p=check((old if y>=2021 else expanded/"raw_older")/name,
                (a["receipts"] if y>=2021 else e["new_receipts"])[name])
        fields=["player_id","season","week","season_type","position","fantasy_points_ppr","attempts","carries","targets","passing_tds","rushing_tds","receiving_tds"]
        w=pd.read_csv(p,usecols=fields)
        assert set(w.season)=={y}
        w=w[w.season_type.eq("REG")&w.week.between(1,17)&w.player_id.notna()].copy()
        assert w.week.nunique()==17 and not w.duplicated(["player_id","week"]).any()
        assert np.isfinite(w[fields[5:]]).all().all()
        # Stable single scoring position from last recorded week, not ADP universe.
        w=w.sort_values(["player_id","week"])
        w["opp"]=w.attempts+w.carries+w.targets
        w["nontd"]=w.fantasy_points_ppr-4*w.passing_tds-6*(w.rushing_tds+w.receiving_tds)
        w["hit20"]=w.fantasy_points_ppr.ge(20);w["hit30"]=w.fantasy_points_ppr.ge(30);w["hit40"]=w.fantasy_points_ppr.ge(40)
        g=w.groupby("player_id").agg(position=("position","last"),total=("fantasy_points_ppr","sum"),
              records=("week","nunique"),opp=("opp","sum"),nontd=("nontd","sum"),
              spike20=("hit20","sum"),spike30=("hit30","sum"),spike40=("hit40","sum"),
              maximum=("fantasy_points_ppr","max"),p90=("fantasy_points_ppr",lambda x:x.quantile(.9)))
        early=w[w.week.le(11)].groupby("player_id").agg(eopp=("opp","mean"),eppr=("fantasy_points_ppr","mean"),en=("week","size"))
        late=w[w.week.gt(11)].groupby("player_id").agg(lopp=("opp","mean"),lppr=("fantasy_points_ppr","mean"),ln=("week","size"))
        g=g.join(early).join(late)
        g["opp_rate"]=g.opp/g.records
        g["nontd_eff"]=np.where(g.opp.ge(15),g.nontd/g.opp,np.nan)
        g["late_change"]=(g.lopp-g.eopp).where(g.en.ge(2)&g.ln.ge(2))
        g["late_ppr_change"]=(g.lppr-g.eppr).where(g.en.ge(2)&g.ln.ge(2))
        g["finish"]=g.groupby("position").total.rank(method="min",ascending=False)
        g["season"]=y
        histories.append(g.reset_index().rename(columns={"player_id":"pid"}))
    return draft,pd.concat(histories,ignore_index=True),receipts

def features(draft,hist):
    """No target-year rows in feature builder; outcome table stays separate."""
    b=draft[KEY+["name","position","adp","position_rank","pid","identity_status"]].copy()
    b["log_adp"]=np.log(b.adp);b["log_pos_adp"]=np.log(b.position_rank)
    b["late"]=b.position_rank.gt(b.position.map(TOP))
    h=hist.set_index(["pid","season"])
    rows=[]
    for r in b.itertuples():
        prev=h.reindex([(r.pid,r.season-1),(r.pid,r.season-2),(r.pid,r.season-3)])
        # Only preceding seasons; position changes cannot inherit the wrong position.
        prev=prev.where(prev.position.eq(r.position),np.nan)
        p=prev.iloc[0];older=prev.iloc[1:]
        row={"prior_total":p.total,"prior_records":p.records,"prior_opp_rate":p.opp_rate,
            "prior_nontd_eff":p.nontd_eff,"prior_late_change":p.late_change,
            "prior_late_ppr_change":p.late_ppr_change,"earlier_peak_total":older.total.max(),
            "earlier_peak_opp_rate":older.opp_rate.max(),"prior_30":p.spike30,"prior_40":p.spike40,
            "prior_90":p.p90,"prior_20":p.spike20,"prior_max":p.maximum}
        row["prior_p90"]=row.pop("prior_90");rows.append(row)
    return pd.concat([b.reset_index(drop=True),pd.DataFrame(rows)],axis=1)

def grade(draft,hist):
    g=draft[KEY+["pid","position","position_rank"]].merge(
        hist[["pid","season","position","finish","total","records","spike30","spike40"]],
        on=["pid","season","position"],how="left",validate="many_to_one")
    g=g.rename(columns={"total":"season_ppr","spike30":"games30","spike40":"games40"})
    threshold=g.position.map(TOP);known=g.finish.notna()
    # Starter-tier finish and meaningful position-rank surplus, not simply one-slot gain.
    g["draft_value"]=np.where(known,((g.finish<=threshold)&(g.position_rank-g.finish>=threshold/2)).astype(float),np.nan)
    g["repeat30"]=np.where(known,g.games30.ge(2).astype(float),np.nan)
    return g[KEY+LABELS]

def matrix(train,test,fields):
    a=train[fields].to_numpy(float);b=test[fields].to_numpy(float)
    good=np.isfinite(a);m=np.array([np.median(a[good[:,j],j]) if good[:,j].any() else 0. for j in range(a.shape[1])])
    af=np.where(good,a,m);bf=np.where(np.isfinite(b),b,m)
    sd=np.maximum(af.std(axis=0),1e-6)
    return (np.column_stack([np.clip((af-m)/sd,-5,5),~good]),
            np.column_stack([np.clip((bf-m)/sd,-5,5),~np.isfinite(b)]))

def fit(train,test,target,fields):
    assert train.season.max()<test.season.min()
    a,b=matrix(train,test,fields);y=train[target].to_numpy(int)
    if len(np.unique(y))<2:
        return np.repeat((y.sum()+1)/(len(y)+2),len(b))
    m=LogisticRegression(C=1,solver="lbfgs",max_iter=1000,tol=1e-9)
    m.fit(a,y)
    return m.predict_proba(b)[:,1]

def predict(f,y):
    train=f.merge(y,on=KEY,validate="one_to_one")
    outputs=[]
    for year in EVAL:
        for pos in POS:
            for target in ["draft_value","repeat30"]:
                group=f.position.eq(pos)
                if target=="draft_value":group &= f.late
                test=f[group&f.season.eq(year)].sort_values(KEY)
                tr=train[train.position.eq(pos)&train.season.lt(year)&train[target].notna()]
                if target=="draft_value":tr=tr[tr.late]
                tr=tr.sort_values(KEY)
                assert len(tr)>10 and len(test)>0
                scores=test[KEY+["name","position","adp","position_rank","identity_status","prior_records"]].copy()
                scores["target"]=target
                scores["adp_order"]=-test.adp.to_numpy()
                for model,fields in MODELS.items():
                    scores[model]=fit(tr,test,target,fields)
                # Verify appending arbitrary future outcome values cannot affect test scores.
                modified=test.assign(**{c:99999 for c in LABELS})
                for model,fields in MODELS.items():
                    np.testing.assert_allclose(scores[model],fit(tr,modified,target,fields),atol=0,rtol=0)
                outputs.append(scores)
    return pd.concat(outputs,ignore_index=True)

def evaluate(pred,grades):
    selections=[];results={};coverage={}
    for target in ["draft_value","repeat30"]:
        q=pred[pred.target.eq(target)].copy()
        graded=q.merge(grades,on=KEY,validate="one_to_one")
        seen=graded[graded[target].notna()]
        coverage[target]={"candidates":len(q),"resolved":len(seen),"events":int(seen[target].sum()),
            "missing_prior_history":int(q.prior_records.isna().sum()),
            "brier":{m:float(((seen[m]-seen[target])**2).mean()) for m in MODELS},
            "by_position":{p:{"candidates":len(g),"resolved":int(g[target].notna().sum()),
                         "events":int(g[target].sum())} for p,g in graded.groupby("position")}}
        results[target]={}
        for width in (24,12):
            t=q.copy();t["price_bucket"]=np.floor((t.adp-1)/width).astype(int)
            group=["season","position","price_bucket"]
            # All same-position candidates in same ADP band, groups with actual choice (>=2).
            t=t[t.groupby(group).player_id.transform("size").ge(2)]
            methods={}
            chosen={}
            for m in ("adp_order",*MODELS):
                sel=t.sort_values(group+[m,"adp","player_id"],ascending=[True]*len(group)+[False,True,True]).drop_duplicates(group)
                sel=sel.merge(grades,on=KEY,validate="one_to_one").assign(model=m,bucket_width=width)
                selections.append(sel);chosen[m]=sel
                def stats(s):
                    resolved=s[s[target].notna()]
                    return {"slots":len(s),"resolved":len(resolved),"hits":int(resolved[target].sum()),
                           "unresolved":len(s)-len(resolved),"recorded_40_hit_players":int(resolved.games40.ge(1).sum()),
                           "recorded_30_games":int(resolved.games30.sum()),
                           "mean_resolved_points":float(resolved.season_ppr.mean()) if len(resolved) else None}
                methods[m]={"all":stats(sel),
                            "by_year":{str(y):stats(g) for y,g in sel.groupby("season")},
                            "by_pos":{p:stats(g) for p,g in sel.groupby("position")}}
            for m,sel in chosen.items():
                pair=sel.merge(chosen["adp_order"][group+["player_id",target,"season_ppr"]],on=group,suffixes=("","_adp"),validate="one_to_one")
                common=pair[pair[target].notna()&pair[target+"_adp"].notna()]
                methods[m]["vs_adp"]={"changed":int(pair.player_id.ne(pair.player_id_adp).sum()),
                  "common_resolved":len(common),"mean_point_delta":float((common.season_ppr-common.season_ppr_adp).mean()),
                  "event_gains":int((common[target]>common[target+"_adp"]).sum()),
                  "event_losses":int((common[target]<common[target+"_adp"]).sum())}
            assert len({x["all"]["slots"] for x in methods.values()})==1
            results[target][str(width)]={"eligible_candidates":len(t),"models":methods}
    return coverage,results,pd.concat(selections,ignore_index=True)

def audit_export(s):
    """Historical post-season decision audit (NOT a pre-draft feature export)."""
    a=s[s.target.eq("draft_value")&s.bucket_width.eq(24)]
    keys=["season","position","price_bucket"]
    cols=keys+["player_id","name","adp","position_rank","finish","season_ppr","draft_value"]
    left=a[a.model.eq("adp_order")][cols]
    right=a[a.model.eq("role")][cols]
    result=left.merge(right,on=keys,validate="one_to_one",suffixes=("_adp","_role"))
    result["points_delta"]=result.season_ppr_role-result.season_ppr_adp
    assert len(result)==129 and result.player_id_adp.ne(result.player_id_role).sum()==86
    return result.sort_values(keys).reset_index(drop=True)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--source",default=".")
    parser.add_argument("--output",default="fi_draft_upside")
    args=parser.parse_args();out=Path(args.output);out.mkdir(parents=True,exist_ok=True)
    d,h,receipts=load_inputs(Path(args.source));f=features(d,h);g=grade(d,h)
    for y in EVAL:
        # Mutate the target season of the historical source, then recreate that year's features.
        z=h.copy();z.loc[z.season.eq(y),["total","opp_rate","spike30","spike40","p90"]]=99999
        original=f[f.season.eq(y)].reset_index(drop=True)
        pd.testing.assert_frame_equal(original,features(d[d.season.eq(y)],z))
    p=predict(f,g)
    coverage,results,s=evaluate(p,g)
    manifest={"experiment":"FI-DRAFT-010","status":"DEVELOPMENT_NO_PROMOTION",
       "sources":{"baseline_run":49807230055,"expanded_run":49856068945,"source_sha256":receipts},
       "draft_rows":len(d),"evaluation_years":list(EVAL),"source_rows_by_year":{str(y):int(n) for y,n in d.groupby("season").size().items()},
       "scoring_window":"regular season weeks 1–17; no 0 imputation",
       "event_definitions":{"draft_value":"ADP pos rank outside top 12 RB/WR or top 6 QB/TE; finish in that tier and improve >=6/3 ranks",
          "repeat30":"at least two recorded games >=30 PPR in weeks 1–17","games40":"diagnostic, not separately fitted"},
       "outcome_invariance":"PASS","coverage":coverage,"results":results}
    (out/"summary.json").write_text(json.dumps(manifest,indent=2,allow_nan=False)+"\n")
    p.merge(g,on=KEY,validate="many_to_one").to_csv(out/"player_predictions.csv",index=False,float_format="%.8f")
    s.to_csv(out/"price_matched_choices.csv",index=False,float_format="%.8f")
    audit_export(s).to_csv(out/"draft-audit-2020-25.csv",index=False,float_format="%.4f")
    print(json.dumps({"coverage":coverage,"primary":{t:{m:x["all"]|x["vs_adp"] for m,x in v["24"]["models"].items()} for t,v in results.items()}},indent=2),flush=True)
if __name__=="__main__": main()
