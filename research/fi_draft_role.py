"""FI-DRAFT-004: date-qualified trade and NFL draft capital signals.

Explicitly partial role proxy: prior last recorded team + documented offseason
trades, NOT a complete current roster. No ADP team labels or future team stats.
"""
import json
import hashlib
from pathlib import Path
import numpy as np
import pandas as pd
import fi_draft_baseline as base
import fi_draft_features as feat
import fi_draft_expanded as exp

OLD=Path("fi_draft_research")
EXP=Path("fi_draft_expanded")
OUT=Path("fi_draft_role")
TEAMS=set("ARI ATL BAL BUF CAR CHI CIN CLE DAL DEN DET GB HOU IND JAX KC LA LAC LV MIA MIN NE NO NYG NYJ PHI PIT SEA SF TB TEN WAS".split())
ALIAS={"GNB":"GB","KAN":"KC","NWE":"NE","NOR":"NO","SFO":"SF","TAM":"TB","SD":"LAC","SDG":"LAC","STL":"LA","LAR":"LA","OAK":"LV","JAC":"JAX","WSH":"WAS","WFT":"WAS","LVR":"LV","RAI":"LV","RAM":"LA","SDC":"LAC","CLT":"IND","HTX":"HOU","OTI":"TEN"}
ROLE=["peer_departed_share","peer_arrived_share","draft_competition","own_trade"]
ROOKIE=["market","log_pick","is_qb","is_rb","is_wr","is_te"]
MODELS=["market","blend","ridge_history","role_trades","role_draft","role_all","rookie_capital","combined"]

def team(x):
    if not isinstance(x,str):return None
    x=x.strip().upper(); x=ALIAS.get(x,x)
    return x if x in TEAMS else None

def verify():
    a=feat.verify_inputs(OLD)
    s=json.loads((EXP/"summary.json").read_text())
    saved=json.loads(Path("data/fi_draft_research/expanded-run-49856068945-2.json").read_text())
    if s!=saved or s["experiment"]!="FI-DRAFT-003" or not s["recent_cohort_equal"]:raise ValueError("Unexpected expanded archive")
    for name,r in s["new_receipts"].items():
        if hashlib.sha256((EXP/"raw_older"/name).read_bytes()).hexdigest()!=r["sha256"]:raise ValueError(f"Bad digest {name}")
    return s

def prior_teams(raw,y):
    z=exp.weekly_rows(raw,y)
    tcol=next((c for c in ("team","recent_team") if c in z),None)
    if not tcol or "position" not in z:raise ValueError("Missing prior team/position")
    z=z[z.position.isin(feat.POS)].copy()
    z["team"]=z[tcol].map(team)
    if z.team.isna().any():raise ValueError("Unrecognized prior team")
    z["opp"]=z.attempts+z.carries+z.targets
    last=z.sort_values("week").groupby("player_id").tail(1)[["player_id","team","position"]].rename(columns={"player_id":"pid"})
    own=z.groupby(["player_id","team","position"]).opp.sum().reset_index().rename(columns={"player_id":"pid","opp":"team_opp"})
    last=last.merge(own,on=["pid","team","position"],how="left",validate="one_to_one")
    all_opp=z.groupby("player_id").opp.sum()
    last["all_opp"]=last.pid.map(all_opp)
    totals=z.groupby(["team","position"]).opp.sum().to_dict()
    return last,totals

def trade_map(raw,master):
    assert {"trade_date","gave","received","pfr_id","pick_season","pick_round","pick_number"}.issubset(raw)
    ids=master[["pfr_id","gsis_id"]].dropna().drop_duplicates()
    ids=ids[~ids.duplicated("pfr_id",False)&~ids.duplicated("gsis_id",False)]
    linked=raw.pfr_id.notna()
    pick_rows=raw[["pick_season","pick_round","pick_number"]].notna().any(axis=1)
    # A draft-pick row can carry the ID of the player eventually selected.
    # Never treat that ID as evidence of an offseason player trade.
    x=raw[linked&~pick_rows][["trade_date","gave","received","pfr_id"]].drop_duplicates().copy()
    dates=x.trade_date.astype(str)
    parsed=pd.to_datetime(dates.where(dates.str.fullmatch(r"\d{4}-\d{2}-\d{2}")),format="%Y-%m-%d",errors="coerce")
    parsed=parsed.fillna(pd.to_datetime(dates.where(dates.str.fullmatch(r"\d{8}")),format="%Y%m%d",errors="coerce"))
    x["date"]=parsed
    x["gave"]=x.gave.map(team);x["received"]=x.received.map(team)
    x=x.merge(ids,on="pfr_id",how="left",validate="many_to_one").rename(columns={"gsis_id":"pid"})
    x["usable"]=x.date.notna()&x.gave.notna()&x.received.notna()&x.pid.notna()&x.gave.ne(x.received)
    return x,dict(player_trade_rows=len(x),player_linked_pick_rows_excluded=int((linked&pick_rows).sum()),valid_dates=int(x.date.notna().sum()),mapped_usable=int(x.usable.sum()))

