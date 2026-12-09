# 57-slide speaker notes

## 01 — COURSE PROJECT REPORT · ARTIFICIAL INTELLIGENCE

Good morning, lecturers and classmates. Our group presents three ACO policies for sensor deployment ensuring both coverage and connectivity, together with the optional Greedy and Hill Climbing extensions. The layout follows the multipath-routing reference PDF, while the content follows our own project.

## 02 — Three parts of the presentation

Part I: 3–37. Part II: 38–42. Part III: 43–56. Slide 57: closing.

## 03 — Why optimize coverage and connectivity together?

1. Introduction and algorithm explanation
Present: Why optimize coverage and connectivity together?. Explain the symbols, walk through the example where applicable, and summarize the main takeaway. Illustrative numbers are not benchmark results; the experimental tables follow the original group slides.

## 04 — Research questions and scope

Present: Research questions and scope. Explain the symbols, walk through the example where applicable, and summarize the main takeaway. Illustrative numbers are not benchmark results; the experimental tables follow the original group slides.

## 05 — Foundational literature and its role in the project

Present: Foundational literature and its role in the project. Explain the symbols, walk through the example where applicable, and summarize the main takeaway. Illustrative numbers are not benchmark results; the experimental tables follow the original group slides.

## 06 — What does one ant represent in our problem?

Present: What does one ant represent in our problem?. Explain the symbols, walk through the example where applicable, and summarize the main takeaway. Illustrative numbers are not benchmark results; the experimental tables follow the original group slides.

## 07 — Three methods: definitions and roles in WSN

Introduce the three concepts before the formulas. ACO searches for a tree using pheromone; Greedy builds a source set using marginal gain; Hill Climbing modifies an existing solution. Greedy can make short-sighted choices, and HC may stop at a local optimum. Both are optional extensions to each ACO policy.

## 08 — Graph, source set and relays

Present: Graph, source set and relays. Explain the symbols, walk through the example where applicable, and summarize the main takeaway. Illustrative numbers are not benchmark results; the experimental tables follow the original group slides.

## 09 — Visualizing sensing sources, relays and the Sink

A and B sense; R forwards only. Disabling sensing at R does not disable its radio.

## 10 — Coverage and connected coverage formulas

Present: Coverage and connected coverage formulas. Explain the symbols, walk through the example where applicable, and summarize the main takeaway. Illustrative numbers are not benchmark results; the experimental tables follow the original group slides.

## 11 — Whiteboard example: 45 + 40 cells does not equal 85

Present: Whiteboard example: 45 + 40 cells does not equal 85. Explain the symbols, walk through the example where applicable, and summarize the main takeaway. Illustrative numbers are not benchmark results; the experimental tables follow the original group slides.

## 12 — From the 1,312-cell grid to connected coverage

Example: 1,000 sensed cells, 900 connected cells. Disconnected-only coverage is excluded.

## 13 — Classical ACO: transition probability

Present: Classical ACO: transition probability. Explain the symbols, walk through the example where applicable, and summarize the main takeaway. Illustrative numbers are not benchmark results; the experimental tables follow the original group slides.

## 14 — Classical ACO: evaporation and reinforcement

Present: Classical ACO: evaporation and reinforcement. Explain the symbols, walk through the example where applicable, and summarize the main takeaway. Illustrative numbers are not benchmark results; the experimental tables follow the original group slides.

## 15 — Intel ACO: candidate edge weights

Present: Intel ACO: candidate edge weights. Explain the symbols, walk through the example where applicable, and summarize the main takeaway. Illustrative numbers are not benchmark results; the experimental tables follow the original group slides.

## 16 — How do pheromone and PDR affect edge weights?

Set f=1 and noise=1 to isolate the effects. Compare lower weights, not roulette probabilities.

## 17 — Tree evaluation: hop cost and reliability

