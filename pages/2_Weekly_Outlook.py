"""Historical prototype. No present-day player recommendations."""
import streamlit as st
import pandas as pd
from weekly_board import load_board, annotated, alternatives, POSITIONS
from waiver_hub import load_watchlist, free_watchlist
from weekly_scouting import load_scouting, comparison, team_context

st.set_page_config(page_title="Weekly Outlook | The Corporation",layout="wide",page_icon="🏈")
st.title("The Corporation · Weekly Outlook")
year=st.selectbox("Historical season",[2024,2025])
st.caption(f"Historical rehearsal · {year} Week 12 · Full PPR")
st.warning("Research preview, not a live player ranking. All estimates use information available before the archived week, but current roster/availability is not independently verified. Points and ranges are conditional on a recorded scoring performance, not an assurance of playing. No 2026 or 2027 recommendations.")
try:
    scouting=load_scouting()
    raw=load_board() if year==2024 else scouting["board2025"]
    profiles=scouting["profiles"].query("season == @year").copy()
except Exception as e:
    st.error(f"Unable to verify the historical snapshot: {e}");st.stop()
st.caption(f"Archive decision cutoff: {raw.cutoff.iloc[0]} · QB, RB, WR and TE only · {len(raw)} known players")
if year==2025:st.caption("2025 includes dated depth-chart evidence; weekly baseline and ranges still use prior recorded performance and last-team scheduling proxies. Chart-only players remain unranked.")
labels={r.pid:f"{r.name} · {r.position} · {r.team if pd.notna(r.team) else 'team unverified'}" for r in raw.itertuples()}
options=sorted(labels,key=lambda p:(labels[p].lower(),p))
with st.expander("Set league ownership",expanded=True):
    st.caption("Mark the players in your roster, opponent's roster, and actual available pool for this rehearsal. Leaving someone unassigned does NOT mean they are available. No real league connection.")
    c1,c2=st.columns(2);own=c1.multiselect("Your roster",options,format_func=labels.get,key=f"own_{year}")
    opp=c2.multiselect("Opponent's roster",options,format_func=labels.get,key=f"opp_{year}")
    free=c1.multiselect("Confirmed free agents",options,format_func=labels.get,key=f"free_{year}")
    other=c2.multiselect("Other rostered players",options,format_func=labels.get,key=f"other_{year}")
try:q=annotated(raw,own,opp,free,other)
except ValueError as e:
    st.error(str(e));st.stop()
c1,c2,c3,c4=st.columns(4)
c1.metric("Ranked players",int(q.projection.notna().sum()))
c2.metric("Need status / history check",int(q.projection.isna().sum()))
c3.metric("Confirmed free agents",len(free))
c4.metric("Opponent players",len(opp))

a,b,c,d,e=st.tabs(["NFL player board","My matchup","Start this week","Stash / monitor","Claim / drop comparison"])
with a:
    st.subheader("League-wide weekly rankings")
    c1,c2,c3=st.columns([1,2,2])
    pos=c1.selectbox("Position",["All",*POSITIONS])
    scope=c2.selectbox("Ownership",["All","Your roster","Opponent","Confirmed free","Other rostered","Unassigned"])
    order=c3.selectbox("Sort",["Projected points","Research ceiling","Downside (lower range)"])
    search=st.text_input("Search player name")
    data=q.copy()
    if pos!="All":data=data[data.position.eq(pos)]
    if scope!="All":data=data[data.ownership.eq(scope)]
    if search:data=data[data.name.str.contains(search,case=False,regex=False)]
    key={"Projected points":"projection","Research ceiling":"p90","Downside (lower range)":"p20"}[order]
    data=data.sort_values([key,"name"],ascending=[order=="Downside (lower range)",True],na_position="last")
    st.dataframe(data[["rank","name","position","team","opponent","ownership","projection","p20","p80","p90","outlook"]].rename(columns={"rank":"Pos rank","name":"Player","position":"Pos","team":"Last team","opponent":"Opponent proxy","ownership":"Ownership","projection":"Baseline PPR","p20":"Lower","p80":"Upper","p90":"Ceiling","outlook":"Status / risk"}).round(1),hide_index=True,use_container_width=True)
    st.caption("Lower/upper and ceiling are exploratory prior-error percentiles (20th, 80th, 90th). They are not validated confidence bounds or exact probabilities. Rank uses the fixed recent-performance baseline; role/matchup are exploratory.")
