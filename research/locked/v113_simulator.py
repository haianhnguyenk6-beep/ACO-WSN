"""V101 successor: paired fault-injection evaluation against real V69 reroute-after-observed-fault.

Simulator knows exogenous future events; the two policies see ONLY failed nodes
already observed. Packet attempts are revealed after each routing decision.
"""
from __future__ import annotations
from collections import Counter,defaultdict
import statistics
from v68_core import make_network,edge_tx,RX
from v69_policy import decide
from v69_data import HISTORY,source_paths
from v70_stream import make_trace,STREAM_SCENARIOS
from v73_faults import FAULT_MODES,fault_schedule,physical_reachable,affected_sources,check_rooted_repair
from v73_repair import FaultRepairACO,RepairConfig
from v74_balancer import SinkAwareACO,SinkConfig,sink_neighbors
from v75_scheduler import CriticalRelayScheduler,CriticalConfig
from v76_lifetime import LifetimeAwareACO,LifetimeConfig
from v77_service import ServiceConstrainedACO,ServiceConfig
from v78_recovery import RobustAdaptiveRecovery,RecoveryConfig
from v79_explorer import RecoveryAwareExplorer, ExplorationConfig
from v81_rotation import RiskConstrainedRelayRotation
from v82_stability import ServiceStabilityRotation
from v83_reliability import ReliabilityConstrainedACO
from v84_conditional import ConditionalReliabilityACO
from v85_generator import ContextAwareACO
from v86_service_gain import PredictiveServiceGainACO
from v87_multihorizon import MultiHorizonACO
from v88_energy_service import EnergyServiceACO
from v89_service_first import ServiceFirstParetoACO
from v90_lifetime import AdaptiveLifetimeACO
from v91_generalization import GeneralizationAwareACO
from v93_coverage import CoverageAwareACO,sensing_masks,coverage_of,coverage_snapshot,rooted_alive_nodes
from v94_activation import JointCoverageActivationACO,SENSING_COST_MJ,activation_footprint
from v95_service_guard import ServiceConstrainedActivationACO
from v96_reactivation import ServiceSafeReactivationACO
from v97_predictive_qos import PredictiveTrafficQoSACO
from v98_multiagent import QoSMultiAgentACO
from v99_energy_qos import EnergyBudgetQoSACO
from v101_capstone import CapstoneSafeACO
from v102_robust_qos import CausalRobustACO
from v105_joint_aco import CausalReserveJointACO
from v113_policy import CausalEfficiencyACO
from v100_joint_final import JointFinalACO
from v92_density import DensityNormalizedACO,fixed_area_network,balanced_attempt_trace,LOAD_REGIMES,geometry_diagnostics
from v80_safe_pareto import CalibratedParetoShield

ROUNDS=44

