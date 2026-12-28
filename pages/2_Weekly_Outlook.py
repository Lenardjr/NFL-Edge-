"""Historical prototype. No present-day player recommendations."""
import streamlit as st
import pandas as pd
from weekly_board import load_board, annotated, alternatives, POSITIONS
from waiver_hub import load_watchlist, free_watchlist

st.set_page_config(page_title="Weekly Outlook | The Corporation",layout="wide",page_icon="🏈")
st.title("The Corporation · Weekly Outlook")
st.caption("Historical rehearsal · 2024 Week 12 · Full PPR")
st.warning("Research preview, not a live player ranking. All estimates use information available before the archived week, but current roster/availability is not independently verified. Points and ranges are conditional on a recorded scoring performance, not an assurance of playing. No 2026 or 2027 recommendations.")
try: raw=load_board()
except Exception as e:
    st.error(f"Unable to verify the historical snapshot: {e}");st.stop()
st.caption(f"Archive decision cutoff: {raw.cutoff.iloc[0]} · QB, RB, WR and TE only · {len(raw)} known players")
labels={r.pid:f"{r.name} · {r.position} · {r.team if pd.notna(r.team) else 'team unverified'}" for r in raw.itertuples()}
options=sorted(labels,key=lambda p:(labels[p].lower(),p))
with st.expander("Set league ownership",expanded=True):
    st.caption("Mark the players in your roster, opponent's roster, and actual available pool for this rehearsal. Leaving someone unassigned does NOT mean they are available. No real league connection.")
    c1,c2=st.columns(2);own=c1.multiselect("Your roster",options,format_func=labels.get)
    opp=c2.multiselect("Opponent's roster",options,format_func=labels.get)
    free=c1.multiselect("Confirmed free agents",options,format_func=labels.get)
    other=c2.multiselect("Other rostered players",options,format_func=labels.get)
try:q=annotated(raw,own,opp,free,other)
except ValueError as e:
    st.error(str(e));st.stop()
c1,c2,c3,c4=st.columns(4)
c1.metric("Ranked players",int(q.projection.notna().sum()))
c2.metric("Need status / history check",int(q.projection.isna().sum()))
c3.metric("Confirmed free agents",len(free))
c4.metric("Opponent players",len(opp))

a,b,c,d=st.tabs(["NFL player board","My matchup","Start this week","Stash / monitor"])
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
        watch=load_watchlist(raw)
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