with b:
    st.subheader("Roster and matchup outlook")
    st.caption("Look for upside threats and low-end outcomes; this is not a simulated matchup win probability.")
    for label,roster in [("Your roster",own),("Opponent threats",opp)]:
        st.markdown("**"+label+"**")
        if not roster:st.info("Select players in the ownership panel.")
        else:
            data=q[q.pid.isin(roster)].sort_values("p90",ascending=False)
            st.dataframe(data[["name","position","projection","p20","p90","outlook"]].rename(columns={"name":"Player","position":"Pos","projection":"Baseline PPR","p20":"Lower","p90":"Ceiling","outlook":"Status / risk"}).round(1),hide_index=True,use_container_width=True)
with c:
    st.subheader("Compare a rostered player to available alternatives")
    if not own:st.info("Select your roster to begin.")
    else:
        p=st.selectbox("Player to evaluate",own,format_func=labels.get)
        cur=q[q.pid.eq(p)].iloc[0]
        c1,c2,c3=st.columns(3)
        c1.metric("Baseline PPR",f"{cur.projection:.1f}" if pd.notna(cur.projection) else "Unranked")
        c2.metric("Research lower range",f"{cur.p20:.1f}" if pd.notna(cur.p20) else "Unknown")
        c3.metric("Research ceiling",f"{cur.p90:.1f}" if pd.notna(cur.p90) else "Unknown")
        st.caption(f"{cur['name']} · {cur.outlook}. Verify team, injury and kickoff before acting.")
        if pd.notna(cur.role):st.caption(f"Exploratory role estimate: {cur.role:.1f} · opponent-adjusted: {cur.matchup:.1f} · recent recorded mean: {cur.recent_ppr:.1f}. Neither alternative is promoted.")
        minimum=st.slider("Minimum baseline points improvement",0.,10.,0.,.5)
        alts=alternatives(q,p,minimum)
        if pd.isna(cur.projection):st.warning("No defensible numeric comparison to this starter. Listed players are only possible alternatives to investigate.")
        if alts.empty:st.info("No confirmed free agent at this position meets the selected filter. Do not force a move.")
        else:st.dataframe(alts[["name","position","projection","projection_gap","p20","lower_range_gap","p90","ceiling_gap","outlook"]].rename(columns={"name":"Player","position":"Pos","projection":"Baseline PPR","projection_gap":"Points difference","p20":"Lower","lower_range_gap":"Lower difference","p90":"Ceiling","ceiling_gap":"Ceiling difference","outlook":"Status / risk"}).round(1),hide_index=True,use_container_width=True)
        st.caption("Comparison is same-position and historical only; doesn't authorize a waiver claim, guarantee availability, or suggest automatically benching a starter.")

