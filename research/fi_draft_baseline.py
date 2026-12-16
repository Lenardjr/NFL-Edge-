"""FI-DRAFT-001: dated mock-draft market baseline; no target-season features.

This is an exploratory retrospective replay, not a frozen historical forecast.
Source: Fantasy Football Calculator (https://fantasyfootballcalculator.com).
Use its documented public ADP API, once per completed season per run.
"""
import hashlib
import json
import re
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen
import numpy as np
import pandas as pd

ROOT=Path("fi_draft_research")
URL="https://github.com/nflverse/nflverse-data/releases/download/"
SEASONS=range(2022,2026)
POS=("QB","RB","WR","TE")
# Fixed before inspecting any outcomes; no tuning on evaluation seasons.
HISTORY_WEIGHT=.25
BANDWIDTH=5.

def download(url,path):
    start=datetime.now(timezone.utc)
    with urlopen(Request(url,headers={"User-Agent":"NFL-Edge-FI-research/1.0","Accept":"*/*"}),timeout=90) as r:
        raw=r.read(80_000_001);resolved=r.geturl()
    if len(raw)>80_000_000:raise ValueError("Source response too large")
    path.write_bytes(raw)
    return dict(url=url,resolved_url=resolved,started_at=start.isoformat(),
                received_at=datetime.now(timezone.utc).isoformat(),sha256=hashlib.sha256(raw).hexdigest(),bytes=len(raw))

def norm(name):
    if not isinstance(name,str):return ""
    x=unicodedata.normalize("NFKD",name).encode("ascii","ignore").decode().lower()
    x=re.sub(r"\b(?:jr|sr|ii|iii|iv)\.?$","",x.strip()).strip()
    return re.sub("[^a-z0-9]","",x)

def identity(master):
    names=[c for c in ("football_name","full_name","display_name") if c in master]
    if "first_name" in master and "last_name" in master:
        master=master.copy()
        master["combined_name"]=master.first_name.fillna("")+" "+master.last_name.fillna("")
        names.append("combined_name")
    positions=[c for c in ("position","position_group") if c in master]
    if not names or not positions or "gsis_id" not in master:raise ValueError("Master identity schema")
    index={}
    for row in master.dropna(subset=["gsis_id"]).to_dict("records"):
        for p in {row[c] for c in positions if isinstance(row[c],str)}&set(POS):
            for n in {norm(row[c]) for c in names}-{""}:
                index.setdefault((n,p),set()).add(row["gsis_id"])
    return index

def parse_adp(payload,year,first_game,index):
    m=payload["meta"]
    start=pd.Timestamp(m["start_date"]);end=pd.Timestamp(m["end_date"])
    # End date is inclusive; reject any snapshot reaching opening day.
    if (str(m["type"]).upper()!="PPR" or int(m["teams"])!=12 or
        start.year!=year or end.year!=year or start>end or end>=first_game or int(m["total_drafts"])<=0):
        raise ValueError(f"Invalid or not preseason ADP window: {year}, {m}, first={first_game}")
    raw=pd.DataFrame(payload["players"])
    z=raw[raw.position.isin(POS)][["player_id","name","position","adp"]].copy()
    z["adp"]=pd.to_numeric(z.adp,errors="raise")
    if z.empty or z.player_id.isna().any() or z.player_id.duplicated().any() or not np.isfinite(z.adp).all() or (z.adp<=0).any():
        raise ValueError("Invalid/duplicate draft records")
    z["position_rank"]=z.groupby("position").adp.rank(method="average")
    matches=[index.get((norm(n),p),set()) for n,p in zip(z.name,z.position)]
    z["pid"]=[next(iter(x)) if len(x)==1 else None for x in matches]
    z["identity_status"]=["matched" if len(x)==1 else "ambiguous" if x else "unmatched" for x in matches]
    duplicates=z.pid.notna()&z.pid.duplicated(False)
    z.loc[duplicates,"identity_status"]="duplicate_mapping"
    z.loc[duplicates,"pid"]=None
    z["season"]=year
    return z,dict(season=year,first_game=str(first_game.date()),start_date=str(start.date()),end_date=str(end.date()),
                  total_drafts=int(m["total_drafts"]),all_source_players=len(raw),skill_players=len(z),
                  identity_counts=z.identity_status.value_counts().to_dict(),metadata=m)