Present: Tree evaluation: hop cost and reliability. Explain the symbols, walk through the example where applicable, and summarize the main takeaway. Illustrative numbers are not benchmark results; the experimental tables follow the original group slides.

## 18 — Worked example: comparing candidate trees

For simplicity compare one source, f=1 and c=1.4. Other contributions are held constant. A: 0.2597+0.392; B: 0.1158+0.07.

## 19 — Intel ACO: implemented pheromone update

Present: Intel ACO: implemented pheromone update. Explain the symbols, walk through the example where applicable, and summarize the main takeaway. Illustrative numbers are not benchmark results; the experimental tables follow the original group slides.

## 20 — Three consecutive pheromone-learning iterations

Both start at τ0=1. Edge A wins the first two iterations; B wins the third. Evaporate before adding 1.3.

## 21 — Three ACO policies: key differences

Present: Three ACO policies: key differences. Explain the symbols, walk through the example where applicable, and summarize the main takeaway. Illustrative numbers are not benchmark results; the experimental tables follow the original group slides.

## 22 — Synthetic: how the three ACO policies react to failure

Causal means using current and past observations, not future failure information. These are not multipath-routing policies.

## 23 — Relative coverage targets of the two policies

Present: Relative coverage targets of the two policies. Explain the symbols, walk through the example where applicable, and summarize the main takeaway. Illustrative numbers are not benchmark results; the experimental tables follow the original group slides.

## 24 — Greedy source selection: cost formulas

Present: Greedy source selection: cost formulas. Explain the symbols, walk through the example where applicable, and summarize the main takeaway. Illustrative numbers are not benchmark results; the experimental tables follow the original group slides.

## 25 — Source cost: hop count and voltage

B has 5 hops and 2.4 V, so Efficiency penalizes it more strongly. This is selection cost, not mJ.

## 26 — What is Greedy? Formula and source-selection principle

Greedy selects the locally best option at each step rather than enumerating every subset. Intel considers reachable sources. Each score is new cells times jitter divided by source cost and attainable-union size. ξ ranges from 0.93 to 1.07. B is slightly better, so pick B first, update the covered union and recompute A’s gain. Stop at the target or when candidates are exhausted.

## 27 — What does Greedy look like step by step?

Present: What does Greedy look like step by step?. Explain the symbols, walk through the example where applicable, and summarize the main takeaway. Illustrative numbers are not benchmark results; the experimental tables follow the original group slides.

## 28 — Greedy: recalculate uncovered cells after each selection

100 cells, A={1..50}, B={21..65}, C={66..100}, equal costs. A first, then C because B adds only 15. Add B if the 96% target applies.

## 29 — What is Hill Climbing? Local solution refinement

Hill Climbing is local search. Its name refers to moving toward a better objective; when minimizing energy, we move downhill in E. Intel neighbors are source removals or swaps. Choose the best feasible improvement that preserves initial and target coverage, at least 95% of initial expected delivery, and strictly lowers energy. Repeat up to 20 steps; local optima are possible. Synthetic uses a different move: change a tree parent while retaining the sensing schedule.

## 30 — Expected energy function for Intel HC

Present: Expected energy function for Intel HC. Explain the symbols, walk through the example where applicable, and summarize the main takeaway. Illustrative numbers are not benchmark results; the experimental tables follow the original group slides.

## 31 — Hill Climbing: why not select the cheapest solution?

Present: Hill Climbing: why not select the cheapest solution?. Explain the symbols, walk through the example where applicable, and summarize the main takeaway. Illustrative numbers are not benchmark results; the experimental tables follow the original group slides.

## 32 — Hill Climbing: remove a redundant source

Assume A and B cover 96 cells; C is redundant and has a small expected delivery contribution. Delivery decreases from 20 to 19.4, above 19.

## 33 — Synthetic Hill Climbing: local parent reassignment

Present: Synthetic Hill Climbing: local parent reassignment. Explain the symbols, walk through the example where applicable, and summarize the main takeaway. Illustrative numbers are not benchmark results; the experimental tables follow the original group slides.