with d:
    st.subheader("Future contributor watchlist")
    st.caption("Frozen role-based research ranking for lower-recent-output players: RB, WR and TE only. Separate from this week's projection. A candidate is not a prediction of a breakout or an automatic claim.")
    try:
        watch=load_watchlist(raw) if year==2024 else None
        if year==2025:st.info("No archived 2025 stash score is validated. Review prior workload, depth chart and future schedule in Claim / drop comparison instead.")
    except Exception as e:
        st.error(f"Unable to verify waiver snapshot: {e}")
        watch=None
    if watch is not None:
        st.caption("Historical coverage: 198 players; 158 with two future games scheduled by proxy. Mixed historical results: 244 early hits vs 225 for the weekly baseline, but 461 sustained hits vs 554 (3,840 repeated synthetic ranking slots each). No superiority established.")
        wp=st.selectbox("Watchlist position",["All","RB","WR","TE"])
        candidates=free_watchlist(q,watch,wp)
        if not free:
            st.info("Mark confirmed free agents in the ownership panel. Other players will not be treated as free.")
        elif candidates.empty:
            st.info("None of the confirmed free agents at this position has archived watchlist coverage. That is not evidence of low upside.")
        else:
            st.caption(f"{len(candidates)} covered in this view. QB and players outside the fixed low-recent-output cohort have no stash score; use Start this week for immediate QB alternatives.")
            ranked=candidates[candidates.games2.eq(2)]
            gaps=candidates[candidates.games2.eq(1)]
            show={"name":"Player","position":"Pos","watch_rank":"Watchlist rank","position_pool":"Position pool","projection":"This week PPR","ppr2":"Prior 2-week PPR","opp2":"Weighted role","opp_change":"Role change","share2":"Role share","share_change":"Share change","weekly_note":"Weekly status / risk","schedule_note":"Future schedule"}
            for label,x in [("Two-week research candidates",ranked),("Monitor only: future schedule gap",gaps)]:
                if not x.empty:
                    st.markdown("**"+label+"**")
                    view=x[list(show)].rename(columns=show).copy()
                    for col in ["Role share","Share change"]:view[col]=view[col]*100
                    st.dataframe(view.round(1),hide_index=True,use_container_width=True)
            st.caption("Ranks are within the full covered position pool, not across positions or among only your free agents. Weighted role = 0.65 carries + 1.5 targets per calendar week from prior records; role change compares the last two weeks with the preceding two. Role share and change use percentages / percentage points; zero share change may reflect inadequate share history. Prior 2-week PPR is the recorded total divided by two calendar weeks, not a games-played average. Missing records, injuries, depth charts, team assignment and real future availability are not resolved. A current bye can be monitored but is not a start. No drop is suggested.")

