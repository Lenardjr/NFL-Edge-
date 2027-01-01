"""FI-SCARE-001: repeatable, position-adjusted upside and QB stack threat.
Fixed research heuristics (not tuned to current results). Rates conditional on
known game participation; absent scoring records count only as undocumented,
not as actual zero. All features use completed games before each cutoff.
"""
import argparse, json, os, hashlib, gzip, base64
from pathlib import Path
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import numpy as np
import pandas as pd
import fi_season_availability as a
import fi_draft_baseline as b
import fi_season_continuity as c

THRESH={"QB":(25,30,40),"RB":(20,30,40),"WR":(20,30,40),"TE":(15,25,35)}
TAIL_WEIGHTS=np.array([.30,.45,.25])
PRIOR_N=6.; SCALE=.40; SCORE_MIN=60.; ELITE=80.; EMERGING=45.
YEARS=range(2018,2027); CURRENT=2026
PROJECTION_SHA={'snap_2026.csv': '2ad34d95b629d6f47b6dbfe507c0b7bf014be6da3ac4b5c18a62ab6855426b06', 'roster_2026.csv': 'c7a23d7d6f33a1383a7734fc6a43e9655d8978da01bd22e106e67ff15b15d7d5', 'weekly_2026.csv': '60edaac593744220f5ca2168e5252fe7c61647f238047a2ef360a2c250a23108', 'schedule_current.csv': 'a0e05eb8c43bace96eda8dcc0d706b8f48d9581d715d9ae2cf6033d1b624aef8'}
REPAIR_SHA="92c280e543c4602e4b3934a30354330ca9a292ef2ba832f28190714dbc798b77"
RULES=dict(thresholds=THRESH,tail_weights=TAIL_WEIGHTS.tolist(),prior_games=PRIOR_N,scale=SCALE,
  recent_current_game_weight=1.5,current_game_weight=1.,prior_season=.60,two_seasons=.35,older=.15,
  qualified_min_current_games=6,qualified_recent_weeks=4,
  repeat_gate="current major >=4 OR career major >=6 in >=2 seasons AND >=2 major last two seasons",
  intensity_bands={"high":60,"elevated":45,"moderate":30},scare_class="PROVEN if repeat gate, otherwise EMERGING if current major >=2, else OTHER",
  stack_thresholds=[50,60,70],stack_scale=.40,stack_repeat_gate="current joint60 >=3 OR career joint60 >=5 across >=2 seasons AND >=2 last two seasons")
