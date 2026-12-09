"""V106: immutable, causal route decision diagnostics and invariants."""
from __future__ import annotations
from dataclasses import dataclass
from v73_faults import check_rooted_repair

@dataclass(frozen=True)
class RouteAudit:
    candidate_count:int
    structurally_valid:int
    stress_admissible:int
    selected:bool
    reason:str

def validate_route(net,battery,baseline,candidate):
    if candidate==baseline:return False,"unchanged"
    if not check_rooted_repair(net,candidate,battery):return False,"unrooted_or_cycle"
    changed=sum(candidate.get(i)!=baseline.get(i) for i in range(1,len(battery)))
    if changed!=1:return False,"not_one_parent_change"
    return True,"valid"