with e:
    st.subheader("Claim / drop comparison")
    st.caption("Assess immediate lineup value and possible future opportunity separately. Choose one player on your roster and one explicitly confirmed free agent at the same position. Supplemental evidence is not a fitted waiver score.")
    if free:
        pool=q[q.pid.isin(free)].merge(profiles,on=["season","week","pid","position"],suffixes=("","_profile"),validate="one_to_one")
        pool=pool.sort_values(["position","projection","name"],ascending=[True,False,True],na_position="last")
        st.markdown("**Confirmed free-agent scouting board**")
        columns={"name":"Player","position":"Pos","age":"Age","rank":"Pos rank","projection":"Baseline PPR","p90":"Research ceiling","chart_team":"Chart team","chart_rank":"Depth rank","chart_status":"Chart evidence","opp_prior2":"Recent opportunities / record","opp_change":"Opportunity change","records_prior2":"Recent records","week_12_opponent":"This week","week_13_opponent":"Next week","week_14_opponent":"Week after"}
        st.dataframe(pool[list(columns)].rename(columns=columns).round(1),hide_index=True,use_container_width=True)
        st.caption("No claim rank has been fitted to these new features. Sort and inspect the actual available pool; unknown values stay unknown.")
        with st.expander("Inspect a free-agent profile without selecting a drop"):
            fp=st.selectbox("Free agent to scout",free,format_func=labels.get,key=f"scout_free_{year}")
            scout=profiles[profiles.pid.eq(fp)].iloc[0]
            st.dataframe(pd.DataFrame({"Field":["Age at cutoff","Rookie season","Draft round","Draft pick","College","Height (in)","Weight (lb)","Chart team","Depth rank","Chart timestamp","Chart evidence","Recent two-week PPR per record","Prior 30+ point weeks","Prior 40+ point weeks"],"Value":["Unknown" if pd.isna(scout[k]) else str(scout[k]) for k in ["age","rookie_season","draft_round","draft_pick","college_name","height","weight","chart_team","chart_rank","chart_asof","chart_status","ppr_prior2","weekly30","weekly40"]]}),hide_index=True,use_container_width=True)
            recent=scouting["history"]
            recent=recent[recent.season.eq(year)&recent.pid.eq(fp)]
            st.dataframe(recent[["record_week","team","ppr","attempts","carries","targets","opportunities"]],hide_index=True,use_container_width=True)
            title,room=team_context(scouting,scout)
            st.markdown("**"+title+"**")
            st.dataframe(room,hide_index=True,use_container_width=True)
    if not own or not free:
        st.info("Mark your roster and confirmed free agents in Set league ownership.")
    else:
        owned=st.selectbox("Rostered player to keep or replace",own,format_func=labels.get,key=f"keep_{year}")
        arow=q[q.pid.eq(owned)].iloc[0]
        eligible=[i for i in free if q.loc[q.pid.eq(i),"position"].iloc[0]==arow.position]
        if not eligible:
            st.info("No confirmed free agent at the same position. No move suggested.")
        else:
            candidate=st.selectbox("Free-agent candidate",eligible,format_func=labels.get,key=f"claim_{year}_{owned}")
            result=comparison(q,profiles,owned,candidate)
            st.info(result["verdict"])
            def fmt(v):
                if pd.isna(v):return "Unknown"
                if isinstance(v,(int,float)):return f"{v:g}"
                return str(v)
            left=q[q.pid.eq(owned)].iloc[0];right=q[q.pid.eq(candidate)].iloc[0]
            x=profiles[profiles.pid.eq(owned)].iloc[0];y=profiles[profiles.pid.eq(candidate)].iloc[0]
            fields=[("Baseline PPR",left.projection,right.projection),("Research lower",left.p20,right.p20),("Research ceiling",left.p90,right.p90)]
            for title,k in [("Age at cutoff","age"),("NFL rookie season","rookie_season"),("NFL draft round","draft_round"),("NFL overall pick","draft_pick"),("College","college_name"),("Last recorded team","last_team"),("Dated chart team","chart_team"),("Position depth rank","chart_rank"),("Chart timestamp (UTC)","chart_asof"),("Chart evidence","chart_status"),("Scoring records: last 2 weeks","records_prior2"),("Scoring records: previous 2 weeks","records_prev2"),("PPR per recorded game: last 2 weeks","ppr_prior2"),("PPR per recorded game: previous 2 weeks","ppr_prev2"),("Carries per recorded game","carries_prior2"),("Targets per recorded game","targets_prior2"),("Pass attempts per recorded game","attempts_prior2"),("Opportunities: prior 2-week mean","opp_prior2"),("Opportunities: preceding 2-week mean","opp_prev2"),("Opportunity change (4 records required)","opp_change"),("Prior recorded 30+ point weeks","weekly30"),("Prior recorded 40+ point weeks","weekly40"),("Schedule team","schedule_team"),("Week 12 opponent","week_12_opponent"),("Week 13 opponent","week_13_opponent"),("Week 14 opponent","week_14_opponent"),("Schedule evidence","schedule_evidence")]:
                fields.append((title,x[k],y[k]))
            st.dataframe(pd.DataFrame({"Evidence":[r[0] for r in fields],f"KEEP · {left['name']}":[fmt(r[1]) for r in fields],f"CLAIM · {right['name']}":[fmt(r[2]) for r in fields]}),hide_index=True,use_container_width=True)
            st.caption("Opportunity = carries + targets + pass attempts per recorded game. Missing records are not zero; opportunity change is shown only when both two-week windows contain two records. Depth rank is a dated listing, not an injury or snap guarantee.")
            if result["deltas"]["projection"] is not None:
                st.metric("Claim minus keep: baseline PPR",f"{result['deltas']['projection']:+.1f}")
            if not result["verified_chart_match"]:
                st.warning("A dated matched depth chart is missing or unresolved. Treat any numerical gap as exploratory only.")
            if year==2024 and watch is not None:
                covered=watch[watch.pid.isin([owned,candidate])]
                if not covered.empty:
                    st.markdown("**Separate archived stash research**")
                    st.dataframe(covered[["pid","watch_rank","games2"]].assign(Player=lambda v:v.pid.map(labels)).drop(columns="pid"),hide_index=True,use_container_width=True)
            for nm,profile in [(left["name"],x),(right["name"],y)]:
                with st.expander(f"{nm} · recent game history and positional competition"):
                    hist=scouting["history"]
                    hist=hist[hist.season.eq(year)&hist.pid.eq(profile.pid)]
                    st.dataframe(hist[["record_week","team","ppr","attempts","carries","targets","opportunities"]],hide_index=True,use_container_width=True)
                    title,room=team_context(scouting,profile)
                    st.markdown("**"+title+"**")
                    st.dataframe(room,hide_index=True,use_container_width=True)
            st.caption("No automatic roster move, lineup lock, real ownership check, or promise of future outcomes. Same-position PPR comparison only; multi-position/league-specific roster optimization is not implemented.")