## 34 — Synthetic HC: worked example of a parent change

Present: Synthetic HC: worked example of a parent change. Explain the symbols, walk through the example where applicable, and summarize the main takeaway. Illustrative numbers are not benchmark results; the experimental tables follow the original group slides.

## 35 — Synthetic HC: when must a parent change be rejected?

Numbers are illustrative. Even when energy decreases, cycles, battery overload or loss of connectivity invalidate a candidate.

## 36 — Energy and two packet-delivery denominators

Present: Energy and two packet-delivery denominators. Explain the symbols, walk through the example where applicable, and summarize the main takeaway. Illustrative numbers are not benchmark results; the experimental tables follow the original group slides.

## 37 — References — algorithm foundations

Equations/parameters and simulation results belong to the project; papers provide context, not reproduced results.
[8] Akyildiz et al. (2002) — Wireless sensor networks: a survey — 10.1016/S1389-1286(01)00302-4: Slides 3–12: WSN architecture, sources, relays, sink and energy limits.
[1] Dorigo, Birattari & Stützle (2006) — Ant colony optimization — 10.1109/MCI.2006.329691: Slides 13–20: pheromone, heuristic, evaporation and reinforcement; Intel weights are project-specific.
[2] Xuxun Liu (2012) — Sensor Deployment of Wireless Sensor Networks Based on Ant Colony Optimization with Three Classes of Ant Transitions — 10.1109/LCOMM.2012.090312.120977: Slides 8–12, 21–25: coverage/connectivity objective; no reproduction of three ant transitions.
[5] Kurian, Onuorah & Ammari (2024) — Optimizing Coverage in Wireless Sensor Networks: A Binary Ant Colony Algorithm with Hill Climbing — 10.3390/app14030960: Slides 26–35: sensor-subset optimization and HC motivation; project Greedy/HC is independent.

## 38 — Experimental design: two separate branches

2. Experimental demonstration
Present: Experimental design: two separate branches. Explain the symbols, walk through the example where applicable, and summarize the main takeaway. Illustrative numbers are not benchmark results; the experimental tables follow the original group slides.

## 39 — Combined pipeline: how Intel and Synthetic differ

Four clicks: ACO → Greedy → HC → simulation.
The two branches do not use the same HC move. Intel: ACO finds a tree, optional Greedy selects sources, HC removes/swaps sources, then the relay awake set is determined. Synthetic: ACO sets the tree and policy schedule; optional Greedy preserves connected coverage and ≥95% predicted demand; HC changes parents while retaining the chosen sensing schedule. A disabled switch skips its extension. Intel 2×2 OFF/OFF differs from original-policy mode.

Intel — short-term simulation

T ← ACO(G, policy)
R ← reachable sources
S ← Greedy(R) if ON; else S ← R (2×2)
If HC ON: S ← HC_sources(S,T)
A ← S ∪ relay(T,S)
Simulate 24 rounds.

Synthetic — each round

(T,S) ← ACO policy
If Greedy ON: reselect S
If HC ON: try a parent change
Accept only if constraints hold
Keep sensing schedule; update simulation
Use no future information.

Original Intel mode uses its own source-selection rules; it is not equivalent to 2×2 OFF/OFF.

## 40 — Shared example: Greedy + HC across the three ACO policies

This is a shared teaching example, not a run result. A covers cells 1–55, B 56–90, and C and D both 91–100. With equal costs, Greedy selects A then B. Reactive and Reserve have not reached 96%, so add C; Efficiency already exceeds 87% and stops. HC can try swapping C for D only if E decreases and expected coverage/delivery constraints are preserved; an improvement is not guaranteed. Intel 2×2 OFF/OFF uses all reachable sources. Original Reserve and Efficiency already include source selection.
Embedded 20-second educational animation; no original simulator execution. A/B/C/D example from slide 39; D assumed 0.1 predicted packets, other sources 1 each. Offline HTML computes toy selection and replays saved results.

