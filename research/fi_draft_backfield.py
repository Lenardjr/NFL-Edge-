"""FI-DRAFT-011: backfield context based only on prior season and dated trades/draft.
Archived ADP team labels are contaminated by future team changes and quarantined.
Timestamped depth-chart and board-label audits are separate from model fitting.
"""
from pathlib import Path
import json
import numpy as np
import pandas as pd
import fi_draft_decisions as d
import fi_draft_misvaluation as m
import fi_draft_participation as p
import fi_season_availability as a
from fi_draft_baseline import clean,download,URL

OUT=Path("fi_draft_backfield")
GROUPS={**p.GROUPS,
 "safe_room":["team_rb_opp","team_points_per_game","own_prior_room_share",
              "trade_departed_share","trade_incoming_opp","drafted_peer_top100"]}
MODELS={**p.MODELS,
 "market_safe_room_analog":("market","safe_room"),
 "full_safe_room_analog":("market","recent","role","history","participation","age","safe_room")}

def adp_board(z,y):
    source=(m.OLD if y>=2022 else m.EXP/"raw_older")/f"adp_{y}.json"
    raw=json.loads(source.read_text())
    b=pd.DataFrame(raw["players"])
    b=b[b.position.eq("RB")][["player_id","team","adp"]].copy()
    b["board_team"]=b.team.map(a.team)
    out=z[z.season.eq(y)&z.position.eq("RB")][["player_id","pid","name","adp"]].merge(
        b[["player_id","board_team","adp"]],on="player_id",validate="one_to_one",suffixes=("","_source"))
    assert np.allclose(out.adp,out.adp_source) and len(out)==len(b)
    return out,pd.Timestamp(raw["meta"]["end_date"])

def source_for_rooms(z):
    histmanifest=json.loads((m.OLD/"summary.json").read_text())
    xmanifest=json.loads((m.EXP/"summary.json").read_text())
    rolemanifest=json.loads((d.ROLE/"summary.json").read_text())
    for f in ["master.csv","schedule.csv"]:p.verify_digest(m.OLD/f,histmanifest["receipts"][f])
    for f in ["trades.csv","draft_picks.csv"]:p.verify_digest(d.ROLE/f,rolemanifest["receipts"][f])
    master=pd.read_csv(m.OLD/"master.csv",low_memory=False)
    cross=master[["pfr_id","gsis_id"]].dropna().drop_duplicates()
    cross=cross[~cross.duplicated("pfr_id",False)&~cross.duplicated("gsis_id",False)]
    trades=pd.read_csv(d.ROLE/"trades.csv",low_memory=False)
    pick_rows=trades[["pick_season","pick_round","pick_number"]].notna().any(axis=1)
    trades=trades[trades.pfr_id.notna()&~pick_rows].merge(cross,on="pfr_id",how="inner",validate="many_to_one")
    dates=trades.trade_date.astype(str)
    parsed=pd.to_datetime(dates.where(dates.str.fullmatch(r"\d{4}-\d{2}-\d{2}")),format="%Y-%m-%d",errors="coerce")
    trades["trade_date"]=parsed.fillna(pd.to_datetime(dates.where(dates.str.fullmatch(r"\d{8}")),format="%Y%m%d",errors="coerce"))
    trades["gave"]=trades.gave.map(a.team);trades["received"]=trades.received.map(a.team)
    draft=pd.read_csv(d.ROLE/"draft_picks.csv",low_memory=False)
    draft["team"]=draft.team.map(a.team)
    schedule=pd.read_csv(m.OLD/"schedule.csv",low_memory=False)
    return trades,draft,schedule,histmanifest,xmanifest

def historical_room(y,histmanifest,xmanifest):
    prior=y-1;file=f"weekly_{prior}.csv";path=(m.OLD if prior>=2021 else m.EXP/"raw_older")/file
    p.verify_digest(path,(histmanifest["receipts"] if prior>=2021 else xmanifest["new_receipts"])[file])
    cols=["player_id","season","season_type","week","team","position","attempts","carries","targets"]
    a1=pd.read_csv(path,usecols=cols,low_memory=False)
    assert set(a1.season.dropna().unique())=={prior}
    q=a1[a1.season_type.eq("REG")&a1.week.between(1,17 if prior<=2020 else 18)&a1.position.isin(["RB","FB"])&a1.player_id.notna()].copy()
    for c in ["attempts","carries","targets"]:
        q[c]=pd.to_numeric(q[c],errors="coerce")
        assert np.isfinite(q[c]).all() and q[c].ge(0).all()
    q["team"]=q.team.map(a.team)
    assert q.team.notna().all()
    q["opp"]=(q.attempts+q.carries+q.targets)*(17/16 if prior<=2020 else 1.)
    out=q.groupby(["team","player_id"],as_index=False).opp.sum().rename(columns={"player_id":"pid"})
    last=q.sort_values("week").drop_duplicates("player_id",keep="last").set_index("player_id").team
    out["last_prior_team"]=out.pid.map(last)
    assert out.team.nunique()==32
    return out