def draft_data(raw):
    required=["season","round","pick","team","gsis_id","position"]
    if not set(required).issubset(raw):raise ValueError("Missing draft schema")
    z=raw[required].copy()
    z=z[z.season.between(2016,2025)&z.position.isin(feat.POS)&z.pick.between(1,300)&z["round"].between(1,7)]
    z=z.drop_duplicates()
    raw_teams=z.team.copy()
    z["team"]=z.team.map(team)
    invalid=z.team.isna()
    conflict=z.duplicated(["season","pick"],False)
    diag=dict(skill_pick_rows=len(z),unknown_team_rows=int(invalid.sum()),
              unknown_team_codes=sorted(raw_teams[invalid].dropna().unique().tolist()),
              ambiguous_pick_rows=int(conflict.sum()))
    print("DRAFT_PICK_AUDIT",json.dumps(diag),flush=True)
    if int((invalid|conflict).sum())>0.1*len(z):raise ValueError("Excess draft ambiguity")
    z=z[~invalid&~conflict].copy()
    if z.groupby("season").size().min()<30 or z.season.nunique()!=10:raise ValueError("Insufficient draft-year coverage")
    z["weight"]=1/np.sqrt(z.pick)
    z=z.rename(columns={"gsis_id":"pid"})
    return z,diag

def role_context(history,totals,events,picks,start,end):
    # Strictly before the first date of the fantasy ADP sample. Regular season
    # previous-year end is a conservative lower event bound.
    window=events[events.date.gt(end)&events.date.lt(start)].copy()
    clean=window[window.usable]
    known={};blocked=set()
    for pid,g in clean.groupby("pid"):
        h=history[history.pid.eq(pid)]
        if len(h)!=1:continue
        origin=h.team.iloc[0];dest=origin
        if g.date.duplicated().any():blocked.add(pid);continue
        for r in g.sort_values("date").itertuples():
            if r.gave!=dest:blocked.add(pid);break
            dest=r.received
        if pid not in blocked and dest!=origin:known[pid]=dest
    # All departure/addition estimates refer to prior-season stats and dated
    # net trade destinations. A nontrade free-agent move may be missed.
    departures={};arrivals={}
    for r in history.itertuples():
        if r.pid not in known:continue
        k=(r.team,r.position);j=(known[r.pid],r.position)
        departures[k]=departures.get(k,0)+r.team_opp
        arrivals[j]=arrivals.get(j,0)+r.all_opp
    competition=picks.groupby(["team","position"]).weight.sum().to_dict()
    rows=[]
    for r in history.itertuples():
        if r.pid in blocked:continue
        anchor=known.get(r.pid,r.team);k=(anchor,r.position);den=totals.get(k,0)
        if den<=0:continue
        traded=r.pid in known
        de=departures.get(k,0)
        ar=max(0,arrivals.get(k,0)-(r.all_opp if traded else 0))
        rows.append(dict(pid=r.pid,prior_position=r.position,prior_team=r.team,team_proxy=anchor,
            own_trade=float(traded),peer_departed_share=de/den,peer_arrived_share=ar/den,
            draft_competition=competition.get(k,0.)))
    f=pd.DataFrame(rows)
    return f,dict(dated_player_trade_rows=len(window),mapped_dated_trade_rows=len(clean),
                  consistent_net_moves=len(known),blocked_chains=len(blocked),
                  prior_player_context=len(f),draft_pick_rows=len(picks))

