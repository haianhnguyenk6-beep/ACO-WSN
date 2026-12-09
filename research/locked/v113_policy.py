"""V113: no packet withholding from currently root-reachable sensors.

Use safe periodic sensor-off only for disconnected living sensors (radio remains
available, though no physical path to sink exists); count *all* latent attempts.
Reserve-aware ACO is confined to a single, near-energy-tied parent change per
small topology after sufficient observations. Baseline physics stays unchanged.
"""
from dataclasses import dataclass
from v111_policy import SafeSpareACO,V111Config
from v110_policy import AuditedJointACO
from v69_data import observed_rates

@dataclass(frozen=True)
class V113Config(V111Config):
    max_route_total_cost_ratio:float=1.000025
    max_route_per_path_ratio:float=1.025
    min_relay_reserve_gain:float=.00004
    route_alternatives:int=200
    route_warmup:int=8
    route_limit:int=1
    route_max_side:int=4
    isolated_sleep_period:int=3
    isolated_max_per_round:int=1

class CausalEfficiencyACO(SafeSpareACO):
    def __init__(self,seed,config=None,*risks):
        super().__init__(seed,config or V113Config(),*risks)
        self.v113_rooted_restorations=0

    def guard_duty(self,net,battery,tree,history,proposed_awake,already_counted=False):
        # Call V110 supervisor to preserve its service/feedback bookkeeping;
        # then explicitly veto any source-off for a currently deliverable node.
        candidate,info=AuditedJointACO.guard_duty(self,net,battery,tree,history,proposed_awake,already_counted)
        alive={i for i in range(1,len(battery)) if battery[i]>1e-12}
        connected=alive & set(tree)
        restored=connected-set(candidate)
        if restored:
            for i in restored:
                n=self.slept_counts.get(i,0)
                if n<=1:self.slept_counts.pop(i,None)
                else:self.slept_counts[i]=n-1
                self.sleep_streak[i]=0;self.sleep_debt[i]=0.
            self.v113_rooted_restorations+=len(restored)
            self.wake_interventions+=1
            self.early_wake_rounds+=1
        # Every connected active sensor stays awake. Disconnect-aware standby
        # is limited by cadence, and never peeks at hidden offered demand.
        chosen=set(alive)
        standbys=[]
        if self._duty_round%self.config.isolated_sleep_period==0:
            absent=alive-set(tree)
            standbys=sorted(absent,key=lambda i:(observed_rates(history,len(battery))[i],i))[:self.config.isolated_max_per_round]
            chosen-=set(standbys)
            for i in standbys:self.slept_counts[i]=self.slept_counts.get(i,0)+1
            self.v111_isolated_sleeps+=len(standbys)
            if standbys:self.v111_isolated_log.append((self._duty_round,tuple(standbys)))
        info.update({'v113_reachable_restored':len(restored),'v113_standby':len(standbys),
                     'v111_isolated_sleep':len(standbys)})
        return frozenset(chosen),info

    def choose_guarded(self,net,battery,history,baseline,model,calibration,round_idx,
                       observed_faults=frozenset(),service_history=()):
        # Change route only if workload is modest and enough observations exist.
        if (len(battery)-1>self.config.route_max_side**2 or
            round_idx<self.config.route_warmup or self.v111_reserve_accepted>=self.config.route_limit):
            return AuditedJointACO.choose_guarded(self,net,battery,history,baseline,model,calibration,
                                                  round_idx,observed_faults,service_history)
        return super().choose_guarded(net,battery,history,baseline,model,calibration,round_idx,
                                      observed_faults,service_history)