def capture_current():
    raw=Path("fi_scare_level/raw");raw.mkdir(parents=True,exist_ok=True)
    expected=json.loads(Path("data/fi_edge_research/fi-scare-001-source-manifest.json").read_text())
    def get(item):
        name,receipt=item
        new=b.download(receipt["url"],raw/name);new.pop("resolved_url",None)
        if new["sha256"]!=receipt["sha256"]:
            raise ValueError("CURRENT SOURCE DRIFT, do not mix snapshots: "+name)
        return name,new
    with ThreadPoolExecutor(max_workers=4) as ex:manifest=dict(ex.map(get,expected.items()))
    (raw/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")

def restore_frozen_current():
    raw=Path("fi_scare_level/raw_frozen");raw.mkdir(parents=True,exist_ok=True)
    root=Path("data/fi_edge_research")
    expected=json.loads((root/"fi-scare-001-source-manifest.json").read_text())
    for name,rec in expected.items():
        q=json.loads((root/f"fi-scare-001-frozen-{name}.json").read_text())
        assert q["source_sha256"]==rec["sha256"] and q["name"]==name
        data=gzip.decompress(base64.b64decode(q["data"],validate=True))
        assert hashlib.sha256(data).hexdigest()==q["projection_sha256"]
        assert q["projection_sha256"]==PROJECTION_SHA[name]
        (raw/name).write_bytes(data)
        z=pd.read_csv(raw/name,low_memory=False)
        assert len(z)==q["projection_rows"] and list(z.columns)==q["columns"]
        rec["projection_sha256"]=q["projection_sha256"]
    (raw/"manifest.json").write_text(json.dumps(expected,indent=2)+"\n")
    return raw

def read_week(y,raw):
    if y==CURRENT:return pd.read_csv(raw/"weekly_2026.csv",low_memory=False)
    root=Path("fi_draft_research") if y>=2021 else Path("fi_draft_expanded/raw_older")
    m=json.loads((root/"summary.json" if y>=2021 else root.parent/"summary.json").read_text())
    p=root/f"weekly_{y}.csv";assert c.digest(p)==m["receipts" if y>=2021 else "new_receipts"][p.name]["sha256"]
    return pd.read_csv(p,low_memory=False)
def load(raw=Path("fi_scare_level/raw")):
    m=json.loads((raw/"manifest.json").read_text())
    for n in ("weekly_2026.csv","snap_2026.csv","roster_2026.csv","schedule_current.csv"):
        assert c.digest(raw/n)==m[n].get("projection_sha256",m[n]["sha256"]),n
    base=Path("fi_draft_research");mf=json.loads((base/"summary.json").read_text())
    assert c.digest(base/"summary.json")=="ffef4703e3d056255edaada29a91a618f2954f75a5753d74567b514303247bdf"
    for name in ("master.csv","schedule.csv"):a.verify_file(base/name,mf)
    master=pd.read_csv(base/"master.csv",low_memory=False)
    schedule=pd.read_csv(base/"schedule.csv",low_memory=False)
    cs=pd.read_csv(raw/"schedule_current.csv",low_memory=False);cs=cs[cs.season.eq(CURRENT)]
    schedule=pd.concat([schedule[schedule.season.lt(CURRENT)],cs],ignore_index=True)
    schedule=schedule[schedule.game_type.eq("REG")].copy()
    complete=schedule.dropna(subset=["home_score","away_score"]);assert not complete.game_id.duplicated().any()
    expected=complete.set_index("game_id")[["season","week","home_team","away_team"]]
    clubs={(row.game_id,a.team(t)) for row in complete.itertuples() for t in (row.home_team,row.away_team)}
    manifest=json.loads(Path("fi_season_availability/summary.json").read_text())
    assert manifest==json.loads(Path("data/fi_draft_research/season-availability-run-50343655444-1.json").read_text())
    # Capture position using the weekly score or historical snap position. Crosswalk
    # may use archived identities retrospectively, never future performance.
    direct={}
    repair=Path("data/fi_edge_research/fi-scare-001-repaired-score-keys.csv")
    assert c.digest(repair)==REPAIR_SHA
    q=pd.read_csv(repair);assert not q.duplicated(["season","week","pid"]).any()
    direct={(r.season,r.week,r.pid):float(r.score) for r in q.itertuples()}
    frames=[];audits=[]
    for y in YEARS:
        if y<CURRENT:
            root=Path("fi_season_availability/raw");p=root/f"snap_{y}.csv";rp=root/f"roster_{y}.csv"
            rec=next(x for x in manifest["sources"] if x["season"]==y)
            assert c.digest(p)==rec["snap"]["sha256"] and c.digest(rp)==rec["roster"]["sha256"]
        else:p=raw/"snap_2026.csv";rp=raw/"roster_2026.csv"
        roster=pd.read_csv(rp,low_memory=False)
        xx=pd.concat([master[["pfr_id","gsis_id"]],roster[["pfr_id","gsis_id"]]],ignore_index=True).dropna().drop_duplicates()
        xx=xx[~xx.duplicated("pfr_id",False)&~xx.duplicated("gsis_id",False)]
        sn=pd.read_csv(p,low_memory=False);sn=sn[sn.game_type.eq("REG")&sn.game_id.isin(expected.index)&sn.position.isin(THRESH)]
        sn=sn[(sn.offense_snaps+sn.defense_snaps+sn.st_snaps).gt(0)]
        nraw=len(sn);sn=sn.merge(xx,left_on="pfr_player_id",right_on="pfr_id",how="inner",validate="many_to_one")
        sn["team"]=sn.team.map(a.team);sn=sn[[ (g,t) in clubs for g,t in zip(sn.game_id,sn.team)]]
        sn=sn[~sn.duplicated(["week","gsis_id"],False)]
        sn=sn.rename(columns={"gsis_id":"pid","player":"snap_name","position":"snap_pos","team":"snap_team"})
        w=read_week(y,raw);w=w[w.season_type.eq("REG")&w.game_id.isin(expected.index)&w.player_id.notna()].copy()
        assert not w.duplicated(["week","player_id"]).any() and np.isfinite(w.fantasy_points_ppr).all()
        w=w.rename(columns={"player_id":"pid","player_display_name":"name","position":"pos","fantasy_points_ppr":"ppr"})
        w["team"]=w.team.map(a.team);w=w[[ (g,t) in clubs for g,t in zip(w.game_id,w.team)]]
        # Keep skill scoring records and any non-skill rows with matched skill snaps
        z=w[["season","week","game_id","pid","name","pos","team","ppr"]].merge(
            sn[["season","week","game_id","pid","snap_name","snap_pos","snap_team"]],
            on=["season","week","game_id","pid"],how="outer",validate="one_to_one")
        z=z[z.pos.isin(THRESH)|z.snap_pos.isin(THRESH)].copy()
        # Position-specific eligibility uses known listed skill position; snap
        # position can recover an otherwise absent stat row (not future score).
        z["pos"]=z.pos.where(z.pos.isin(THRESH),z.snap_pos)
        z["name"]=z.name.fillna(z.snap_name);z["team"]=z.team.fillna(z.snap_team)
        z["score_source"]=np.where(z.ppr.notna(),"weekly","unknown")
        for ix,row in z[z.ppr.isna()].iterrows():
            key=(y,row.week,row.pid)
            if key in direct:z.loc[ix,["ppr","score_source"]]=[direct[key],"validated_playstat"]
        assert not z.duplicated(["week","pid"]).any()
        frames.append(z[["season","week","game_id","pid","name","pos","team","ppr","score_source"]])
        audits.append(dict(season=y,played=len(z),scored=int(z.ppr.notna().sum()),unknown=int(z.ppr.isna().sum()),snap_rows=nraw,mapped_snap=len(sn)))
    z=pd.concat(frames,ignore_index=True).sort_values(["season","week","pid"]);return z,schedule,audits,{x:m[x]["sha256"] for x in m if "sha256" in m[x]}

def rates(frame,threshold):
    n=len(frame);return np.array([frame.ppr.ge(t).sum()/n for t in threshold]) if n else np.zeros(3)
def baseline(z):
    train=z[z.season.between(2018,2020)]
    return {p:rates(train[train.pos.eq(p)],thr) for p,thr in THRESH.items()}

def weight(g,y):
    w=np.array([1. if a==y else .6 if a==y-1 else .35 if a==y-2 else .15 for a in g.season],float)
    current=np.flatnonzero(g.season.eq(y).to_numpy());w[current[-8:]]=1.5
    return w
def estimate(g,y,threshold,prior):
    w=weight(g,y);x=g.ppr.to_numpy(float); known=np.isfinite(x)
    hits=np.array([w[x>=t].sum() for t in threshold]);den=w.sum()+PRIOR_N
    lo=(hits+PRIOR_N*prior)/den;hi=(hits+w[~known].sum()+PRIOR_N*prior)/den
    score=lambda p:100*min(1.,float(p@TAIL_WEIGHTS)/SCALE)
    return lo,hi,score(lo),score(hi)
def elig(g,y,w):
    current=g[g.season.eq(y)]
    return len(current)>=6 and current.week.ge(max(1,w-3)).any()
def classify(repeat,current_major):
    return "PROVEN" if repeat else "EMERGING" if current_major>=2 else "OTHER"
def intensity(index):
    return "HIGH" if index>=60 else "ELEVATED" if index>=45 else "MODERATE" if index>=30 else "LOW"
def cutoff(z,y,w):
    return z[z.season.lt(y)|(z.season.eq(y)&z.week.le(w))]
def player_board(z,y,w,priors,min_elig=True):
    h=cutoff(z,y,w);rows=[]
    for pid,g in h.groupby("pid",sort=True):
        if min_elig and not elig(g,y,w):continue
        cur=g[g.season.eq(y)];recent=g[g.season.ge(y-1)]
        if cur.empty:continue
        p=cur.iloc[-1].pos;t=THRESH[p];name=cur.iloc[-1]["name"];team=cur.iloc[-1].team
        lo,hi,index,upper=estimate(g,y,t,priors[p])
        major=g.ppr.ge(t[1]);cy=int(cur.ppr.ge(t[1]).sum());career=int(major.sum())
        major_seasons=int(g[major].season.nunique());recent_major=int(recent.ppr.ge(t[1]).sum())
        repeat=cy>=4 or (career>=6 and major_seasons>=2 and recent_major>=2)
        status=classify(repeat,cy)
        # Absolute 30/40 counts for cross-position comparisons. Conditional
        # conservative empirical probability with matching position prior.
        ww=weight(g,y);den=ww.sum();p30=float(ww[g.ppr.ge(30).to_numpy()].sum()/den);p40=float(ww[g.ppr.ge(40).to_numpy()].sum()/den)
        rows.append(dict(season=y,through_week=w,pid=pid,player=name,position=p,team=team,
            score=index,upper_score=upper,tier=status,intensity=intensity(index),repeat=repeat,current_games=len(cur),current_unknown=int(cur.ppr.isna().sum()),
            current_boom=int(cur.ppr.ge(t[0]).sum()),current_major=cy,current_nuclear=int(cur.ppr.ge(t[2]).sum()),
            current30=int(cur.ppr.ge(30).sum()),current40=int(cur.ppr.ge(40).sum()),career_games=len(g),career_unknown=int(g.ppr.isna().sum()),
            career_major=career,career30=int(g.ppr.ge(30).sum()),career40=int(g.ppr.ge(40).sum()),major_seasons=major_seasons,recent_major=recent_major,
            est_boom=lo[0],est_major=lo[1],est_nuclear=lo[2],major_upper=hi[1],p30_documented=p30,p40_documented=p40,
            season_ppg=float(cur.ppr.mean()),season_major_rate=cy/len(cur)))
    return pd.DataFrame(rows).sort_values(["score","est_major","current_major","pid"],ascending=[False,False,False,True]).reset_index(drop=True)

def stacks(z,board,y,w,elig_week=None):
    h=cutoff(z,y,w)
    # Each pair must have actually shared a team and recorded game participation.
    q=h[h.pos.eq("QB")];r=h[h.pos.isin(["RB","WR","TE"])]
    j=q.merge(r,on=["season","week","game_id","team"],suffixes=("_qb","_skill"))
    j["ppr"]=j.ppr_qb+j.ppr_skill
    # positional prior for stack from 2018–20, same game participants only
    prior=rates(j[j.season.between(2018,2020)],(50,60,70))
    active=set(board.pid);rows=[]
    for (pq,pr),g in j.groupby(["pid_qb","pid_skill"],sort=True):
        if pq not in active or pr not in active:continue
        g=g.sort_values(["season","week"]);cur=g[g.season.eq(y)]
        if len(cur)<6 or not cur.week.ge(max(1,(w if elig_week is None else elig_week)-3)).any():continue
        # The current franchise match must agree for both players.
        last=cur.iloc[-1];qb=board[board.pid.eq(pq)].iloc[0];sk=board[board.pid.eq(pr)].iloc[0]
        if qb.team!=sk.team or qb.team!=last.team:continue
        lo,hi,index,upper=estimate(g,y,(50,60,70),prior)
        major=g.ppr.ge(60);cy=int(cur.ppr.ge(60).sum());recent=int(g[g.season.ge(y-1)].ppr.ge(60).sum());career=int(major.sum())
        repeat=cy>=3 or (career>=5 and g[major].season.nunique()>=2 and recent>=2)
        rows.append(dict(season=y,through_week=w,qb_id=pq,skill_id=pr,qb=qb.player,skill=sk.player,team=qb.team,
          score=index,upper_score=upper,tier=classify(repeat,cy),intensity=intensity(index),repeat=repeat,joint_games=len(cur),
          current50=int(cur.ppr.ge(50).sum()),current60=cy,current70=int(cur.ppr.ge(70).sum()),career60=career,
          career70=int(g.ppr.ge(70).sum()),p60=lo[1],p70=lo[2],unknown=int(cur.ppr.isna().sum())))
    return pd.DataFrame(rows).sort_values(["score","p60","qb_id","skill_id"],ascending=[False,False,True,True]).reset_index(drop=True)

def validate(z,priors):
    # Fixed cutoffs; evaluate next four calendar weeks, only documented scores.
    rows=[]
    for y in range(2021,2026):
        for w in (8,12):
            board=player_board(z,y,w,priors)
            # Test fantasy-relevant candidates as well as entire pool. The
            # cutoff-only PPG ranks do not look at future participation.
            board["ppg_position_rank"]=board.groupby("position").season_ppg.rank(method="first",ascending=False)
            board["starter_pool"]=board.ppg_position_rank.le(board.position.map({"QB":24,"RB":40,"WR":48,"TE":24}))
            future=z[z.season.eq(y)&z.week.between(w+1,w+4)]
            j=board.merge(future[["pid","ppr","week"]],on="pid",validate="one_to_many")
            j["target"]=[bool(v>=THRESH[p][1]) if np.isfinite(v) else np.nan for v,p in zip(j.ppr,j.position)]
            j["cutoff"]=w;rows.append(j)
    q=pd.concat(rows,ignore_index=True);out=[]
    for label,g in [("2021-24",q[q.season.lt(2025)]),("2025",q[q.season.eq(2025)])]:
        for pool,k in [("all_eligible",g),("fantasy_relevant",g[g.starter_pool])]:
            for cat,h in [("scare",k[k.tier.eq("PROVEN")]),("emerging",k[k.tier.eq("EMERGING")]),("other",k[k.tier.eq("OTHER")]),("all",k)]:
                v=h[h.target.notna()].copy();t=v.target.astype(float)
                out.append(dict(scope=label,pool=pool,tier=cat,played=len(h),known=len(v),hits=int(t.sum()),rate=float(t.mean()) if len(v) else None,
                  conservative_rate=float(t.sum()/len(h)) if len(h) else None,brier=float(((v.est_major-t)**2).mean()) if len(v) else None,
                  season_rate_brier=float(((v.season_major_rate-t)**2).mean()) if len(v) else None))
    return q,out

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--source",default=".");ap.add_argument("--output",default="fi_scare_level");ap.add_argument("--capture",action="store_true");ap.add_argument("--frozen-current",action="store_true");args=ap.parse_args()
    src=Path(args.source).resolve();out=Path(args.output).resolve();out.mkdir(parents=True,exist_ok=True);os.chdir(src)
    assert not (args.capture and args.frozen_current)
    if args.capture:capture_current()
    raw=restore_frozen_current() if args.frozen_current else Path("fi_scare_level/raw")
    z,sch,audits,sha=load(raw);priors=baseline(z)
    cur=sch[sch.season.eq(CURRENT)];done=cur.groupby("week").home_score.apply(lambda s:s.notna().all())
    full=max(done[done].index);latest=int(cur[cur.home_score.notna()].week.max());assert full==16 and latest==17
    pre=player_board(z,CURRENT,full,priors);post=player_board(z,CURRENT,latest,priors,min_elig=False);post=post[post.pid.isin(pre.pid)].reset_index(drop=True)
    pairpre=stacks(z,pre,CURRENT,full);pairpost=stacks(z,post,CURRENT,latest,elig_week=full)
    pairpost=pairpost.merge(pairpre[["qb_id","skill_id"]],on=["qb_id","skill_id"],how="inner",validate="one_to_one")
    # Guard against future leakage: current week scores may not affect pre-board.
    mut=z.copy();mut.loc[mut.season.eq(CURRENT)&mut.week.gt(full),"ppr"]=9999.
    pd.testing.assert_frame_equal(pre,player_board(mut,CURRENT,full,priors))
    pd.testing.assert_frame_equal(pairpre,stacks(mut,pre,CURRENT,full))
    val,results=validate(z,priors)
    def stats(df):
        return {"eligible":len(df),"tiers":{str(k):int(v) for k,v in df.tier.value_counts().sort_index().items()},
          "scare_by_position":{str(k):int(v) for k,v in df[df.tier.eq("PROVEN")].position.value_counts().sort_index().items()} if "position" in df else None}
    for name,df in [("player-history",z),("pre-week17-players",pre),("partial-week17-players",post),("pre-week17-stacks",pairpre),("partial-week17-stacks",pairpost),("validation",val)]:
        df.to_csv(out/(name+".csv.gz"),index=False,compression={"method":"gzip","mtime":0})
    result=dict(experiment="FI-SCARE-001",status="RESEARCH_HEURISTIC",rules=RULES,source_sha=sha,
      history=audits,prior={k:v.tolist() for k,v in priors.items()},full_week=int(full),latest_week=latest,
      partial_game_count=int(cur[cur.week.eq(latest)].home_score.notna().sum()),pre=stats(pre),post=stats(post),
      stacks_pre=stats(pairpre),stacks_post=stats(pairpost),validation=results,mutation_pass=True,
      limits=["Conditional on documented participation, not unconditional availability or prediction of weekly ceiling.","History starts 2018. Missing scoring rows remain unknown; documented hit rates use known participation denominators and report upper bound.","Weights and cutoffs chosen before executing, not tuned or production validated; historical periods previously studied.","2026 week17 partial snapshot; primary league-wide comparison uses completed week16. Later current roster information not used as a forecast feature."])
    (out/"summary.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    print(json.dumps({k:result[k] for k in ("pre","post","stacks_pre","stacks_post","validation")},indent=2),flush=True)
if __name__=="__main__":main()