def build(z,summary,trades,picks,schedule):
    frames=[];audit=[]
    for y in range(2016,2026):
        a=next(v for v in summary["coverage"] if v["season"]==y)
        start=pd.Timestamp(a["start_date"])
        # All included NFL drafts had concluded by May 1 of their year.
        # Use June 1 as conservative event availability gate, not publication timestamp.
        if start<=pd.Timestamp(f"{y}-06-01"):raise ValueError("ADP precedes draft gate")
        previous=schedule[schedule.season.eq(y-1)&schedule.game_type.eq("REG")]
        end=pd.to_datetime(previous.gameday).max()
        if pd.isna(end) or end>=start:raise ValueError("Invalid prior calendar")
        path=(OLD if y-1>=2021 else EXP/"raw_older")/f"weekly_{y-1}.csv"
        hist,totals=prior_teams(pd.read_csv(path,low_memory=False),y-1)
        d=picks[picks.season.eq(y)]
        ctx,diag=role_context(hist,totals,trades,d,start,end)
        g=z[z.season.eq(y)].copy()
        g=g.merge(ctx,on="pid",how="left",validate="many_to_one")
        same=g.position.eq(g.prior_position)&g.previous_points.notna()
        g.loc[~same,ROLE]=np.nan
        # NFL draft-day pick data only. Exclude career outcomes and ambiguous IDs.
        rookie=d[d.pid.notna()&~d.pid.duplicated(False)][["pid","position","pick"]].rename(columns={"position":"draft_position","pick":"nfl_pick"})
        g=g.merge(rookie,on="pid",how="left",validate="many_to_one")
        g["confirmed_drafted_rookie"]=g.nfl_pick.notna()&g.position.eq(g.draft_position)&g.previous_points.isna()
        g["log_pick"]=np.log(g.nfl_pick.where(g.confirmed_drafted_rookie))
        for p in feat.POS:g["is_"+p.lower()]=g.position.eq(p).astype(float)
        g["context_available"]=g[ROLE].notna().all(axis=1)
        g["trade_exposed"]=g.context_available&(g[["own_trade","peer_departed_share","peer_arrived_share"]].fillna(0).abs().sum(axis=1)>0)
        diag.update(season=y,cutoff=str(start.date()),previous_season_end=str(end.date()),
                    adp_rows=len(g),context_rows=int(g.context_available.sum()),
                    own_trade_adp=int(g.own_trade.eq(1).sum()),trade_exposed_adp=int(g.trade_exposed.sum()),
                    drafted_rookies=int(g.confirmed_drafted_rookie.sum()),
                    drafted_rookie_scored=int((g.confirmed_drafted_rookie&g.actual.notna()).sum()))
        audit.append(diag);frames.append(g)
        print("ROLE_COVERAGE",json.dumps(diag),flush=True)
    return pd.concat(frames,ignore_index=True),audit

def predict(z,y):
    # Existing history-only model reproduced; new additions are fitted on earlier years.
    train=z[z.season.lt(y)&z.actual.notna()].copy()
    pred=feat.forecast(z,y)
    train["market"]=feat.loo_market(train)
    for m,add in [("role_trades",ROLE[:2]+ROLE[3:]),("role_draft",ROLE[2:3]),("role_all",ROLE)]:
        pred[m]=pred.ridge_history
        for p in feat.POS:
            a=train[train.position.eq(p)&train.previous_points.notna()&train.context_available]
            b=pred[pred.position.eq(p)&pred.context_available]
            if len(a)>=8 and len(b):pred.loc[b.index,m]=feat.fit_project(a,b,feat.BASE+add)
    pred["rookie_capital"]=pred.ridge_history
    a=train[train.confirmed_drafted_rookie];b=pred[pred.confirmed_drafted_rookie]
    if len(a)>=15 and len(b):pred.loc[b.index,"rookie_capital"]=feat.fit_project(a,b,ROOKIE)
    pred["combined"]=np.where(pred.confirmed_drafted_rookie,pred.rookie_capital,pred.role_all)
    return pred

def metrics(pred):
    out=[]
    for span,g in [("all_2018_25",pred),("early_2018_22",pred[pred.season.le(2022)]),("recent_2023_25",pred[pred.season.ge(2023)]),*[(str(y),q) for y,q in pred.groupby("season")]]:
        for cohort,mask in [("all_recorded",g.actual.notna()),("prior_role",g.context_available&g.actual.notna()),
             ("trade_exposed",g.trade_exposed&g.actual.notna()),("own_trade",g.own_trade.eq(1)&g.actual.notna()),
             ("drafted_rookie",g.confirmed_drafted_rookie&g.actual.notna())]:
            h=g[mask]
            if h.empty:continue
            for m in MODELS:
                e=h[m]-h.actual
                out.append(dict(span=span,cohort=cohort,model=m,n=len(h),mae=float(e.abs().mean()),
                                rmse=float(np.sqrt((e**2).mean())),bias=float(e.mean())))
    return out

