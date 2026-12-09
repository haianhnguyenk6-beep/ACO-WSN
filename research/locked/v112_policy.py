"""V112: conservative one-per-topology reserve route, plus causal disconnected-standby duty."""
from dataclasses import dataclass
from v111_policy import V111Config,SafeSpareACO
from v110_policy import AuditedJointACO

@dataclass(frozen=True)
class V112Config(V111Config):
    max_route_total_cost_ratio:float=1.000025
    max_route_per_path_ratio:float=1.03
    min_relay_reserve_gain:float=.00004
    route_alternatives:int=200
    route_warmup:int=8
    route_limit:int=1
    isolated_sleep_period:int=5

class ConservativeACO(SafeSpareACO):
    def __init__(self,seed,config=None,*risk):
        super().__init__(seed,config or V112Config(),*risk)

    def choose_guarded(self,net,battery,history,baseline,model,calibration,round_idx,
                       observed_faults=frozenset(),service_history=()):
        if round_idx < self.config.route_warmup or self.v111_reserve_accepted>=self.config.route_limit:
            return AuditedJointACO.choose_guarded(self,net,battery,history,baseline,model,calibration,round_idx,
                                                   observed_faults,service_history)
        return super().choose_guarded(net,battery,history,baseline,model,calibration,round_idx,
                                      observed_faults,service_history)