def simulate(seed,traffic,fault_mode,arm,model,calibration,rounds=ROUNDS,repair_cfg=None,
             _schedule_override=None, risk_calibration=None, stability_calibration=None, reliability_calibration=None, conditional_calibration=None,candidate_calibration=None,service_gain_calibration=None,multihorizon_calibration=None,energy_service_calibration=None,service_first_calibration=None,lifetime_calibration=None,side=5,load_regime="per_sensor"):
    if traffic not in STREAM_SCENARIOS:raise ValueError('Unknown traffic scenario')
    if fault_mode not in FAULT_MODES:raise ValueError('Unknown relay fault scenario')
    if arm not in ('v69_reactive','v73_repair_shadow','v74_sink_aware_shadow','v75_critical_scheduler_shadow','v76_lifetime_shadow','v77_service_shadow','v78_robust_recovery_shadow','v79_recovery_explorer_shadow','v80_calibrated_pareto_shadow','v81_relay_rotation_shadow','v82_service_stability_shadow','v83_reliability_shadow','v84_conditional_shadow','v85_context_aco_shadow','v86_service_gain_shadow','v87_multihorizon_shadow','v88_energy_service_shadow','v89_service_first_shadow','v90_lifetime_shadow','v91_generalization_shadow','v92_density_shadow','v93_coverage_shadow','v94_joint_activation_shadow','v95_service_guard_shadow','v96_safe_reactivation_shadow','v97_predictive_qos_shadow','v98_multiagent_qos_shadow','v99_energy_qos_shadow','v100_joint_final_shadow','v101_capstone_shadow','v102_robust_qos_shadow','v105_joint_shadow','v110_joint_shadow'):raise ValueError('Unsupported policy')
    net=fixed_area_network(seed,side=side)
    if load_regime not in LOAD_REGIMES:raise ValueError("Unknown load regime")
    battery=net.batteries.copy()
    hidden=balanced_attempt_trace(make_trace(seed,len(battery),traffic,rounds,rounds//2),seed,side,load_regime)
    # Deliberate private environment variable, never passed into policy.
    schedule=(fault_schedule(net,seed,fault_mode,rounds) if _schedule_override is None
              else {int(t):tuple(v) for t,v in _schedule_override.items()})
    if any(t<0 or t>=rounds for t in schedule):raise ValueError('Event outside simulation')
    first_fault=min(schedule) if schedule else rounds//3
    actual_failed=set();history_base=hidden[:HISTORY]
    completed=[];planner=(CausalEfficiencyACO(seed,repair_cfg,conditional_calibration,candidate_calibration,service_gain_calibration,multihorizon_calibration,energy_service_calibration,service_first_calibration,lifetime_calibration) if arm=='v110_joint_shadow' else CausalReserveJointACO(seed,repair_cfg,conditional_calibration,candidate_calibration,service_gain_calibration,multihorizon_calibration,energy_service_calibration,service_first_calibration,lifetime_calibration) if arm=='v105_joint_shadow' else CausalRobustACO(seed,repair_cfg,conditional_calibration,candidate_calibration,service_gain_calibration,multihorizon_calibration,energy_service_calibration,service_first_calibration,lifetime_calibration) if arm=='v102_robust_qos_shadow' else CapstoneSafeACO(seed,repair_cfg,conditional_calibration,candidate_calibration,service_gain_calibration,multihorizon_calibration,energy_service_calibration,service_first_calibration,lifetime_calibration) if arm=='v101_capstone_shadow' else JointFinalACO(seed,repair_cfg,conditional_calibration,candidate_calibration,service_gain_calibration,multihorizon_calibration,energy_service_calibration,service_first_calibration,lifetime_calibration) if arm=='v100_joint_final_shadow'
            else EnergyBudgetQoSACO(seed,repair_cfg,conditional_calibration,candidate_calibration,service_gain_calibration,multihorizon_calibration,energy_service_calibration,service_first_calibration,lifetime_calibration) if arm=='v99_energy_qos_shadow'
            else QoSMultiAgentACO(seed,repair_cfg,conditional_calibration,candidate_calibration,service_gain_calibration,multihorizon_calibration,energy_service_calibration,service_first_calibration,lifetime_calibration) if arm=='v98_multiagent_qos_shadow'
            else PredictiveTrafficQoSACO(seed,repair_cfg,conditional_calibration,candidate_calibration,service_gain_calibration,multihorizon_calibration,energy_service_calibration,service_first_calibration,lifetime_calibration) if arm=='v97_predictive_qos_shadow'
            else ServiceSafeReactivationACO(seed,repair_cfg,conditional_calibration,candidate_calibration,service_gain_calibration,multihorizon_calibration,energy_service_calibration,service_first_calibration,lifetime_calibration) if arm=='v96_safe_reactivation_shadow'
            else ServiceConstrainedActivationACO(seed,repair_cfg,conditional_calibration,candidate_calibration,service_gain_calibration,multihorizon_calibration,energy_service_calibration,service_first_calibration,lifetime_calibration) if arm=='v95_service_guard_shadow'
            else JointCoverageActivationACO(seed,repair_cfg,conditional_calibration,candidate_calibration,service_gain_calibration,multihorizon_calibration,energy_service_calibration,service_first_calibration,lifetime_calibration) if arm=='v94_joint_activation_shadow'
            else CoverageAwareACO(seed,repair_cfg,conditional_calibration,candidate_calibration,service_gain_calibration,multihorizon_calibration,energy_service_calibration,service_first_calibration,lifetime_calibration) if arm=='v93_coverage_shadow'
            else DensityNormalizedACO(seed,repair_cfg,conditional_calibration,candidate_calibration,service_gain_calibration,multihorizon_calibration,energy_service_calibration,service_first_calibration,lifetime_calibration) if arm=='v92_density_shadow'
            else GeneralizationAwareACO(seed,repair_cfg,conditional_calibration,candidate_calibration,service_gain_calibration,multihorizon_calibration,energy_service_calibration,service_first_calibration,lifetime_calibration) if arm=='v91_generalization_shadow'
            else AdaptiveLifetimeACO(seed,repair_cfg,conditional_calibration,candidate_calibration,service_gain_calibration,multihorizon_calibration,energy_service_calibration,service_first_calibration,lifetime_calibration) if arm=='v90_lifetime_shadow'
            else ServiceFirstParetoACO(seed,repair_cfg,conditional_calibration,candidate_calibration,service_gain_calibration,multihorizon_calibration,energy_service_calibration,service_first_calibration) if arm=='v89_service_first_shadow'
            else EnergyServiceACO(seed,repair_cfg,conditional_calibration,candidate_calibration,service_gain_calibration,multihorizon_calibration,energy_service_calibration) if arm=='v88_energy_service_shadow'
            else MultiHorizonACO(seed,repair_cfg,conditional_calibration,candidate_calibration,service_gain_calibration,multihorizon_calibration) if arm=='v87_multihorizon_shadow'
            else PredictiveServiceGainACO(seed,repair_cfg,conditional_calibration,candidate_calibration,service_gain_calibration) if arm=='v86_service_gain_shadow'
            else ContextAwareACO(seed,repair_cfg,conditional_calibration,candidate_calibration) if arm=='v85_context_aco_shadow'
            else ConditionalReliabilityACO(seed,repair_cfg,risk_calibration,stability_calibration,reliability_calibration,conditional_calibration) if arm=='v84_conditional_shadow'
            else ReliabilityConstrainedACO(seed,repair_cfg,risk_calibration,stability_calibration,reliability_calibration) if arm=='v83_reliability_shadow'
            else ServiceStabilityRotation(seed,repair_cfg,risk_calibration,stability_calibration) if arm=='v82_service_stability_shadow'
            else RiskConstrainedRelayRotation(seed,repair_cfg,risk_calibration) if arm=='v81_relay_rotation_shadow'
            else CalibratedParetoShield(seed,repair_cfg,risk_calibration) if arm=='v80_calibrated_pareto_shadow'
            else RecoveryAwareExplorer(seed,repair_cfg) if arm=='v79_recovery_explorer_shadow'
            else RobustAdaptiveRecovery(seed,repair_cfg) if arm=='v78_robust_recovery_shadow'
            else ServiceConstrainedACO(seed,repair_cfg) if arm=='v77_service_shadow'
            else LifetimeAwareACO(seed,repair_cfg) if arm=='v76_lifetime_shadow'
            else CriticalRelayScheduler(seed,repair_cfg) if arm=='v75_critical_scheduler_shadow'
            else SinkAwareACO(seed,repair_cfg) if arm=='v74_sink_aware_shadow'
            else FaultRepairACO(seed,repair_cfg))
    stats={'generated':0,'delivered':0,'energy_mj':0.,'post_attempted':0,'post_delivered':0,
           'post_energy_mj':0.,'rounds_at_least_75pct':0,'post_rounds_at_least_75pct':0}
    first_low_service=None;first_dead=None;changes=accept_rounds=search_rounds=0
    decisions=[];trace=[];events=[];recovery_count=0;post_connected_nodes=[]
    last_tree={};decision_reasons=Counter();low_streak=0;first_three_low=None; sink_relay_alive_trace=[]
    good_streak=0;longest_good_streak=0;post_good_streak=0;longest_post_good_streak=0
    completed_service=[]
    masks,area_count=sensing_masks(net)
    reference_connected_cover=coverage_of(masks,range(1,len(battery)),area_count)
    coverage_trace=[];post_cov=[];post_conn_cov=[]
    post_joint_service75=0;post_connected_cov75_rounds=0;post_sensing_cov75_rounds=0
    first_three_joint_low=None;joint_low_streak=0
    post_service_60=post_service_90=post_service_auc=0
    duty_sleep_rounds=duty_awake_rounds=suppressed_attempts=post_suppressed_attempts=0
    duty_trace=[]
    for t in range(rounds):
        newly=set(schedule.get(t,()))
        # Fault is observed at start of the round, before policy acts.
        previous_tree=last_tree.copy()
        if newly:
            if newly & actual_failed:raise ValueError('Duplicate failure in private schedule')
            actual_failed.update(newly)
            for i in newly:battery[i]=0.
        history=(history_base+completed)[-HISTORY:]
        baseline,_=decide(net,battery,history,model,calibration,seed*1009+t)
        if not check_rooted_repair(net,baseline,battery):
            raise AssertionError('V69 did not connect all physically reachable nodes')
        awake=frozenset(i for i in range(1,len(battery)) if battery[i]>1e-12)
        tree=baseline;info={'accepted':False,'changed_nodes':0,'reason':'v69_reactive_baseline',
                             'alternatives':0,'pareto_candidates':0}
        if arm=='v73_repair_shadow' and actual_failed:
            # A new fault forces a repair search; later periodic search is precommitted.
            trigger=bool(newly) or ((t-first_fault)%planner.config.retry_interval==0)
            if trigger:
                tree,info=planner.choose(net,battery,history,baseline,model,calibration,t,
                                          frozenset(actual_failed))
                search_rounds+=1
        if arm in ('v74_sink_aware_shadow','v75_critical_scheduler_shadow','v76_lifetime_shadow','v77_service_shadow','v78_robust_recovery_shadow','v79_recovery_explorer_shadow','v80_calibrated_pareto_shadow','v81_relay_rotation_shadow','v82_service_stability_shadow','v83_reliability_shadow','v84_conditional_shadow','v85_context_aco_shadow','v86_service_gain_shadow','v87_multihorizon_shadow','v88_energy_service_shadow','v89_service_first_shadow','v90_lifetime_shadow','v91_generalization_shadow','v92_density_shadow','v93_coverage_shadow','v94_joint_activation_shadow','v95_service_guard_shadow','v96_safe_reactivation_shadow','v97_predictive_qos_shadow','v98_multiagent_qos_shadow','v99_energy_qos_shadow','v100_joint_final_shadow','v101_capstone_shadow','v102_robust_qos_shadow','v105_joint_shadow','v110_joint_shadow'):
            trigger=bool(newly) or t%planner.config.retry_interval==0
            if trigger:
                if arm in ('v95_service_guard_shadow','v96_safe_reactivation_shadow','v97_predictive_qos_shadow','v98_multiagent_qos_shadow','v99_energy_qos_shadow','v100_joint_final_shadow','v101_capstone_shadow','v102_robust_qos_shadow','v105_joint_shadow','v110_joint_shadow'):
                    tree,info,awake=planner.choose_guarded(net,battery,history,baseline,model,calibration,t,
                         frozenset(actual_failed),tuple(planner.observed_service))
                elif arm=='v94_joint_activation_shadow':
                    tree,info,awake=planner.choose_joint(net,battery,history,baseline,model,calibration,t,
                         frozenset(actual_failed),tuple(completed_service))
                elif arm in ('v78_robust_recovery_shadow','v79_recovery_explorer_shadow','v80_calibrated_pareto_shadow','v81_relay_rotation_shadow','v82_service_stability_shadow','v83_reliability_shadow','v84_conditional_shadow','v85_context_aco_shadow','v86_service_gain_shadow','v87_multihorizon_shadow','v88_energy_service_shadow','v89_service_first_shadow','v90_lifetime_shadow','v91_generalization_shadow','v92_density_shadow','v93_coverage_shadow','v94_joint_activation_shadow'):
                    tree,info=planner.choose(net,battery,history,baseline,model,calibration,t,
                                             frozenset(actual_failed),tuple(completed_service))
                else:
                    tree,info=planner.choose(net,battery,history,baseline,model,calibration,t,
                                             frozenset(actual_failed))
                search_rounds+=1
        if arm in ('v95_service_guard_shadow','v96_safe_reactivation_shadow','v97_predictive_qos_shadow','v98_multiagent_qos_shadow','v99_energy_qos_shadow','v100_joint_final_shadow','v101_capstone_shadow','v102_robust_qos_shadow','v105_joint_shadow','v110_joint_shadow') and not trigger:
            awake,guard_info=planner.schedule_guarded(net,battery,tree,history)
            info={**info,**guard_info}
        if arm=='v94_joint_activation_shadow' and not trigger:
            from v94_activation import candidate_duty_plan
            duty=candidate_duty_plan(net,battery,tree,history,planner.config,planner.slept_counts,(masks,area_count))
            awake=duty['awake']
            for i in duty['sleeping']:planner.slept_counts[i]=planner.slept_counts.get(i,0)+1
        assert check_rooted_repair(net,tree,battery)
        changed=sum(tree.get(i)!=baseline.get(i) for i in range(1,len(battery)))
        if changed!=info['changed_nodes'] or bool(changed)!=bool(info['accepted']):
            raise AssertionError('Phantom policy route changes')
        changes+=changed;accept_rounds+=bool(changed)
        decision_reasons[info['reason']]+=1
        # Fault recovery is observable after the event, not a policy forecast.
        if newly:
            affected=affected_sources(previous_tree,newly)
            restored=[i for i in affected if i not in actual_failed and i in tree]
            recovery_count+=len(restored)
            events.append({'round':t+1,'failed_nodes':sorted(newly),'affected_sources_before_fault':len(affected),
                           'restored_sources_via_current_graph':len(restored),
                           'physically_reachable_after_event':len(physical_reachable(net,battery))-1})
        row=hidden[HISTORY+t]  # Reveal ONLY AFTER policy routing decision.
        paths=source_paths(net,tree)
        total_attempts=sum(row[1:]);delivered=0;energy=0.
        sleeping_offered=sum(row[i] for i in range(1,len(battery)) if i not in awake and battery[i]>1e-12)
        for i in range(1,len(battery)):
            if row[i]!=1 or i not in awake:continue
            if battery[i]<=1e-12 or i not in paths:continue
            debit=defaultdict(float)
            for u,v in paths[i]:
                debit[u]+=edge_tx(net.edges[u][v])
                if v!=0:debit[v]+=RX
            feasible=all(battery[u]+1e-12>=cost for u,cost in debit.items())
            for u,cost in debit.items():
                consumed=min(battery[u],cost)
                battery[u]-=consumed
                energy+=consumed
            if feasible:delivered+=1
        # Fixed additional sensing cost for awake nodes. Same accounting
        # across ALL comparison arms, separate from historical V93 physics.
        sensing_energy=0.
        for i in awake:
            if battery[i]>1e-12:
                debit=min(SENSING_COST_MJ,battery[i]);battery[i]-=debit
                sensing_energy+=debit
        energy+=sensing_energy
        duty_sleep_rounds+=sum(battery[i]>1e-12 and i not in awake for i in range(1,len(battery)))
        duty_awake_rounds+=len(awake)
        suppressed_attempts+=sleeping_offered
        if t>=first_fault:post_suppressed_attempts+=sleeping_offered
        # Only awake-source attempts are observable to the V94 policy.
        # Sleeping-source latent requests are retained solely by the evaluator.
        completed.append([row[i] if i==0 or i in awake else 0 for i in range(len(row))] if arm in ('v94_joint_activation_shadow','v95_service_guard_shadow','v96_safe_reactivation_shadow','v97_predictive_qos_shadow','v98_multiagent_qos_shadow','v99_energy_qos_shadow','v100_joint_final_shadow','v101_capstone_shadow','v102_robust_qos_shadow','v105_joint_shadow','v110_joint_shadow') else row)
        stats['generated']+=total_attempts;stats['delivered']+=delivered;stats['energy_mj']+=energy
        if t>=first_fault:
            stats['post_attempted']+=total_attempts
            stats['post_delivered']+=delivered
            stats['post_energy_mj']+=energy
        ratio=delivered/max(1,total_attempts)
        if arm in ('v95_service_guard_shadow','v96_safe_reactivation_shadow','v97_predictive_qos_shadow','v98_multiagent_qos_shadow','v99_energy_qos_shadow','v100_joint_final_shadow','v101_capstone_shadow','v102_robust_qos_shadow','v105_joint_shadow','v110_joint_shadow'):
            observed_row=completed[-1]
            planner.observe(awake,observed_row,delivered)
        completed_service.append(ratio)
        if t>=first_fault:
            post_service_60+=int(ratio>=.60)
            post_service_90+=int(ratio>=.90)
            post_service_auc+=int(ratio>=.60)+int(ratio>=.75)+int(ratio>=.90)
        if ratio>=.75:
            good_streak+=1
            if t>=first_fault:post_good_streak+=1
            stats['rounds_at_least_75pct']+=1
            if t>=first_fault:stats['post_rounds_at_least_75pct']+=1
        else:
            good_streak=0;post_good_streak=0
            if first_low_service is None and total_attempts: first_low_service=t+1
        longest_good_streak=max(longest_good_streak,good_streak)
        longest_post_good_streak=max(longest_post_good_streak,post_good_streak)
        low_streak = 0 if ratio >= .75 else low_streak+1
        if low_streak>=3 and first_three_low is None:first_three_low=t+1
        alive=sum(x>1e-12 for x in battery[1:])
        if first_dead is None and alive<len(battery)-1-len(actual_failed):first_dead=t+1
        reachable=len(physical_reachable(net,battery))-1
        if t>=first_fault:post_connected_nodes.append(reachable)
        actually_awake={i for i in awake if battery[i]>1e-12}
        sensing_rooted=rooted_alive_nodes(net,tree,battery)
        coverage,connected_coverage=activation_footprint(masks,area_count,actually_awake,sensing_rooted)
        coverage_trace.append({'round':t+1,'sensing':coverage,'connected':connected_coverage})
        duty_trace.append({'round':t+1,'awake':len(actually_awake),'relay_only':len([i for i in range(1,len(battery)) if battery[i]>1e-12 and i not in actually_awake]),'withheld_packets':sleeping_offered,'sensing_cost_mj':round(sensing_energy,6)})
        # Coverage continuity is measured against initial geometry coverage;
        # service continuity also requires >=75% *actual packet delivery*.
        cov_ok=connected_coverage>=0.75*reference_connected_cover
        joint_ok=cov_ok and ratio>=.75
        joint_low_streak=0 if joint_ok else joint_low_streak+1
        if joint_low_streak>=3 and first_three_joint_low is None:first_three_joint_low=t+1
        if t>=first_fault:
            post_cov.append(coverage);post_conn_cov.append(connected_coverage)
            post_connected_cov75_rounds+=int(cov_ok)
            post_sensing_cov75_rounds+=int(coverage>=.75*reference_connected_cover)
            post_joint_service75+=int(joint_ok)
        sink_relay_alive_trace.append(sum(battery[i]>1e-12 for i in sink_neighbors(net)))
        decisions.append({'round':t+1,'observed_failed_nodes':sorted(actual_failed),
                          'accepted':bool(changed),'changed_nodes_vs_v69':changed,
                          'v94_awake_nodes':len(actually_awake),'v94_relay_only':duty_trace[-1]['relay_only'],
                          'v94_projected_offered_fraction':info.get('v94_projected_offered_fraction'),
                          'v95_feedback_ready':info.get('v95_feedback_ready'),
                          'v95_recent_service_estimate':info.get('v95_recent_service_estimate'),
                          'v95_predicted_suppression_fraction':info.get('v95_predicted_suppression_fraction'),
                          'v95_woken_count':info.get('v95_woken_count'),
                          'v96_guard_reason':info.get('v96_guard_reason'),
                          'v97_predicted_wake_count':info.get('v97_predicted_wake_count'),
                          'v97_forecast_suppression_fraction':info.get('v97_forecast_suppression_fraction'),
                          'v97_qos_proactive_wake':info.get('v97_qos_proactive_wake'),
                          'v98_qos_veto':info.get('v98_qos_veto'),
                          'v98_candidate_sleep':info.get('v98_candidate_sleep'),
                          'v98_admitted_sleep':info.get('v98_admitted_sleep'),
                          'v98_coordinator_wakes':info.get('v98_coordinator_wakes'),
                          'v99_energy_budget_veto':info.get('v99_energy_budget_veto'),
                          'v99_energy_budget_loss_used':info.get('v99_energy_budget_loss_used'),
                          'v99_energy_budget_admitted':info.get('v99_energy_budget_admitted'),
                          'v96_early_wake':info.get('v96_early_wake'),
                          'v96_upper_suppression_fraction':info.get('v96_upper_suppression_fraction'),
                          'reason':info['reason'],'v92_guard_pass':info.get('v92_guard_pass'),'v92_normalized_energy_ratio':info.get('v92_normalized_energy_ratio'),'v93_guard_pass':info.get('v93_guard_pass'),'v93_min_projected_coverage_gain':info.get('v93_min_projected_coverage_gain'),'v92_cv_delta':info.get('v92_cv_delta'),'alternatives':info.get('alternatives',0),
                          'pareto_candidates':info.get('pareto_candidates',0),
                          'worst_virtual_fraction_loss':info.get('worst_virtual_fraction_loss'),
                          'calibrated_budget':info.get('calibrated_budget'),
                          'predicted_critical_ttd_before':info.get('predicted_critical_ttd_before'),
                          'predicted_critical_ttd_after':info.get('predicted_critical_ttd_after'),
                          'predicted_service_gain_rounds':info.get('predicted_service_gain_rounds'),
                          'source_proposer':info.get('source_proposer'),
                          'surrogate_service_delta':info.get('surrogate_service_delta'),
                          'calibrated_service_budget':info.get('calibrated_service_budget'),
                          'recent_low_service_fraction':info.get('recent_low_service_fraction'),
                          'observed_context':info.get('observed_context'),
                          'candidate_generation_mode':info.get('candidate_generation_mode'),
                          'predicted_energy_gain':info.get('predicted_energy_gain'),
                          'projected_observed_service_gain':info.get('projected_observed_service_gain'),
                          'conditional_joint_risk':info.get('conditional_joint_risk'),
                          'extra_virtual_relay_loss':info.get('extra_virtual_relay_loss'),
                          'calibrated_virtual_risk_cap':info.get('calibrated_virtual_risk_cap'),
                          'projected_worst_service_loss':info.get('projected_worst_service_loss'),
                          'predicted_worst_service_loss_rounds':info.get('predicted_worst_service_loss_rounds'),
                          'predicted_stress_delivery_ratio':info.get('predicted_stress_delivery_ratio'),
                          'predicted_first_collapse_gain':info.get('predicted_first_collapse_gain'),
                          'horizon_predictions':info.get('horizon_predictions'),
                          'stress_energy_ratios':info.get('stress_energy_ratios'),
                          'worst_stress_energy_ratio':info.get('worst_stress_energy_ratio'),
                          'predicted_near_sink_peak_pressure_gain':info.get('predicted_near_sink_peak_pressure_gain'),
                          'recent_service_debt':info.get('recent_service_debt'),
                          'trailing_low_service':info.get('trailing_low_service',0)})
        trace.append({'round':t+1,'attempted':total_attempts,'delivered':delivered,
                      'energy_mj':round(energy,6),'withheld_packets':sleeping_offered,
                      'awake_sensors':len(actually_awake),'relay_only_sensors':duty_trace[-1]['relay_only'],'alive':alive,'physically_reachable':reachable,
                      'fault_events_now':sorted(newly),'route_changes_vs_v69':changed,
                      'sink_neighbor_alive':sink_relay_alive_trace[-1], 'sensing_coverage':coverage,'connected_coverage':connected_coverage})
        last_tree=tree.copy()
    stats['energy_mj']=round(stats['energy_mj'],6)
    stats['post_energy_mj']=round(stats['post_energy_mj'],6)
    return {'seed':seed,'duty_sensing_mj_per_awake_round':SENSING_COST_MJ,
       'awake_sensor_rounds':duty_awake_rounds,'sleep_sensor_rounds':duty_sleep_rounds,
       'withheld_offered_packets':suppressed_attempts,'post_withheld_offered_packets':post_suppressed_attempts,
       'duty_trace':duty_trace,
       'v95_observed_service_trace':planner.observed_service if arm in ('v95_service_guard_shadow','v96_safe_reactivation_shadow','v97_predictive_qos_shadow','v98_multiagent_qos_shadow','v99_energy_qos_shadow','v100_joint_final_shadow','v101_capstone_shadow','v102_robust_qos_shadow','v105_joint_shadow','v110_joint_shadow') else [],
       'v95_wake_interventions':planner.wake_interventions if arm in ('v95_service_guard_shadow','v96_safe_reactivation_shadow','v97_predictive_qos_shadow','v98_multiagent_qos_shadow','v99_energy_qos_shadow','v100_joint_final_shadow','v101_capstone_shadow','v102_robust_qos_shadow','v105_joint_shadow','v110_joint_shadow') else 0,
       'v96_early_wake_rounds':planner.early_wake_rounds if arm in ('v96_safe_reactivation_shadow','v97_predictive_qos_shadow','v98_multiagent_qos_shadow','v99_energy_qos_shadow','v100_joint_final_shadow','v101_capstone_shadow','v102_robust_qos_shadow','v105_joint_shadow','v110_joint_shadow') else 0,
       'v96_uncertainty_wakes':planner.uncertainty_wakes if arm in ('v96_safe_reactivation_shadow','v97_predictive_qos_shadow','v98_multiagent_qos_shadow','v99_energy_qos_shadow','v100_joint_final_shadow','v101_capstone_shadow','v102_robust_qos_shadow','v105_joint_shadow','v110_joint_shadow') else 0,
       'v96_feedback_guard_rejects':planner.guard_rejects if arm in ('v96_safe_reactivation_shadow','v97_predictive_qos_shadow','v98_multiagent_qos_shadow','v99_energy_qos_shadow','v100_joint_final_shadow','v101_capstone_shadow','v102_robust_qos_shadow','v105_joint_shadow','v110_joint_shadow') else 0,
       'v97_predictive_wakes':planner.predicted_wake_count if arm in ('v97_predictive_qos_shadow','v98_multiagent_qos_shadow','v99_energy_qos_shadow','v100_joint_final_shadow','v101_capstone_shadow','v102_robust_qos_shadow','v105_joint_shadow','v110_joint_shadow') else 0,
       'v97_qos_guard_rounds':planner.predictive_guard_rounds if arm in ('v97_predictive_qos_shadow','v98_multiagent_qos_shadow','v99_energy_qos_shadow','v100_joint_final_shadow','v101_capstone_shadow','v102_robust_qos_shadow','v105_joint_shadow','v110_joint_shadow') else 0,
       'v98_arbiter_wakes':planner.arbiter_wakes if arm in ('v98_multiagent_qos_shadow','v99_energy_qos_shadow','v100_joint_final_shadow','v101_capstone_shadow','v102_robust_qos_shadow','v105_joint_shadow','v110_joint_shadow') else 0,
       'v98_arbiter_rounds':planner.arbiter_rounds if arm in ('v98_multiagent_qos_shadow','v99_energy_qos_shadow','v100_joint_final_shadow','v101_capstone_shadow','v102_robust_qos_shadow','v105_joint_shadow','v110_joint_shadow') else 0,
       'v98_duty_proposals':planner.arbiter_duty_proposals if arm in ('v98_multiagent_qos_shadow','v99_energy_qos_shadow','v100_joint_final_shadow','v101_capstone_shadow','v102_robust_qos_shadow','v105_joint_shadow','v110_joint_shadow') else 0,
       'v98_arbiter_reasons':planner.arbiter_reasons if arm in ('v98_multiagent_qos_shadow','v99_energy_qos_shadow','v100_joint_final_shadow','v101_capstone_shadow','v102_robust_qos_shadow','v105_joint_shadow','v110_joint_shadow') else {},
       'v99_energy_budget_admits':planner.energy_budget_admits if arm in ('v99_energy_qos_shadow','v100_joint_final_shadow','v101_capstone_shadow','v102_robust_qos_shadow','v105_joint_shadow','v110_joint_shadow') else 0,
       'v99_energy_budget_rejects':planner.energy_budget_rejects if arm in ('v99_energy_qos_shadow','v100_joint_final_shadow','v101_capstone_shadow','v102_robust_qos_shadow','v105_joint_shadow','v110_joint_shadow') else 0,
       'v99_energy_budget_expected_saving_mj':round(planner.energy_budget_expected_saving_mj,7) if arm in ('v99_energy_qos_shadow','v100_joint_final_shadow','v101_capstone_shadow','v102_robust_qos_shadow','v105_joint_shadow','v110_joint_shadow') else 0.,
       'v100_joint_route_accepts':planner.v100_route_accepts if arm in ('v100_joint_final_shadow','v101_capstone_shadow','v102_robust_qos_shadow','v105_joint_shadow','v110_joint_shadow') else 0,
       'v100_joint_candidate_evals':planner.v100_joint_candidates if arm in ('v100_joint_final_shadow','v101_capstone_shadow','v102_robust_qos_shadow','v105_joint_shadow','v110_joint_shadow') else 0,
       'v100_joint_accepted_routes':planner.v100_joint_accepted if arm in ('v100_joint_final_shadow','v101_capstone_shadow','v102_robust_qos_shadow','v105_joint_shadow','v110_joint_shadow') else [],
       'v101_safe_route_accepts':getattr(planner,'v101_accepted_routes',0),
       'v101_route_vetos':getattr(planner,'v101_vetoed_routes',0),
       'v101_candidate_evals':getattr(planner,'v101_evaluated_candidates',0),
       'v101_duty_veto_rounds':getattr(planner,'v101_duty_veto_rounds',0),
       'v101_awake_only_guards':getattr(planner,'v101_awake_only_guards',0),
       'v101_route_log':getattr(planner,'v101_accept_log',[]),
       'v102_stress_vetoes':getattr(planner,'v102_stress_vetoes',0),
       'v102_early_wake_events':getattr(planner,'v102_early_wake_events',0),
       'v102_stress_accepted':getattr(planner,'v102_stress_accepted',0),
       'v110_accepted':getattr(planner,'v110_accepted',0),
       'v110_attempts':getattr(planner,'v110_attempts',0),
       'v110_valid':getattr(planner,'v110_valid',0),
       'v110_safe':getattr(planner,'v110_safe',0),
       'v110_feedback_wakes':getattr(planner,'v110_feedback_wakes',0),
       'v110_audits':getattr(planner,'v110_audits',[]),
       'v111_isolated_sleeps':getattr(planner,'v111_isolated_sleeps',0),
       'v111_reserve_accepted':getattr(planner,'v111_reserve_accepted',0),
       'v111_reserve_checks':getattr(planner,'v111_reserve_checks',0),
       'v105_route_vetoes':getattr(planner,'v105_route_vetoes',0),
       'v105_routes_admitted':getattr(planner,'v105_routes_admitted',0),
       'v105_qos_awake_rounds':getattr(planner,'v105_qos_awake_rounds',0),
       'v105_additional_wakes':getattr(planner,'v105_additional_wakes',0),
       'coverage_area_side':4.0,'coverage_radius':0.82,'coverage_resolution':41,'initial_geometry_coverage':reference_connected_cover,'side':side,'load_regime':load_regime,'geometry':geometry_diagnostics(net),'traffic':traffic,'fault_mode':fault_mode,'arm':arm,
       'rounds':rounds,'fault_count':len(actual_failed),'fault_events':events,
       'fault_first_round':first_fault+1 if schedule else None,
       'generated':stats['generated'],'delivered':stats['delivered'],
       'energy_mj':stats['energy_mj'],'mj_packet':round(stats['energy_mj']/max(1,stats['delivered']),6),
       'post_attempted':stats['post_attempted'],'post_delivered':stats['post_delivered'],
       'post_energy_mj':stats['post_energy_mj'],
       'post_mj_packet':round(stats['post_energy_mj']/max(1,stats['post_delivered']),6),
       'alive_end':sum(x>1e-12 for x in battery[1:]),
       'connected_end':len(physical_reachable(net,battery))-1,
       'mean_post_connected':round(statistics.mean(post_connected_nodes),5),
       'service_rounds_75':stats['rounds_at_least_75pct'],
       'post_service_rounds_75':stats['post_rounds_at_least_75pct'],
       'post_service_rounds_60':post_service_60,
       'post_service_rounds_90':post_service_90,
       'post_service_auc':post_service_auc,
       'mean_post_sensing_coverage':round(statistics.mean(post_cov),7),
       'mean_post_connected_coverage':round(statistics.mean(post_conn_cov),7),
       'post_rounds_connected_coverage_75':post_connected_cov75_rounds,
       'post_rounds_sensing_coverage_75':post_sensing_cov75_rounds,
       'post_joint_service_coverage_75':post_joint_service75,
       'first_three_joint_collapse_round':first_three_joint_low if first_three_joint_low is not None else rounds+1,
       'coverage_trace':coverage_trace,
       'first_low_service_round':first_low_service,'first_three_low_service_round':first_three_low if first_three_low is not None else rounds+1,
       'first_energy_death_round':first_dead,
       'longest_good_service_streak':longest_good_streak,
       'longest_post_good_service_streak':longest_post_good_streak,
       'sink_neighbor_alive_end':sink_relay_alive_trace[-1],
       'sink_neighbor_alive_mean':round(statistics.mean(sink_relay_alive_trace),5),
       'restored_sources_at_events':recovery_count,
       'repair_search_rounds':search_rounds,'accepted_rounds':accept_rounds,
       'changed_parent_nodes':changes,'decisions':decisions,'trace':trace,
       'decision_counts':dict(decision_reasons)}


def compare(seeds,model,calibration,rounds=ROUNDS,repair_cfg=None):
    rows=[]
    for idx,seed in enumerate(seeds):
        traffic=STREAM_SCENARIOS[idx%len(STREAM_SCENARIOS)]
        faults=FAULT_MODES[idx%len(FAULT_MODES)]
        b=simulate(seed,traffic,faults,'v69_reactive',model,calibration,rounds)
        c=simulate(seed,traffic,faults,'v74_sink_aware_shadow',model,calibration,rounds,repair_cfg)
        assert b['generated']==c['generated'] and b['post_attempted']==c['post_attempted']
        assert b['fault_events'][0]['failed_nodes'] == c['fault_events'][0]['failed_nodes'] if b['fault_events'] else not c['fault_events']
        row={'seed':seed,'traffic':traffic,'fault_mode':faults,'fault_count':c['fault_count']}
        for key in ('delivered','mj_packet','post_delivered','post_mj_packet','alive_end','connected_end',
                    'service_rounds_75','post_service_rounds_75','mean_post_connected',
                    'restored_sources_at_events','sink_neighbor_alive_end','sink_neighbor_alive_mean','first_three_low_service_round'):
            row['v69_'+key]=b[key];row['v74_'+key]=c[key]
        row.update({'v74_changed_parent_nodes':c['changed_parent_nodes'],
             'v74_accepted_rounds':c['accepted_rounds'],'v74_search_rounds':c['repair_search_rounds']})
        rows.append(row)
    f=[r for r in rows if r['fault_count']>0]
    avg=lambda rs,key:round(statistics.mean(r[key] for r in rs),6) if rs else 0.
    result={'topologies':len(rows),'fault_topologies':len(f),'no_fault_topologies':len(rows)-len(f),
       'rounds':rounds,'true_policy_changes':sum(r['v74_accepted_rounds'] for r in rows),
       'topologies_with_changes':sum(r['v74_accepted_rounds']>0 for r in rows),
       'changed_parents_total':sum(r['v74_changed_parent_nodes'] for r in rows),
       'repair_search_rounds':sum(r['v74_search_rounds'] for r in rows),
       'fault_post_delivery_nonworse_pairs':sum(r['v74_post_delivered']>=r['v69_post_delivered'] for r in f),
       'fault_post_energy_nonworse_pairs':sum(r['v74_post_mj_packet']<=r['v69_post_mj_packet'] for r in f),
       'fault_alive_nonworse_pairs':sum(r['v74_alive_end']>=r['v69_alive_end'] for r in f),
       'fault_service_nonworse_pairs':sum(r['v74_post_service_rounds_75']>=r['v69_post_service_rounds_75'] for r in f)}
    for group,rs in [('all',rows),('fault',f)]:
        for col in ('delivered','mj_packet','post_delivered','post_mj_packet','alive_end','connected_end',
                    'service_rounds_75','post_service_rounds_75','mean_post_connected',
                    'restored_sources_at_events','sink_neighbor_alive_end','sink_neighbor_alive_mean','first_three_low_service_round'):
            for arm in ('v69','v74'):
                result[f'avg_{group}_{arm}_{col}']=avg(rs,f'{arm}_{col}')
    result['rows']=rows
    return result