def audit_board_tags(z):
    # Target-year outcomes are used ONLY for this provenance diagnostic, never features.
    rows=[];summary=[]
    for y in range(2018,2026):
        board,cut=adp_board(z,y)
        source=(m.OLD if y>=2021 else m.EXP/"raw_older")/f"weekly_{y}.csv"
        w=pd.read_csv(source,usecols=["player_id","season_type","week","team"],low_memory=False)
        w=w[w.season_type.eq("REG")].sort_values("week").drop_duplicates("player_id")
        w["first_observed_team"]=w.team.map(a.team)
        b=board.merge(w[["player_id","first_observed_team"]],left_on="pid",right_on="player_id",how="left",suffixes=("","_weekly"))
        both=b.board_team.notna()&b.first_observed_team.notna()
        b["mismatch"]=both&b.board_team.ne(b.first_observed_team)
        b["season"]=y
        rows.append(b)
        summary.append(dict(season=y,cutoff=str(cut.date()),players=len(b),comparable=int(both.sum()),mismatches=int(b.mismatch.sum())))
    out=pd.concat(rows,ignore_index=True)
    case=out[out.season.eq(2025)&out.name.str.contains("Travis Etienne")].iloc[0]
    assert case.board_team=="NO" and case.first_observed_team=="JAX"
    return out,summary

