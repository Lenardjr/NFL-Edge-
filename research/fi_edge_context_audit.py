"""FI EDGE 010: 2026 preseason case receipts and descriptive outcome decomposition.
Run: python fi_edge_context_audit.py --root phase008
NO prediction fitted on 2026; actuals only diagnose outcomes.
"""
import argparse, hashlib, json
from pathlib import Path
import pandas as pd
import numpy as np

SOURCES={
 "fi_draft_research/weekly_2025.csv":"f7b117394e1435efd368e31ed8a83fe14188c4f96d886b0e8930d986bb75bc1b",
 "fi_scare_level/raw/weekly_2026.csv":"ad773df97fd5370704cadddb81ae1b593087259b95d8ef9c451439c35f91e3c8",
 "fi_scare_level/raw/schedule_current.csv":"11bde3b5ce3dfc96ff55e934331af0c4cea0b9cfeb9f52deff47c41564d7fc8c",
 "fi_draft_backfield_ci/dated_depth_snapshots.csv":"93c736afbac89e93dac7a51f9d47f1d81bb587b3b112630a2b53f63d38bc3108",
 "fi_draft_research/master.csv":"00e85500723eed7ba9fe241d434be348945ca876a70256219fab71d1cb86b49b",
}
CUTOFF=pd.Timestamp("2026-09-04T23:59:59Z")
CASES={"00-0036555":("Chuba Hubbard",91,89),"00-0038597":("Chase Brown",13,14),"00-0039738":("Blake Corum",97,97)}
PRICE_SOURCES=[
 {"source":"FantasyPros dated PPR expert board: ADP column, Sept 4 2026; column vintage not separately proven","url":"https://www.fantasypros.com/nfl/rankings/chris-kennedy.php?position=ALL&scoring=PPR&type=draft"},
 {"source":"JunkyardJake aggregate overall draft ranking, data through Sept 4 2026, scoring not independently verified","url":"https://www.junkyardjake.com/Avgdraft/index.htm"},
 {"source":"NFL official first regular season game September 9 2026","url":"https://media.nfl.com/football-information/2026/news/2026-nfl-schedule-announced"},
]
def read(root, key):
 p=root/key
 assert hashlib.sha256(p.read_bytes()).hexdigest()==SOURCES[key],key
 return pd.read_csv(p,low_memory=False)
def weekly(root,year):
 key=list(SOURCES)[year-2025]
 q=read(root,key)
 q=q[q.season.eq(year)&q.season_type.eq("REG")&q.week.between(1,16)].copy()
 q=q[q.position.isin(["RB","QB","WR","TE"])]
 assert not q.duplicated(["player_id","week"]).any()
 return q
def stats(q,year):
 rb=q[q.position.eq("RB")].copy()
 rb["team_rb_carries"]=rb.groupby(["team","week"]).carries.transform("sum")
 rb["team_rb_targets"]=rb.groupby(["team","week"]).targets.transform("sum")
 out=[]
 for pid,g in rb.groupby("player_id"):
  g=g.sort_values("week"); n=len(g); c=g.carries.sum(); t=g.targets.sum(); td=(g.rushing_tds+g.receiving_tds).sum()
  rush=.1*g.rushing_yards.sum(); rec=g.receptions.sum()+.1*g.receiving_yards.sum(); points=g.fantasy_points_ppr.sum()
  out.append(dict(pid=pid,name=g.iloc[-1].player_display_name,team=g.iloc[-1].team,records=n,team_count=g.team.nunique(),
    points=points,ppg=points/n,carries=c,targets=t,td=td,cpg=c/n,tpg=t/n,
    rush_non_td_per_carry=rush/c if c else np.nan,rec_non_td_per_target=rec/t if t else np.nan,
    rush_non_td=rush,rec_non_td=rec,td_points=6*td,other_points=points-rush-rec-6*td,
    rb_carry_share=c/g.team_rb_carries.sum() if g.team_rb_carries.sum() else np.nan,
    rb_target_share=t/g.team_rb_targets.sum() if g.team_rb_targets.sum() else np.nan,
    games30=int(g.fantasy_points_ppr.ge(30).sum()), games40=int(g.fantasy_points_ppr.ge(40).sum()),
    late_ppg=g.loc[g.week.ge(11),"fantasy_points_ppr"].mean()))
 z=pd.DataFrame(out);z["rb_points_rank"]=z.points.rank(method="min",ascending=False).astype(int)
 return z.set_index("pid")
