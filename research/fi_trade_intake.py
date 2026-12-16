"""FI-TRADE-002 — read-only one-for-one proposed trade review.

Local user-reported complete skill rosters and explicit trade eligibility.
No platform actions, passwords, league IDs, claim of real acceptance, or
automatically archived personal inputs/results.
"""
import argparse
from dataclasses import replace
from pathlib import Path
import json
import numpy as np
import pandas as pd
import fi_acquisition as a
import fi_acquisition_intake as intake
import fi_waiver_capture as cap


def review(source,sched,h,verified,offer,asof):
    m=source["manifest"];t=cap.utc(asof)
    if offer.get("season")!=m["season"] or offer.get("week")!=m["week"]:raise ValueError("Wrong offer season/week")
    observed=cap.utc(offer["observed_at_utc"])
    if observed>t or t-observed>pd.Timedelta(hours=2) or observed>=cap.utc(m["pre_first_game_cutoff_utc"]):raise ValueError("Stale or post-cutoff trade info")
    if offer.get("trades_allowed") is not True:return dict(status="BLOCKED_TRADE_ELIGIBILITY_UNVERIFIED")
    if offer.get("full_skill_rosters_confirmed") is not True:raise ValueError("Complete RB/WR/TE rosters required on both sides")
    fn=offer["format"]
    if fn not in a.FORMATS:raise ValueError("Unsupported league format")
    base=a.FORMATS[fn]
    def roster(field):
        x=offer.get(field)
        if not isinstance(x,list) or any(not isinstance(i,int) or isinstance(i,bool) or i not in verified for i in x) or len(x)!=len(set(x)):
            raise ValueError("Missing or duplicate verified roster ID")
        return tuple(verified[i] for i in x)
    own=roster("own_espn_ids");peer=roster("peer_espn_ids")
    if set(own)&set(peer):raise ValueError("Duplicate ownership")
    f1={**base,"bench":len(own)-sum(base["required"].values())-base["flex"]}
    f2={**base,"bench":len(peer)-sum(base["required"].values())-base["flex"]}
    if not 0<=f1["bench"]<=8 or not 0<=f2["bench"]<=8:raise ValueError("Unsupported skill roster size")
    b=a.board(h,sched[sched.season.eq(m["season"])&sched.game_type.eq("REG")],m["week"],base)
    if not a.legal(own,b,f1) or not a.legal(peer,b,f2):raise ValueError("Incoming rosters cannot fill required slots")
    protected=offer.get("protected_own_espn_ids",[])
    if not isinstance(protected,list) or any(not isinstance(i,int) or isinstance(i,bool) or i not in offer["own_espn_ids"] for i in protected):
        raise ValueError("Invalid protected player")
    give=offer.get("give_espn_id");receive=offer.get("receive_espn_id")
    if not isinstance(give,int) or isinstance(give,bool) or not isinstance(receive,int) or isinstance(receive,bool) or give not in offer["own_espn_ids"] or receive not in offer["peer_espn_ids"]:
        raise ValueError("Offer ownership mismatch")
    if give in protected:return dict(status="BLOCKED_PROTECTED_PLAYER")
    g=verified[give];r=verified[receive]
    after1=tuple(i for i in own if i!=g)+(r,)
    after2=tuple(i for i in peer if i!=r)+(g,)
    if not a.legal(after1,b,f1) or not a.legal(after2,b,f2):return dict(status="BLOCKED_POSITIONAL_REQUIREMENTS")
    variants={"base":b,"recent":replace(b,proj=np.maximum(b.recent,0)),"prior4":replace(b,proj=np.maximum(b.prior,0)),"opportunity":replace(b,proj=np.maximum(b.opp,0))}
    deltas={}
    for k,x in variants.items():
        pre1=a.roster_utility(own,x,f1);post1=a.roster_utility(after1,x,f1)
        pre2=a.roster_utility(peer,x,f2);post2=a.roster_utility(after2,x,f2)
        deltas[k]=dict(own_normal=post1[0]-pre1[0],own_depth=post1[1]-pre1[1],own_utility=post1[2]-pre1[2],
                        peer_normal=post2[0]-pre2[0],peer_utility=post2[2]-pre2[2])
    q=deltas["base"];worst=min(v["own_utility"] for v in deltas.values())
    warnings=[]
    if worst<1:warnings.append("NOT_ROBUST_ACROSS_FORECAST_ASSUMPTIONS")
    if q["peer_utility"]>q["own_utility"]:warnings.append("COUNTERPARTY_PROJECTED_TO_GAIN_MORE")
    if q["peer_utility"]<1:warnings.append("COUNTERPARTY_MUTUAL_BENEFIT_PROXY_NOT_MET")
    if q["own_utility"]<1:warnings.append("OWN_BASE_UTILITY_THRESHOLD_NOT_MET")
    def info(i,roster,fmt):
        return dict(player_id=b.ids[i],name=b.names[i],position=b.positions[i],
                    projected_starter_weeks=sum(i in a.lineup(roster,b,fmt,j) for j in range(3)))
    return dict(status="REVIEW_OFFER_RESEARCH_ONLY" if q["own_utility"]>=1 else "HOLD_RESEARCH_ONLY",
        format=fn,give=info(g,own,f1),receive=info(r,after1,f1),own_skill_bench=f1["bench"],peer_skill_bench=f2["bench"],
        forecast_sensitivities=deltas,worst_own_utility_gain=worst,warnings=warnings,
        limitations=["User-reported rosters and trade eligibility; no platform verification or transaction execution.",
                     "Skill only, frozen experimental projections and assumed depth stress, no trade price/acceptance model, no injuries, keeper or package-trade costs.",
                     "Robustness warning is diagnostic, not automatic veto; historical guard sacrificed more profitable trades than it prevented harmful trades."])


def main():
    p=argparse.ArgumentParser();p.add_argument("--artifact",type=Path,required=True);p.add_argument("--offer",type=Path,required=True);p.add_argument("--out",type=Path,required=True)
    args=p.parse_args();t=cap.now()
    s,sc,h,v,diag=intake.verified_board(args.artifact,t)
    res=review(s,sc,h,v,json.loads(args.offer.read_text()),t)
    out=dict(experiment="FI-TRADE-002",source=diag,review=res)
    args.out.parent.mkdir(parents=True,exist_ok=True);args.out.write_text(json.dumps(out,indent=2,allow_nan=False))
    print(json.dumps(out,allow_nan=False))

if __name__=="__main__":main()
