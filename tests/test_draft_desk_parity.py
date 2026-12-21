"""Compare the outcome-free UI scoring to FI-DRAFT-005 on archived boards."""
from draft_desk import Desk,load_board,FORMATS
import fi_draft_decisions as d
import numpy as np
z=d.verified_inputs();x=z[z.season.eq(2025)]
checks=0
for fmt in FORMATS.values():
    b,rows,_=d.make_board(x,fmt);req=d.required(fmt);reps={f:d.replacement(b,fmt,f) for f in d.FIELDS}
    for seat in range(1,fmt["teams"]+1):
        desk=Desk(load_board(),fmt,seat);log=[]
        while len(log)<len(desk.order):
            available=desk.available(log);teams,counts,free=desk.state(log);owner=desk.order[len(log)]
            mask=np.array([i in free for i in range(len(b.ids))])
            stock=np.bincount(b.group[list(free)],minlength=len(req))
            candidates=[i for i in sorted(free) if d.legal(i,owner,counts,desk.rounds-len(teams[owner])-1,stock,req,fmt["flex"],b.group)]
            assert available==candidates
            if owner==desk.seat:
                for policy,field in [("market_value","market"),("blend_value","blend"),("ridge_value","ridge_history")]:
                    expected=d.choose_focal(policy,b,teams[owner],candidates[:2*fmt["teams"]],mask,req,fmt,reps,0)
                    ranked=desk.rankings(log,field)
                    actual=int(ranked[ranked.window].iloc[0].id)
                    assert actual==b.ids[expected],(fmt,seat,len(log),policy,actual,b.ids[expected])
                    checks+=1
                chosen=desk.index[int(desk.rankings(log,"market").query("window").iloc[0].id)]
            else:chosen=available[0]
            log=desk.add(log,desk.ids[chosen])
assert checks==516
print("EXACT_DRAFT_RULE_CHECKS",checks)