def context(q,s):
 z=[]
 for side,other in [("home","away"),("away","home")]:
  z.append(pd.DataFrame(dict(team=s[side+"_team"],week=s.week,coach=s[side+"_coach"],qb=s[side+"_qb_name"],
    points=s[side+"_score"],weather_known=s.temp.notna()&s.wind.notna(),roof=s.roof)))
 g=pd.concat(z)
 # Team scoring and starting QB are context, not individual causal estimates.
 r=q[q.position.eq("RB")].groupby("team").agg(carries=("carries","sum"),yards=("rushing_yards","sum"))
 r["rb_ypc"]=r.yards/r.carries
 return g.groupby("team").agg(team_games=("week","size"),team_ppg=("points","mean"),coach=("coach",lambda a:", ".join(sorted(a.dropna().unique()))),
   starting_qbs=("qb","nunique"),primary_qb=("qb",lambda a:a.mode().iloc[0] if a.notna().any() else None),
   weather_games=("weather_known","sum")).join(r[["rb_ypc"]])
def decompose(a,b):
 # Symmetric decomposition in points per recorded game; rate undefined when no opportunities.
 def terms(volume,rate):
  x,y=a[volume],b[volume];u,v=a[rate],b[rate]
  if not np.isfinite([u,v]).all():return (np.nan,np.nan)
  return ((y-x)*(u+v)/2,(v-u)*(x+y)/2)
 c,e=terms("cpg","rush_non_td_per_carry");t,f=terms("tpg","rec_non_td_per_target")
 d=dict(rush_volume=c,rush_efficiency=e,receiving_opportunity=t,receiving_efficiency=f,
        touchdown_scoring=b.td_points/b.records-a.td_points/a.records,
        other=b.other_points/b.records-a.other_points/a.records,actual_ppg_difference=b.ppg-a.ppg)
 assert abs(sum(d[k] for k in d if k!="actual_ppg_difference")-d["actual_ppg_difference"])<1e-8
 return d
