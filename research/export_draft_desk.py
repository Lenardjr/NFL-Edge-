"""Recreate the frozen outcome-free artifact using verified original ADP/role artifacts."""
import hashlib
from pathlib import Path
import fi_draft_decisions as d
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from draft_desk import FIELDS,SHA256
z=d.verified_inputs()
q=z[z.season.eq(2025)][list(FIELDS)].sort_values(["adp","player_id"])
assert len(q)==206
path=Path("draft-desk-2025-rebuilt.csv")
q.to_csv(path,index=False)
print("rows",len(q),"sha256",hashlib.sha256(path.read_bytes()).hexdigest(),"frozen",SHA256)
# Floating text may differ with dependency versions. Compare numeric content if SHA differs.