def targets(pred):
    out=[]
    for y,g in pred.groupby("season"):
        # Same candidate population and market reference for every model;
        # picks are selected without looking at outcome availability.
        pool=g[g.pid.notna()&(g.previous_points.notna()|g.confirmed_drafted_rookie)].copy()
        for m in MODELS[1:]:
            h=pool.assign(surplus=pool[m]-pool.market).sort_values(["surplus","adp","pid"],ascending=[False,True,True]).head(10)
            realized=h.actual-h.market
            out.append(dict(season=y,model=m,n=len(h),resolved=int(realized.notna().sum()),positive=int(realized.gt(0).sum()),
                            mean_realized=float(realized.mean()),mean_adp=float(h.adp.mean())))
    return out

def main():
    OUT.mkdir(exist_ok=True);summary=verify()
    s=pd.read_csv(OLD/"schedule.csv",low_memory=False)
    master=pd.read_csv(OLD/"master.csv",low_memory=False)
    receipts={}
    for name,relative in [("trades.csv","trades/trades.csv"),("draft_picks.csv","draft_picks/draft_picks.csv")]:
        receipts[name]=base.download(base.URL+relative,OUT/name)
    trades,trade_diag=trade_map(pd.read_csv(OUT/"trades.csv",low_memory=False),master)
    if trade_diag["mapped_usable"]<100:raise ValueError("Unusable trade crosswalk")
    picks,draft_diag=draft_data(pd.read_csv(OUT/"draft_picks.csv",low_memory=False))
    z,audit=build(pd.read_csv(EXP/"expanded_join.csv",low_memory=False),summary,trades,picks,s)
    pred=pd.concat([predict(z,y) for y in range(2018,2026)],ignore_index=True)
    prior=pred[pred.actual.notna()&pred.season.ge(2023)]
    for m in ("market","blend","ridge_history"):
        old=next(r for r in summary["expanded_training_recent"] if r["season"]=="ALL" and r["position"]=="ALL" and r["model"]==m)
        if len(prior)!=old["n"] or not np.isclose((prior[m]-prior.actual).abs().mean(),old["mae"],atol=1e-8):raise ValueError("Baseline changed")
    for y in range(2018,2026):
        mod=z.copy();mod.loc[mod.season.eq(y),"actual"]=9999.
        new=predict(mod,y).reset_index(drop=True);ref=pred[pred.season.eq(y)].reset_index(drop=True)
        if not np.allclose(new[MODELS],ref[MODELS]):raise ValueError("Current outcomes influence predictors")
    result=base.clean(dict(experiment="FI-DRAFT-004",status="EXPLORATORY_DEVELOPMENT_REPLAY",
        source_run=49856068945,source_artifact=17027615967,receipts=receipts,trade_source=trade_diag,draft_source=draft_diag,coverage=audit,
        baseline_replicated=True,outcome_invariance_passed=True,metrics=metrics(pred),targets=targets(pred),
        limits=["Historical trade event dates and NFL draft-day records; retrospective revised source, no actual publication timestamp.",
          "Trade rows with any pick-year/round/number fields excluded (pick rights are not player movements).",
          "Trade dates strictly after prior regular season and before ADP window starts; June 1 conservative draft-data gate.",
          "Role context prior last recorded team plus consistent dated net trade chain is a proxy, not actual preseason roster; free agency and cuts not captured.",
          "Departed and incoming opportunity based on prior-year recorded position, not guaranteed available workload. NFL draft competition is draft-day team only.",
          "Draft records with unrecognized teams or conflicting year/pick keys excluded; rookie/competition coverage may be incomplete.",
          "Rookies confirmed by same-year draft ID and position; undrafted/no-history candidates use market, no college or depth chart features.",
          "Reused 2018–25 development years, shared historical market baseline, no prospective ESPN draft comparison or statistical superiority claims.",
          "Missing final outcomes remain unknown; all errors conditional on recorded points."]))
    (OUT/"summary.json").write_text(json.dumps(result,indent=2,allow_nan=False))
    pred.to_csv(OUT/"predictions.csv",index=False)
    print("ROLE_RESULT",json.dumps([r for r in result["metrics"] if r["span"]=="all_2018_25"]),flush=True)

if __name__=="__main__":main()