## 41 — Live demo: browser / Embedded

Run START_FOR_ALL.bat. Embedded requires one-time catalog registration and insertion on Windows. HTTP browser mode is a real live fallback. Continue to references (42), then results (43).

## 42 — References — experimental demonstration

Equations/parameters and simulation results belong to the project; papers provide context, not reproduced results.
[3] Intel Berkeley Lab (2004) — Intel Lab Data (54 motes; measured connectivity) — https://db.csail.mit.edu/labdata/labdata.html: Slides 38–41: measured coordinates/connectivity of 54 motes; 48/54-mote trials are simulations.
[5] Kurian, Onuorah & Ammari (2024) — Optimizing Coverage in Wireless Sensor Networks: A Binary Ant Colony Algorithm with Hill Climbing — 10.3390/app14030960: Slides 39–40: hybrid search and local improvement; no imported paper results.
[6] Tawfeek et al. (2025) — Improving energy efficiency and routing reliability in wireless sensor networks using modified ant colony optimization — 10.1186/s13638-025-02449-w: Slides 38–41: energy-aware routing and reliability motivation; project cost model differs.
[7] Rahul Priyadarshi (2025) — Efficient node deployment for enhancing coverage and connectivity in Wireless Sensor Networks — 10.1038/s41598-025-14252-0: Slides 38–41: coverage, connectivity and energy trade-offs; PSO is not a demo baseline.

## 43 — Experimental example: HC with Reserve Joint ACO

3. Results and discussion
Present: Experimental example: HC with Reserve Joint ACO. Explain the symbols, walk through the example where applicable, and summarize the main takeaway. Illustrative numbers are not benchmark results; the experimental tables follow the original group slides.

## 44 — Original Intel results: energy and service

Present: Original Intel results: energy and service. Explain the symbols, walk through the example where applicable, and summarize the main takeaway. Illustrative numbers are not benchmark results; the experimental tables follow the original group slides.

## 45 — Reactive ACO: integration and four-mode results

Reactive ACO, Intel 2×2 branch: ACO tree; all reachable sources if G OFF. G ON: 96% H; add sources by Score. HC: remove/swap; keep coverage & ≥95% expected delivery. The four configurations use the same experimental setting; OFF/OFF is the all-reachable-source baseline, not the original selective policy. HC checks initial/target coverage, at least 95% of initial expected delivery, and strictly lower energy. Values come from original slide 52; savings are (Eoff−Eon)/Eoff. Lower energy is not equivalent to better service.

## 46 — Causal Reserve Joint ACO: integration and four-mode results

Causal Reserve Joint ACO, Intel 2×2 branch: Reliability-aware tree; original mode selects sources. G ON: 96% H; moderate hop/voltage penalty. HC: refine the selected set while retaining coverage. The four configurations use the same experimental setting; OFF/OFF is the all-reachable-source baseline, not the original selective policy. HC checks initial/target coverage, at least 95% of initial expected delivery, and strictly lower energy. Values come from original slide 52; savings are (Eoff−Eon)/Eoff. Lower energy is not equivalent to better service.

## 47 — Causal Efficiency ACO: integration and four-mode results

Causal Efficiency ACO, Intel 2×2 branch: Reliability-aware tree; original mode selects a subset. G ON: 87% H; stronger hop/voltage penalty. HC: lower E further if coverage/delivery hold. The four configurations use the same experimental setting; OFF/OFF is the all-reachable-source baseline, not the original selective policy. HC checks initial/target coverage, at least 95% of initial expected delivery, and strictly lower energy. Values come from original slide 52; savings are (Eoff−Eon)/Eoff. Lower energy is not equivalent to better service.

## 48 — Intel 2×2: what changes with Greedy and HC?

Present: Intel 2×2: what changes with Greedy and HC?. Explain the symbols, walk through the example where applicable, and summarize the main takeaway. Illustrative numbers are not benchmark results; the experimental tables follow the original group slides.

