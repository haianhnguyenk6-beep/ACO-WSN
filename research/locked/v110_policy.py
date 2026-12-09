"""V110: V105 + audited local ACO alternatives + causal QoS recovery.

Versions: V106 diagnostics; V107 local pheromone exploration;
V108 prospective stress shield; V109 feedback wake; V110 integrated policy.
Comparisons and deployment are governed separately by v110_benchmark.
"""
from __future__ import annotations
from dataclasses import dataclass
from copy import deepcopy
from v105_joint_aco import V105Config,CausalReserveJointACO
from v106_diagnostics import RouteAudit
from v107_explorer import neighbors
from v108_stress_guard import check_candidate
from v109_duty import recovery_awake

@dataclass(frozen=True)
class V110Config(V105Config):
    v110_max_neighbors:int=6
    v110_min_mean_energy_gain:float=.0003
    v110_max_worst_stress_energy:float=1.
    v110_feedback_drop:float=.065

class AuditedJointACO(CausalReserveJointACO):
    def __init__(self,seed,config=None,*risks):
        super().__init__(seed,config or V110Config(),*risks)
        self.v110_attempts=0
        self.v110_valid=0
        self.v110_safe=0
        self.v110_accepted=0
        self.v110_feedback_wakes=0
        self.v110_audits=[]

    def guard_duty(self,net,battery,tree,history,proposed_awake,already_counted=False):
        awake,info=super().guard_duty(net,battery,tree,history,proposed_awake,already_counted)
        alive={i for i in range(1,len(battery)) if battery[i]>1e-12}
        final,triggered=recovery_awake(awake,alive,self.observed_service,
                                  self.config.v110_feedback_drop)
        woke=final-set(awake)
        if woke:
            for i in woke:
                n=self.slept_counts.get(i,0)
                if n<=1:self.slept_counts.pop(i,None)
                else:self.slept_counts[i]=n-1
                self.sleep_streak[i]=0
                self.sleep_debt[i]=0.
            self.wake_interventions+=1
            self.early_wake_rounds+=1
            self.v110_feedback_wakes+=len(woke)
            info['v95_woken_count']=info.get('v95_woken_count',0)+len(woke)
            info['v96_early_wake']=True
            info['v95_wake_interventions_total']=self.wake_interventions
        info['v110_feedback_woken']=len(woke)
        info['v110_feedback_triggered']=triggered
        return final,info

    def choose_guarded(self,net,battery,history,baseline,model,calibration,round_idx,
                       observed_faults=frozenset(),service_history=()):
        tree,info,awake=super().choose_guarded(net,battery,history,baseline,model,
                                           calibration,round_idx,observed_faults,service_history)
        if info.get('accepted'):
            self.v110_audits.append({'round':round_idx,'origin':'v105','status':'accepted'})
            return tree,info,awake
        # V105 can veto a route; seek a *different*, one-edge, physical alternative.
        if round_idx-self.last_accept<self.config.route_cooldown:
            return tree,info,awake
        candidates=neighbors(net,battery,baseline,self.pheromone,self.config.v110_max_neighbors)
        self.v110_attempts+=len(candidates)
        self.v110_valid+=len(candidates)
        best=None
        for score,node,parent,alternative in candidates:
            ok,detail=check_candidate(net,battery,baseline,alternative,awake,history,
                self.config.v110_min_mean_energy_gain,self.config.v110_max_worst_stress_energy)
            if not ok:continue
            self.v110_safe+=1
            if best is None or (detail['mean_ratio'],score,node,parent)<best[0]:
                best=((detail['mean_ratio'],score,node,parent),alternative,detail,node,parent)
        status='no_safe_candidate'
        if best is not None:
            _,candidate,detail,node,parent=best
            self.last_accept=round_idx
            # Reward solely the chosen valid edge; never reward a rejected route.
            for e in tuple(self.pheromone):self.pheromone[e]=max(.5,self.pheromone[e]*(1-self.config.pheromone_evaporation))
            e=(node,parent);self.pheromone[e]=min(3.,self.pheromone.get(e,1.)+self.config.pheromone_reward)
            self.v110_accepted+=1
            self.v101_accepted_routes+=1
            self.v101_accept_log.append({'round':round_idx,'node':node,'parent':parent,
                                          'origin':'v110_local_pheromone','energy_ratio':detail['mean_ratio']})
            self.v110_audits.append({'round':round_idx,'candidate_count':len(candidates),
                         'safe_count':self.v110_safe,'status':'accepted','detail':detail})
            return candidate,{**info,'accepted':True,'changed_nodes':1,
                       'reason':'v110_local_aco_safe_rewire','v110_route_guard':'accepted',
                       'v110_stress_mean_ratio':detail['mean_ratio']},awake
        self.v110_audits.append({'round':round_idx,'candidate_count':len(candidates),
                                 'status':status})
        return baseline,{**info,'accepted':False,'changed_nodes':0,
                         'v110_route_guard':status},awake