def build_rooms(z):
    trades,draft,schedule,orig,expanded=source_for_rooms(z)
    features=[];team_rows=[];player_rows=[];coverage=[]
    for y in range(2018,2026):
        # Date is metadata only. Do not read provider team or bye fields in feature construction.
        path=(m.OLD if y>=2022 else m.EXP/"raw_older")/f"adp_{y}.json"
        cut=pd.Timestamp(json.loads(path.read_text())["meta"]["start_date"])
        prior_end=pd.to_datetime(schedule.loc[schedule.season.eq(y-1)&schedule.game_type.eq("REG"),"gameday"]).max()
        assert prior_end<cut and cut>pd.Timestamp(f"{y}-06-01")
        t=trades[trades.trade_date.gt(prior_end)&trades.trade_date.lt(cut)&trades.gave.notna()&trades.received.notna()&trades.gave.ne(trades.received)].drop_duplicates(["gsis_id","trade_date","gave","received"]).sort_values(["trade_date","trade_id"])
        # Chain each player's known trades starting from their observed previous team.
        chains={pid:list(zip(g.gave,g.received)) for pid,g in t.groupby("gsis_id") if not g.trade_date.duplicated().any()}
        ambiguous=set(t.gsis_id)-set(chains)
        def destination(pid,team):
            if pid in ambiguous:return None
            current=team
            for gave,received in chains.get(pid,[]):
                if current!=gave:return None
                current=received
            return current
        rooms=historical_room(y,orig,expanded)
        rooms["trade_only_destination"]=[destination(r.pid,r.team) if r.team==r.last_prior_team else None for r in rooms.itertuples()]
        rooms["confirmed_departure"]=rooms.trade_only_destination.notna()&rooms.trade_only_destination.ne(rooms.team)
        game=schedule[schedule.season.eq(y-1)&schedule.game_type.eq("REG")]
        g=pd.concat([game[["home_team","home_score"]].set_axis(["team","points"],axis=1),
                     game[["away_team","away_score"]].set_axis(["team","points"],axis=1)])
        g["team"]=g.team.map(a.team);scoring=g.groupby("team").points.mean()
        assert len(scoring)==32 and np.isfinite(scoring).all()
        rdraft=draft[draft.season.eq(y)&draft.position.eq("RB")&draft.pick.le(100)&draft.team.notna()]
        assert len(draft[draft.season.eq(y)])>=200
        for team,h in rooms.groupby("team"):
            total=h.opp.sum()
            confirmed=h.loc[h.confirmed_departure,"opp"].sum()
            incoming=rooms.loc[rooms.confirmed_departure&rooms.trade_only_destination.eq(team),"opp"].sum()
            team_rows.append(dict(season=y,team=team,cutoff=str(cut.date()),total=total,
                confirmed_trade_departure=confirmed,unresolved_or_not_trade_departed=total-confirmed,
                trade_incoming_opp=incoming,points_per_game=scoring[team]))
        assert np.isclose(sum(r["confirmed_trade_departure"] for r in team_rows if r["season"]==y),
                          sum(r["trade_incoming_opp"] for r in team_rows if r["season"]==y))
        for r in rooms.itertuples():
            player_rows.append(dict(season=y,prior_team=r.team,pid=r.pid,prior_opp=r.opp,
                trade_only_destination=r.trade_only_destination,confirmed_departure=r.confirmed_departure))
        board=z[z.season.eq(y)&z.position.eq("RB")]
        for x in board.itertuples():
            # Prior team is from the verified role archive (prior-year weekly rows).
            old=a.team(x.prior_team)
            team=destination(x.pid,old) if old is not None else None
            info=dict(season=y,player_id=x.player_id,trade_only_room_proxy=team,usable_room=team is not None)
            if team is None:
                for f in GROUPS["safe_room"]:info[f]=np.nan
                features.append(info);continue
            h=rooms[rooms.team.eq(team)];total=h.opp.sum()
            assert total>0
            own=h.loc[h.pid.eq(x.pid),"opp"].sum()
            confirmed=h.loc[h.confirmed_departure&h.pid.ne(x.pid),"opp"].sum()
            incoming=rooms.loc[rooms.confirmed_departure&rooms.trade_only_destination.eq(team)&rooms.pid.ne(x.pid),"opp"].sum()
            peers=rdraft[rdraft.team.eq(team)&rdraft.gsis_id.ne(x.pid)]
            info.update(team_rb_opp=total,team_points_per_game=scoring[team],own_prior_room_share=own/total,
                trade_departed_share=confirmed/total,trade_incoming_opp=incoming,drafted_peer_top100=len(peers))
            features.append(info)
        coverage.append(dict(season=y,players=len(board),dated_cutoff=str(cut.date()),trade_events=len(t),
            room_volume=float(rooms.opp.sum()),confirmed_trade_departure_volume=float(rooms.loc[rooms.confirmed_departure,"opp"].sum()),
            room_usable=sum(r["usable_room"] for r in features if r["season"]==y)))
    return pd.DataFrame(features),pd.DataFrame(team_rows),pd.DataFrame(player_rows),coverage

def audit_depth():
    """New raw audit only. Do not feed depth charts to historical modeling."""
    raw_dir=OUT/"depth_raw";raw_dir.mkdir(parents=True,exist_ok=True)
    audit=[];rows=[]
    for year,cut in [(2024,None),(2025,"2025-09-01T23:59:59Z"),(2026,"2026-08-29T23:59:59Z")]:
        file=raw_dir/f"depth_charts_{year}.csv.gz";rec={"season":year,"cutoff":cut}
        try:
            receipt=download(URL+f"depth_charts/depth_charts_{year}.csv.gz",file)
            receipt.pop("resolved_url",None);rec["receipt"]=receipt
            v=pd.read_csv(file,low_memory=False)
            rec.update(rows=len(v),columns=list(v.columns))
            if "dt" not in v.columns or cut is None:
                rec["status"]="NO_QUALIFIED_TIMESTAMP"
                if "week" in v:rec["week_min"]=v.week.min();rec["week_max"]=v.week.max()
                audit.append(rec);continue
            required={"dt","team","gsis_id","player_name","pos_abb","pos_rank"}
            if not required.issubset(v.columns):raise ValueError("Unexpected timestamped depth chart schema")
            v["parsed"]=pd.to_datetime(v.dt,utc=True,errors="coerce")
            before=v[v.parsed.notna()&v.parsed.le(pd.Timestamp(cut))].copy()
            latest=before.groupby("team").parsed.transform("max")
            snap=before[before.parsed.eq(latest)&before.pos_abb.astype(str).str.upper().eq("RB")].copy()
            snap["pos_rank"]=pd.to_numeric(snap.pos_rank,errors="coerce")
            snap=snap[snap.pos_rank.notna()]
            rec.update(status="TIMESTAMP_QUALIFIED_AUDIT_ONLY" if len(snap) else "NO_PRE_CUTOFF_RB_ROWS",
                rows_before_cutoff=len(before),rb_snapshot_rows=len(snap),teams=int(snap.team.nunique()),
                earliest_selected=str(snap.parsed.min()),latest_selected=str(snap.parsed.max()))
            # Descriptive case evidence only, never a model input or an evaluation.
            case=snap[snap.team.map(a.team).isin(["CAR","CIN"])]
            rec["car_cin_rb_depth"]=clean(case[["dt","team","player_name","pos_rank"]].sort_values(["team","pos_rank"]).to_dict("records"))
            snap["season"]=year
            rows.append(snap[["season","dt","team","gsis_id","player_name","pos_abb","pos_rank"]])
        except Exception as ex:
            rec.update(status="BLOCKED_OR_UNEXPECTED",error=type(ex).__name__,detail=str(ex)[:200])
        audit.append(rec)
    if rows:pd.concat(rows,ignore_index=True).to_csv(OUT/"dated_depth_snapshots.csv",index=False)
    return audit