def totals(raw,year):
    z=raw[raw.season.eq(year)&raw.season_type.eq("REG")&raw.player_id.notna()&raw.week.between(1,18)].copy()
    if z.empty or z.week.nunique()!=18 or z.duplicated(["player_id","week"]).any():raise ValueError(f"Invalid weekly outcomes {year}")
    z["fantasy_points_ppr"]=pd.to_numeric(z.fantasy_points_ppr,errors="coerce")
    if not np.isfinite(z.fantasy_points_ppr).all():raise ValueError("Non-finite points")
    return z.groupby("player_id").agg(points=("fantasy_points_ppr","sum"),recorded_weeks=("week","nunique")).reset_index().rename(columns={"player_id":"pid"})

def market_value(train,pos,rank):
    # Smooth historical positional ADP cost into expected season PPR points.
    q=train[train.position.eq(pos)]
    if len(q)<10:raise ValueError("Insufficient historical market rows")
    w=np.exp(-np.abs(q.position_rank.to_numpy()-rank)/BANDWIDTH)
    return float(np.average(q.actual.to_numpy(),weights=w))

def evaluate(all_rows):
    reports=[];predictions=[]
    for year in range(2023,2026):
        train=all_rows[all_rows.season.lt(year)&all_rows.actual.notna()].copy()
        test=all_rows[all_rows.season.eq(year)&all_rows.actual.notna()].copy()
        assert train.season.max()<year
        test["market"]= [market_value(train,p,r) for p,r in zip(test.position,test.position_rank)]
        test["history_available"]=test.previous_points.notna()
        test["blend"]=np.where(test.history_available,(1-HISTORY_WEIGHT)*test.market+HISTORY_WEIGHT*test.previous_points,test.market)
        test["projected_value"]=test.blend-test.market
        test["realized_value"]=test.actual-test.market
        predictions.append(test)
        for group,g in [("ALL",test),*list(test.groupby("position"))]:
            for cohort,h in [("recorded",g),("prior_available",g[g.history_available])]:
                if h.empty:continue
                market_mae=float((h.actual-h.market).abs().mean());blend_mae=float((h.actual-h.blend).abs().mean())
                reports.append(dict(season=year,position=group,cohort=cohort,n=len(h),
                    market_mae=market_mae,blend_mae=blend_mae,mae_reduction_pct=100*(market_mae-blend_mae)/market_mae,
                    market_rank_corr=float(h.market.corr(h.actual,method="spearman")) if len(h)>2 else None,
                    blend_rank_corr=float(h.blend.corr(h.actual,method="spearman")) if len(h)>2 else None))
        # Predeclared top/bottom 10 by forecast surplus, excluding no-history fallbacks.
        h=test[test.history_available].sort_values(["projected_value","adp","pid"],ascending=[False,True,True])
        if len(h)<20:raise ValueError("Insufficient candidate history")
        for label,g in [("top10",h.head(10)),("bottom10",h.tail(10))]:
            reports.append(dict(season=year,cohort=label,n=len(g),mean_projected_value=float(g.projected_value.mean()),
                mean_realized_value=float(g.realized_value.mean()),positive_realized=int(g.realized_value.gt(0).sum())))
    return pd.concat(predictions,ignore_index=True),reports

def clean(obj):
    if isinstance(obj,dict):return {str(k):clean(v) for k,v in obj.items()}
    if isinstance(obj,(list,tuple)):return [clean(v) for v in obj]
    if isinstance(obj,np.generic):return clean(obj.item())
    if isinstance(obj,float) and not np.isfinite(obj):return None
    return obj