## 49 — Combining Greedy and HC: Intel energy results

Present: Combining Greedy and HC: Intel energy results. Explain the symbols, walk through the example where applicable, and summarize the main takeaway. Illustrative numbers are not benchmark results; the experimental tables follow the original group slides.

## 50 — Read energy savings alongside demand served

Relative energy savings use each ACO’s OFF/OFF baseline. Demand loss is in percentage points, not relative percent.

## 51 — Intel 2×2: additional test on 54 motes

Present: Intel 2×2: additional test on 54 motes. Explain the symbols, walk through the example where applicable, and summarize the main takeaway. Illustrative numbers are not benchmark results; the experimental tables follow the original group slides.

## 52 — Synthetic 2×2: results for all 12 configurations

Present: Synthetic 2×2: results for all 12 configurations. Explain the symbols, walk through the example where applicable, and summarize the main takeaway. Illustrative numbers are not benchmark results; the experimental tables follow the original group slides.

## 53 — Trade-off: later first node death may not mean longer service

Present: Trade-off: later first node death may not mean longer service. Explain the symbols, walk through the example where applicable, and summarize the main takeaway. Illustrative numbers are not benchmark results; the experimental tables follow the original group slides.

## 54 — Locked validation: original policies only

Present: Locked validation: original policies only. Explain the symbols, walk through the example where applicable, and summarize the main takeaway. Illustrative numbers are not benchmark results; the experimental tables follow the original group slides.

## 55 — Conclusions and lessons learned

Present: Conclusions and lessons learned. Explain the symbols, walk through the example where applicable, and summarize the main takeaway. Illustrative numbers are not benchmark results; the experimental tables follow the original group slides.

## 56 — References — evaluation and future work

Project evidence: RAW_3_ACO, INTEL_2X2, SYNTHETIC_2X2, HC and locked validation; not paper results.
[4] Dietrich & Dressler (2009) — On the Lifetime of Wireless Sensor Networks — 10.1145/1464420.1464425: Slides 53–55: FND is not service lifetime; metrics depend on the application.
[7] Rahul Priyadarshi (2025) — Efficient node deployment for enhancing coverage and connectivity in Wireless Sensor Networks — 10.1038/s41598-025-14252-0: Slides 44–53: multiobjective trade-offs; no direct numerical comparison with PSO.
[9] Quan La Van et al. (2026) — ALSB: A problem-aware hybrid optimization framework for k-Coverage and k-connectivity in wireless sensor networks — 10.1016/j.knosys.2026.115595: Slide 55: future k-coverage, k-connectivity and hybrid search; not implemented.
[10] Kandasamy & Anbu Karuppusamy (2026) — Optimized routing with Ant Colony Algorithms to extend network lifetime in Wireless Sensor Networks — 10.1038/s41598-026-53451-1: Slides 53–55: lifetime- and energy-aware routing; related work, not a baseline.

## 57 — Thank you for your attention

Present: Questions and discussion. Explain the symbols, walk through the example where applicable, and summarize the main takeaway. Illustrative numbers are not benchmark results; the experimental tables follow the original group slides.


REPRODUCTION CHECK — 2026-12-08
V105/V113: 120/120 validation+holdout topologies match; seals unchanged. Historical Intel replay without voltage matches 2400/2400 rows (480 trials x 5 methods). Live measured-voltage replay: 521/2400 rows differ due to the different input. Lifetime holdout: 720/720 rows. Intel factorial: 96/96 rows. Calibration and intermediate historical versions were not rerun.
Linux only; Windows PowerPoint not tested. Slide 40 embeds the MP4; interactive illustration needs START_FOR_ALL. Slide 41 links to localhost live and internal saved results at slide 48. PPTX location is independent, but the backend needs the complete extracted ZIP. Embedded still needs one-time add-in insertion. No Office security bypass.