def main():
    z=d.verified_inputs();hist=m.read_weekly();b=m.assemble(z,hist)
    participation,weekly,age=p.source_evidence(z)
    j=p.add_profiles(b,hist,participation,age)
    f,teams,players,coverage=build_rooms(z)
    assert not f.duplicated(["season","player_id"]).any()
    # Grading outcomes cannot influence team/role construction.
    f2,_,_,_=build_rooms(z.assign(actual=99999.,team_proxy="INVALID"))
    pd.testing.assert_frame_equal(f,f2)
    j=j.merge(f,on=["season","player_id"],how="left",validate="one_to_one")
    # Same cohorts/selection machinery; valid missing features not imputed to zero.
    m.GROUPS=GROUPS;m.MODELS=MODELS
    preds,cov=m.predict(j)
    summary,watch=m.summarize(preds,cov)
    e=j[j.season.isin(m.EVAL)&j.adp.between(m.ADP_MIN,m.ADP_MAX)&j.recent_points.notna()].copy()
    audit,board_coverage=audit_board_tags(z)
    summary["experiment"]="FI-DRAFT-011";summary["room_coverage"]=clean(coverage)
    summary["board_team_status"]="QUARANTINED_FUTURE_TEAM_LABEL"
    summary["board_team_diagnostic"]=clean(board_coverage)
    summary["candidate_room_coverage"]=clean(dict(eligible=len(e),usable=int(e.usable_room.sum()),rebound_flags=int(e.rebound_flag.sum()),
        usable_rebound=int((e.rebound_flag&e.usable_room).sum())))
    summary["limits"]+=["ADP team and bye fields NOT used as time-qualified features. 2025 archived board lists Travis Etienne NO, but his first observed 2025 team is JAX; New Orleans announced signing March 11, 2026. Board team audit uses target-year data only for diagnostics.",
        "Trade-only proxy is not verified current roster: undetected FA moves, cuts, and depth changes may exist. Absence of dated trade evidence is NOT evidence of retention.",
        "Trades must precede the first ADP sample date, draft pick rows excluded, contradictory chains unresolved. Prior RB/FB opportunity volume is conserved. Incoming/outgoing known trade volume is not a guaranteed open role. Drafted RB peers are a competition proxy. Prior team points include defense/special teams.",
        "Timestamp-qualified depth snapshots collected separately; no target-season depth or board-label data used in models. 2026 case excluded from model.",
        "No model selected or released."]
    OUT.mkdir(exist_ok=True)
    audit.to_csv(OUT/"quarantined_board_tag_audit.csv",index=False)
    j.to_csv(OUT/"player_context.csv",index=False);teams.to_csv(OUT/"team_room_ledger.csv",index=False);players.to_csv(OUT/"player_room_ledger.csv",index=False)
    preds.to_csv(OUT/"predictions.csv",index=False);watch.to_csv(OUT/"watchlists.csv",index=False)
    import os
    if os.environ.get("FI_DEPTH_AUDIT")=="1":summary["depth_audit"]=clean(audit_depth())
    else:summary["depth_audit"]="NOT_RUN_LOCAL"
    (OUT/"summary.json").write_text(json.dumps(summary,indent=2,allow_nan=False)+"\n")
    print("BACKFIELD_SOURCE_OUTCOME_INVARIANCE_PASS",flush=True)
    print("BACKFIELD_RESULTS",json.dumps(summary),flush=True)
if __name__=="__main__":main()