def main():
    ROOT.mkdir(exist_ok=True)
    receipts={}
    def get(name,url):
        path=ROOT/name
        receipts[name]=download(url,path)
        return path
    schedule=pd.read_csv(get("schedule.csv",URL+"schedules/games.csv"),low_memory=False)
    master=pd.read_csv(get("master.csv",URL+"players/players.csv"),low_memory=False)
    index=identity(master)
    stats={}
    for y in range(2021,2026):
        p=get(f"weekly_{y}.csv",URL+f"stats_player/stats_player_week_{y}.csv")
        stats[y]=totals(pd.read_csv(p,low_memory=False),y)
    frames=[];audit=[]
    for y in SEASONS:
        games=schedule[schedule.season.eq(y)&schedule.game_type.eq("REG")]
        first=pd.to_datetime(games.gameday).min()
        if pd.isna(first) or len(games)<270 or games.home_score.notna().sum()<270 or pd.to_datetime(games.gameday).max()>=pd.Timestamp(datetime.now(timezone.utc).date()):
            raise ValueError(f"Season not demonstrably complete: {y}")
        adp=get(f"adp_{y}.json",f"https://fantasyfootballcalculator.com/api/v1/adp/ppr?position=all&teams=12&year={y}")
        z,a=parse_adp(json.loads(adp.read_bytes()),y,first,index)
        # Left join to keep unmatched and missing season outcomes explicit.
        z=z.merge(stats[y].rename(columns={"points":"actual"}),on="pid",how="left",validate="many_to_one")
        z=z.merge(stats[y-1].rename(columns={"points":"previous_points","recorded_weeks":"previous_recorded_weeks"}),on="pid",how="left",validate="many_to_one")
        a.update(recorded_outcomes=int(z.actual.notna().sum()),missing_outcomes=int(z.pid.notna().sum()-z.actual.notna().sum()),
                 prior_and_target_recorded=int((z.previous_points.notna()&z.actual.notna()).sum()),
                 by_position=[dict(position=p,rows=len(g),matched=int(g.pid.notna().sum()),recorded=int(g.actual.notna().sum())) for p,g in z.groupby("position")])
        print("DRAFT_COVERAGE",json.dumps(clean(a)),flush=True)
        if a["recorded_outcomes"]<50:raise ValueError("Insufficient matched outcomes")
        frames.append(z);audit.append(a)
    all_rows=pd.concat(frames,ignore_index=True)
    forecasts,metrics=evaluate(all_rows)
    all_rows.to_csv(ROOT/"joined_adp_outcomes.csv",index=False)
    forecasts.to_csv(ROOT/"walk_forward.csv",index=False)
    n=len(forecasts);base=float((forecasts.actual-forecasts.market).abs().mean());blend=float((forecasts.actual-forecasts.blend).abs().mean())
    prior=forecasts[forecasts.history_available]
    bp=float((prior.actual-prior.market).abs().mean());hp=float((prior.actual-prior.blend).abs().mean())
    result=clean(dict(experiment="FI-DRAFT-001",status="EXPLORATORY_REPLAY",training_first=2022,test_seasons=[2023,2024,2025],
        source_attribution="Fantasy Football Calculator — https://fantasyfootballcalculator.com",receipts=receipts,coverage=audit,
        aggregate=dict(n=n,market_mae=base,blend_mae=blend,mae_reduction_pct=100*(base-blend)/base,
                       prior_available=len(prior),prior_market_mae=bp,prior_blend_mae=hp),
        metrics=metrics,limits=["Snapshot dates validated against opening day; archive retrieved retrospectively, not immutable contemporary capture.",
          "Current master metadata used solely for normalized name/position identity; no team, age, roster or target-season values as model features.",
          "Mock-draft ADP is not ESPN ADP; historical source only supports 12-team PPR.",
          "No missing outcome zero imputation; results conditional on recorded season points and may omit injured/nonplaying players.",
          "Prior total is prior regular-season published nflverse PPR; fixed 25% blend, not tuned, no rookie-history assumption.",
          "Market curve fitted only on earlier matched seasons; first training season 2022. No replacement-level or league lineup simulation yet.",
          "No timestamp-qualified preseason expert projection data obtained; comparison is against ADP-derived market baseline."]))
    (ROOT/"summary.json").write_text(json.dumps(result,indent=2,allow_nan=False))
    print("DRAFT_RESULT",json.dumps(result,allow_nan=False),flush=True)

if __name__=="__main__":main()