def main(root):
 out=root/"fi_edge_context_audit";out.mkdir(exist_ok=True)
 q={y:weekly(root,y) for y in (2025,2026)}
 s=read(root,list(SOURCES)[2]); s=s[s.game_type.eq("REG")&s.week.between(1,16)]
 for y in q:
  games=s[s.season.eq(y)];assert games[["home_score","away_score"]].notna().all().all()
  assert set(q[y].game_id)<=set(games.game_id)
 b={y:stats(q[y],y) for y in q};c={y:context(q[y],s[s.season.eq(y)]) for y in q}
 d=read(root,list(SOURCES)[3]);d=d[d.season.eq(2026)].copy()
 assert pd.to_datetime(d.dt,utc=True).le(CUTOFF).all() and not d.gsis_id.dropna().duplicated().any()
 d=d.dropna(subset=["gsis_id"]).set_index("gsis_id")
 bio=read(root,list(SOURCES)[4]).dropna(subset=["gsis_id"]).set_index("gsis_id")
 assert bio.index.is_unique
 dob=pd.to_datetime(bio.birth_date,errors="coerce")
 age=(pd.Timestamp("2026-09-04")-dob).dt.days/365.2425
 pre=d[["player_name","team","pos_rank","dt"]].rename(columns={"team":"preseason_team","pos_rank":"preseason_depth_rank"})
 pre["age_at_cutoff"]=age.reindex(pre.index)
 pre=pre.join(b[2025].add_prefix("prior_"),how="left").join(c[2025].add_prefix("prior_team_context_"),on="preseason_team")
 # Explicitly separate predictors from outcome side, no current-year names/team/status backfilled.
 # Historical teammate workloads matched only to dated, different-team entries.
 # Missing from chart is unknown; never count it as confirmed departure.
 room=q[2025][q[2025].position.eq("RB")].groupby(["team","player_id"],as_index=False).agg(prior_room_carries=("carries","sum"),prior_room_targets=("targets","sum"))
 room=room.join(pre[["preseason_team","player_name"]],on="player_id")
 room["confirmed_elsewhere"]=room.preseason_team.notna()&room.preseason_team.ne(room.team)
 room["departed_carries"]=room.prior_room_carries.where(room.confirmed_elsewhere,0)
 room["unknown_carries"]=room.prior_room_carries.where(room.preseason_team.isna(),0)
 room["departed_targets"]=room.prior_room_targets.where(room.confirmed_elsewhere,0)
 ledger=room.groupby("team").agg(prior_room_total_carries=("prior_room_carries","sum"),prior_room_confirmed_departed_carries=("departed_carries","sum"),
   prior_room_unknown_carries=("unknown_carries","sum"),prior_room_confirmed_departed_targets=("departed_targets","sum"))
 ledger["prior_room_confirmed_departed_carry_share"]=ledger.prior_room_confirmed_departed_carries/ledger.prior_room_total_carries
 pre=pre.join(ledger,on="preseason_team")
 room.to_csv(out/"preseason-vacancy-evidence.csv",index=False)
 pre.to_csv(out/"preseason.csv",index_label="pid")
 post=b[2026].join(c[2026].add_prefix("actual_team_context_"),on="team")
 post.to_csv(out/"outcomes.csv",index_label="pid")
 joined=pre.join(post.add_prefix("actual_"),how="left")
 joined.to_csv(out/"audit.csv",index_label="pid")
 cases=[]
 for pid,(name,adp,other_rank) in CASES.items():
  a,bv=b[2025].loc[pid],b[2026].loc[pid];assert pid in pre.index
  p=pre.loc[pid]
  cases.append(dict(pid=pid,player=name,ppr_adp_display=adp,aggregate_overall_rank=other_rank,
    preseason_depth_rank=int(p.preseason_depth_rank),age_at_cutoff=round(p.age_at_cutoff,1),
    prior=a.to_dict(),actual=bv.to_dict(),prior_team_context=c[2025].loc[p.preseason_team].to_dict(),
    actual_team_context=c[2026].loc[bv.team].to_dict(),ppg_change=decompose(a,bv),
    preseason_vacancy=ledger.loc[p.preseason_team].to_dict(),
    dated_departures=room.loc[room.team.eq(p.preseason_team)&room.confirmed_elsewhere,["player_name","preseason_team","prior_room_carries","prior_room_targets"]].to_dict("records")))
 comparison=decompose(b[2026].loc["00-0038597"],b[2026].loc["00-0036555"])
 common=joined[joined.prior_records.ge(8)&joined.actual_records.ge(8)]
 summary=dict(experiment="FI-EDGE-010",mode="descriptive only; known-outcome cases, no 2026 validation claim",cutoff=str(CUTOFF),
   actual_end_week=16,source_hashes=SOURCES,price_sources=PRICE_SOURCES,
   preseason_rows=len(pre),actual_rb_rows=len(post),matched_depth_and_actual=int(joined.actual_records.notna().sum()),
   matched_prior_actual_min8=len(common),weather_games_complete=int((s[s.season.eq(2026)].temp.notna()&s[s.season.eq(2026)].wind.notna()).sum()),
   completed_games=int(s.season.eq(2026).sum()),cases=cases,hubbard_minus_brown_ppg=comparison)
 (out/"summary.json").write_text(json.dumps(summary,indent=2,allow_nan=False,default=lambda x:x.item() if hasattr(x,"item") else str(x))+"\n")
 print(json.dumps({k:v for k,v in summary.items() if k not in ("cases","price_sources","source_hashes")},indent=2))
 for x in cases:
  print(x["player"], x["prior"]["ppg"],x["actual"]["ppg"],x["actual"]["rb_points_rank"],x["ppg_change"],x["prior_team_context"],x["actual_team_context"])
if __name__=="__main__":
 p=argparse.ArgumentParser();p.add_argument("--root",type=Path,default=Path("."));main(p.parse_args().root)
