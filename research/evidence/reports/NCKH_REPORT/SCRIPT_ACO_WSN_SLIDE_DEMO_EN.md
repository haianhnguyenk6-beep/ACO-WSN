The demo compares Reactive ACO, Causal Reserve Joint ACO and Causal Efficiency ACO. Live runs start with Greedy and Hill Climbing off; Intel Original policies is a separate option.

# PRESENTATION AND LIVE DEMO SCRIPT — ENGLISH

**Group 12 | Artificial Intelligence | ACO for Sensor Deployment Ensuring Coverage and Connectivity**

Aligned with `SLIDE_ACO_WSN_DONG_BO_EN.pptx` (63 slides) and `ACO_WSN_DONG_BO_EN.zip`. These are spoken lines, not a requirement to read every item on screen. After slide 53, use Part B for the demonstration, then return to slide 54. Slides 58–62 are appendix/reference material and may be covered briefly or reserved for questions. Reported slide numbers are saved experimental results, not guaranteed outcomes of every new run.

Inside the demo ZIP, the matching PowerPoint is named `SLIDE_3_ACO.pptx` and the Word script is named `SCRIPT_PRESENTATION.docx`; open them under Reports.

# Part A. Spoken script for 63 slides

**Animation guide:** Each slide now has 1–3 reveal clicks. The heading and navigation remain available; reveal each content group when discussing it. For tables, reveal the whole table together. Press F5 for Slide Show; PDF is static. The slide 53 demo handoff and return to slide 54 remain unchanged.

## Slide 01 — Opening

*[Presentation control — 1 click to reveal content; one additional click advances to the next slide. Not spoken.]*

Good morning, lecturer and fellow students. We are Group 12. Today we present our project on Ant Colony Optimization for sensor deployment that ensures coverage and connectivity in wireless sensor networks. We compare three ACO strategies and evaluate Greedy and Hill Climbing independently and together using synthetic simulations and measured Intel Lab inputs.

## Slide 02 — Presentation agenda

*[Presentation control — 1 click to reveal content; one additional click advances to the next slide. Not spoken.]*

Our presentation has six parts: motivation, background, problem formulation, methodology, experiments, and conclusions. We will focus on the implemented algorithms, the evidence from our simulator, and the trade-offs between service and energy. The appendix contains technical details for questions. To open the validation results directly, select the slide 49 link above the table.

## Slide 03 — Why simultaneous coverage and connectivity matter

*[Presentation control — 3 clicks to reveal content; one additional click advances to the next slide. Not spoken.]*

A sensor network is useful only when its observations can reach the sink. Maximizing coverage alone can leave isolated sensors, while maintaining connectivity alone can leave monitoring gaps. Activating every sensor also consumes energy, so we must consider all three objectives together.

## Slide 04 — Research foundation: WSN and deployment

*[Presentation control — 2 clicks to reveal content; one additional click advances to the next slide. Not spoken.]*

The survey by Akyildiz and colleagues explains the architecture and energy limitations of WSNs. Liu's 2012 paper directly studies sensor deployment using ACO under coverage and connectivity requirements. These studies motivate our problem, but our simulator is an independent implementation, not a reproduction of their experiments.

## Slide 05 — Research questions and scope

*[Presentation control — 2 clicks to reveal content; one additional click advances to the next slide. Not spoken.]*

We ask four questions: can we activate fewer sources, how much modeled energy can we save, does later node death extend useful service, and can causal repair preserve service after faults? We study fixed candidate locations with one sink in a centralized simulator. We do not claim a globally optimal deployment or a physical hardware trial.

## Slide 06 — Why use ACO instead of supervised learning?

*[Presentation control — 3 clicks to reveal content; one additional click advances to the next slide. Not spoken.]*

With N candidate sources, there can be up to two to the power of N activation subsets, before routing is considered. ACO is a metaheuristic for searching this combinatorial space. Pheromone stores numerical experience, while heuristics guide the search; no supervised prediction model is trained.

## Slide 07 — WSN components and their roles

*[Presentation control — 2 clicks to reveal content; one additional click advances to the next slide. Not spoken.]*

There are three important roles: sensing sources, forwarding relays, and the sink. A relay may stay awake to forward packets even when its own sensing is disabled. Therefore, the number of sensing sources is not necessarily equal to the number of awake nodes.

## Slide 08 — Related work: what each paper contributes

*[Presentation control — 1 click to reveal content; one additional click advances to the next slide. Not spoken.]*

This table summarizes the literature by contribution rather than by performance numbers. Dorigo explains ACO, Liu motivates connected coverage, Dietrich and Dressler clarify lifetime, Kurian introduces binary ACO with local search, and Tawfeek and Priyadarshi motivate energy and deployment trade-offs. Their published results are not our benchmark results.

## Slide 09 — Related work: ACO and sensor selection

*[Presentation control — 2 clicks to reveal content; one additional click advances to the next slide. Not spoken.]*

Dorigo, Birattari and Stützle provide the theoretical foundation for pheromone-guided search. Kurian, Onuorah and Ammari study Binary ACO with Hill Climbing for coverage. Our Intel implementation is different: ACO first constructs a routing tree, Greedy selects sources, and optional Hill Climbing refines that source set.

## Slide 10 — What does an artificial ant represent?

*[Presentation control — 1 click to reveal content; one additional click advances to the next slide. Not spoken.]*

In the Intel branch, an artificial ant represents one candidate parent tree rooted at sink zero. Pheromone represents the preference for a directed link, and the edge cost uses packet reception probability, voltage factors and seeded variation. The final result combines the selected tree, sensing sources, and awake relays.

## Slide 11 — Graph model and feasible solution

*[Presentation control — 2 clicks to reveal content; one additional click advances to the next slide. Not spoken.]*

We represent the network as a graph G with vertices and directed edges. In Intel Lab, an edge is eligible when measured PDR meets the chosen threshold. The solution contains a parent tree T, a sensing set S and an awake set A that includes forwarding relays. A valid path does not guarantee successful packet delivery.

## Slide 12 — Coverage and connected coverage

*[Presentation control — 2 clicks to reveal content; one additional click advances to the next slide. Not spoken.]*

The Intel monitoring rectangle contains 1,312 one-square-metre cells, from 41 by 32 metres. Coverage is the union of the cells covered by the selected sources, divided by the total number of cells. Connected coverage counts only sources with a path to the sink. The relative coverage target uses the attainable union, not the full rectangle.

## Slide 13 — Worked example: coverage is not a sum

*[Presentation control — 2 clicks to reveal content; one additional click advances to the next slide. Not spoken.]*

Suppose source A covers 45 cells and source B covers 40 cells out of 100. Because 15 cells overlap, the union covers only 70 cells, not 85. If only A reaches the sink, connected coverage becomes 45 percent. This is an illustrative calculation, not an experimental result.

## Slide 14 — Classical ACO: probability and reinforcement

*[Presentation control — 2 clicks to reveal content; one additional click advances to the next slide. Not spoken.]*

In classical ACO, the probability of selecting an eligible neighbor is proportional to pheromone raised to alpha times heuristic raised to beta. Evaporation reduces old preferences and reinforcement increases the preference for promising solutions. Our Intel code uses a weighted randomized tree search rather than this exact next-hop sampling rule.

## Slide 15 — ACO search: cost of a candidate edge

*[Presentation control — 2 clicks to reveal content; one additional click advances to the next slide. Not spoken.]*

The actual edge cost starts with 0.1 minus the natural logarithm of PDR, bounded away from zero. We multiply it by a receiver-voltage factor and seeded jitter, then divide by pheromone to the power of 0.36. Higher PDR or stronger pheromone generally makes an edge cheaper, while low voltage can increase its cost.

## Slide 16 — Worked example: pheromone and edge choice

*[Presentation control — 2 clicks to reveal content; one additional click advances to the next slide. Not spoken.]*

For edge A, PDR is 0.8 and pheromone is one, giving a cost of approximately 0.323. Edge B has lower PDR, 0.7, but pheromone of four, giving a weighted cost of about 0.277. This shows how accumulated preference can influence the search, but the whole candidate tree is evaluated before selection.

## Slide 17 — Tree evaluation and pheromone reinforcement

*[Presentation control — 2 clicks to reveal content; one additional click advances to the next slide. Not spoken.]*

Each search evaluates nine candidate trees in each of six iterations, for 54 candidates. The score charges hop costs and penalizes unreachable motes and unreliable paths. After each iteration, pheromone is multiplied by 0.83 with a lower bound of 0.15, and edges in the best iteration tree receive an additional 1.3. For example, two becomes 1.66 and then 2.96 if reinforced.

## Slide 18 — Source selection: three policies, shared search procedure

*[Presentation control — 2 clicks to reveal content; one additional click advances to the next slide. Not spoken.]*

In the original Intel policies, Reactive ACO activates all reachable sources. Causal Reserve Joint ACO aims for 96 percent of the attainable coverage union, and Causal Efficiency ACO targets 87 percent. The two selective policies use different hop and voltage penalties to rank sources. These targets are relative, not promises of 96 or 87 percent absolute coverage. In the independent 2×2 study, all three families use all reachable sources when Greedy is OFF; when Greedy is ON, Reactive and Reserve Joint use the 96 percent target and Efficiency uses 87 percent.

## Slide 19 — Worked example: marginal coverage per price

*[Presentation control — 2 clicks to reveal content; one additional click advances to the next slide. Not spoken.]*

For Causal Reserve Joint ACO, candidate A adds 25 cells at a price of 1.12, giving 22.32. Candidate B adds 30 cells at a price of 1.33, giving 22.56. Under this simplified example, B is slightly preferred. The implemented ranking also includes normalization and seeded jitter.

## Slide 20 — Intel: ACO + Greedy + Hill Climbing

*[Presentation control — 3 clicks to reveal content; one additional click advances to the next slide. Not spoken.]*

This is our optional hybrid extension. After ACO finds the tree, the initial sensing set is all reachable sources if Greedy is OFF, or the selected subset if Greedy is ON. Then Hill Climbing tests removing one source or swapping it with an inactive reachable source. It keeps initial coverage and the target, retains at least 95 percent of expected initial deliveries, and accepts only lower expected energy, up to 20 improvements. In the new Intel 2×2 experiment, Hill Climbing can also refine Reactive ACO.

## Slide 21 — Synthetic Hill Climbing: local parent rewiring

*[Presentation control — 3 clicks to reveal content; one additional click advances to the next slide. Not spoken.]*

In the synthetic branch, Hill Climbing works on the routing tree instead of the sensing set. It tries changing a node's parent, rejects cycles and unreachable parents, and accepts only a lower predicted energy cost without worsening peak battery pressure or creating a new budget violation. Optional Greedy first refines the sensing set while preserving connected coverage and at least 95 percent of predicted connected demand. HC then preserves that chosen sensing schedule, accepts at most 20 moves per round and uses past observations only.

## Slide 22 — Local search example from the demo

*[Presentation control — 2 clicks to reveal content; one additional click advances to the next slide. Not spoken.]*

Here is an actual 48-mote Causal Reserve Joint ACO run with seed 44053. The covered cells stay at 989 and sensing sources remain at 33, but awake motes decrease from 34 to 33. Expected energy per round falls from 5.7579 to 5.7121 millijoules after nine accepted moves. Expected deliveries also decrease slightly, within the guard; this is not an absolute delivery guarantee.

## Slide 23 — Modeled energy and delivery accounting

*[Presentation control — 2 clicks to reveal content; one additional click advances to the next slide. Not spoken.]*

Our Intel short-run model charges 0.11 millijoules per transmission attempt, 0.045 per successful reception, 0.018 per sensing event and 0.006 per awake node per round. Successful sink reception is included in this short-run accounting. We distinguish received packets divided by offered packets from received packets divided by potential demand, so sleeping sources are not hidden from the second metric.

## Slide 24 — Worked example: the cost of one round

*[Presentation control — 1 click to reveal content; one additional click advances to the next slide. Not spoken.]*

For 18 transmission attempts, the cost is 1.98 millijoules. Fifteen successful receptions cost 0.675, ten sensing events cost 0.18, and twelve awake nodes cost 0.072. The total is 2.907 millijoules. These are illustrative event counts using the implemented coefficients, not a measured battery reading.

## Slide 25 — Full workflow and reproducibility

*[Presentation control — 3 clicks to reveal content; one additional click advances to the next slide. Not spoken.]*

The full Intel workflow loads coordinates, PDR and voltage, builds the graph, searches with nine ants and six iterations, selects sources, keeps necessary relays awake, and simulates packet delivery and energy. Hill Climbing and Greedy are independent options for all three Intel ACO families. The short-run branch searches once per policy; the lifetime branch has a separate replanning protocol.

## Slide 26 — Research positioning: routing and deployment

*[Presentation control — 2 clicks to reveal content; one additional click advances to the next slide. Not spoken.]*

Tawfeek and colleagues investigate modified ACO for energy efficiency and routing reliability. Priyadarshi studies deployment using particle swarm optimization under multiple objectives. These papers help frame our evaluation, but PSO is not a tested baseline and our routing formula is not a reproduction of either paper.

## Slide 27 — Offline demo architecture

*[Presentation control — 2 clicks to reveal content; one additional click advances to the next slide. Not spoken.]*

Our software runs locally through a Python HTTP server and a browser dashboard. It includes a synthetic engine, Intel data processing, lifetime simulation, and stored validation results. The reports and CSV files are available inside the project. On Windows, we launch the project using START_FOR_ALL.bat.

## Slide 28 — Two distinct evaluation branches

*[Presentation control — 1 click to reveal content; one additional click advances to the next slide. Not spoken.]*

The synthetic branch uses generated grids and controlled fault scenarios, including a 7-by-7 grid. Intel uses observed sensor coordinates and directed measured PDR, with either 48 or 54 motes. Synthetic outcomes are simulations, and Intel outcomes are also simulated, even though their input measurements come from a real deployment.

## Slide 29 — Synthetic demo: 7×7, 44 rounds

*[Presentation control — 2 clicks to reveal content; one additional click advances to the next slide. Not spoken.]*

This figure is one 44-round run with 48 sensors and a sink, using seed 44053 with both Greedy and Hill Climbing off. The connected coverage curves coincide at 100 percent in this run. We show the overlap honestly; one favorable seed cannot establish a general performance result.

## Slide 30 — Intel Berkeley Research Lab dataset

*[Presentation control — 2 clicks to reveal content; one additional click advances to the next slide. Not spoken.]*

The Intel dataset provides 54 observed mote locations and 2,916 directed non-self PDR entries, including links to the sink. We also test a subset of IDs one through 48. The sink's physical location was not published, so any displayed sink position is illustrative. Links are based on measured PDR rather than a geometric communication radius.

## Slide 31 — Voltage observations are not battery capacity

*[Presentation control — 2 clicks to reveal content; one additional click advances to the next slide. Not spoken.]*

We use 2,210,080 valid voltage observations across 36 days. The first observed day contributes to initial route and source selection; the daily voltage chart provides measured context. Voltage is not directly converted into battery capacity or millijoules, and the short-run simulation does not adapt to measured voltage at every round.

## Slide 32 — Synthetic ACO policies: three strategies

*[Presentation control — 1 click to reveal content; one additional click advances to the next slide. Not spoken.]*

The synthetic policies differ from the Intel source-selection rules. Reactive ACO is the frozen comparator that repairs routes after observed failures. Causal Reserve Joint ACO uses observed QoS feedback, reserve and energy guards. Causal Efficiency ACO keeps reachable sources awake and periodically suspends sensing for disconnected live sources, with guarded route changes.

## Slide 33 — Synthetic: all 12 configurations

*[Presentation control — 2 clicks to reveal content; one additional click advances to the next slide. Not spoken.]*

The table reproduces all twelve configurations in the synthetic dashboard for a 5×5 grid (seed 44053) and a 7×7 grid (seed 61000), each with 44 rounds. For example, Reactive ACO on 7×7 consumes 75.78 mJ with both switches off and 68.58 mJ with both on; received packets decrease from 482 to 449, while connected coverage remains 100 percent. On the 5×5 case, Hill Climbing can increase realized energy slightly. These two exploratory cases do not establish general performance.

## Slide 34 — Benchmark design and controlled settings

*[Presentation control — 2 clicks to reveal content; one additional click advances to the next slide. Not spoken.]*

The original Intel benchmark has 1,728 rows: two mote counts, three scenarios, three policies and 96 seeds per cell. Forty-eight seeds per cell are reserved for holdout, with the remaining seeds used for calibration and validation. Base uses PDR 0.12 and radius four metres; link stress uses 0.22, and small radius uses three metres. These saved results predate Hill Climbing and live voltage integration.

## Slide 35 — Base results: coverage and served demand

*[Presentation control — 3 clicks to reveal content; one additional click advances to the next slide. Not spoken.]*

For 48 motes, 48 holdout seeds and 24 rounds, Reactive ACO has 78.05 percent connected coverage, compared with 75.32 for Causal Reserve Joint ACO and 68.47 for Causal Efficiency ACO. Delivery relative to potential demand is 58.15, 40.30 and 30.90 percent, respectively. The selective policies trade some coverage and served demand for lower activity.

## Slide 36 — Base results: energy and source count

*[Presentation control — 3 clicks to reveal content; one additional click advances to the next slide. Not spoken.]*

The original benchmark reports total energy of 204.49, 141.08 and 104.54 millijoules for Reactive ACO, Causal Reserve Joint ACO and Causal Efficiency ACO. Their mean sensing source counts are 47, 32.90 and 24.83. Relative to Reactive ACO, Causal Reserve Joint ACO saves about 31 percent energy, and Causal Efficiency ACO about 48.88 percent. We must interpret these savings alongside the preceding delivery results.

## Slide 37 — Coverage across all 48 holdout seeds

*[Presentation control — 1 click to reveal content; one additional click advances to the next slide. Not spoken.]*

This graph shows connected coverage across all 48 holdout seeds for the base 48-mote case. Reactive ACO is flat because its reachable source set is fixed in this configuration, whereas selective source sets vary slightly with the seed. The vertical axis is zoomed from 65 to 80 percent, so small variations look larger than on a full zero-to-100 scale.

## Slide 38 — Delivery denominators and efficiency

*[Presentation control — 2 clicks to reveal content; one additional click advances to the next slide. Not spoken.]*

Delivery over offered packets is close across the three policies, around 59 percent, but delivery over potential demand differs substantially. Sleeping sources reduce the offered workload. Energy per delivered packet is 0.3054, 0.3042 and 0.2939 millijoules. Total energy alone therefore cannot describe routing or service efficiency.

## Slide 39 — Stress tests: 48-mote holdout

*[Presentation control — 2 clicks to reveal content; one additional click advances to the next slide. Not spoken.]*

In the 48-mote experiment, increasing the PDR threshold to 0.22 changes the means very little. Reducing the sensing radius from four to three metres lowers coverage and increases the energy of the two selective policies. For example, Causal Reserve Joint ACO energy rises from 141.08 to 186.22 millijoules because more source activity is needed under this configuration.

## Slide 40 — Stress tests: 54-mote holdout

*[Presentation control — 2 clicks to reveal content; one additional click advances to the next slide. Not spoken.]*

Using all 54 motes increases base connected coverage to 85.90, 82.73 and 75.48 percent for the three policies. Base energy is also higher than in the 48-mote case. The smaller-radius scenario increases selective-policy energy again. These are two subsets of the same observed deployment, not independent physical networks.

## Slide 41 — Paired statistical evidence

*[Presentation control — 1 click to reveal content; one additional click advances to the next slide. Not spoken.]*

We calculate paired differences against Reactive ACO using the same holdout seeds and 2,500 bootstrap resamples. Causal Reserve Joint ACO loses 2.73 percentage points of coverage but saves 63.41 millijoules on average. Causal Efficiency ACO loses 9.58 points and saves 99.95 millijoules. Causal Reserve Joint ACO's confidence interval for energy per delivered packet includes zero, so that particular improvement is not established by this interval.

## Slide 42 — Hill Climbing: paired exploratory comparison

*[Presentation control — 2 clicks to reveal content; one additional click advances to the next slide. Not spoken.]*

The new Intel experiment uses four seeds, two mote counts and two PDR thresholds, with 24 rounds per run. Across the 32 selective-policy cases, every run found a local improvement. Mean expected-energy savings range from 2.58 to 5.71 percent across the reported groups. This is separate from the original holdout benchmark, and the guard concerns expected deliveries. These HC-only pairs use the original Intel policy mode; Reactive is unchanged in that earlier experiment, unlike the independent 2×2 comparison on slide 52.

## Slide 43 — Modeled delivery and energy: read the trade-off

*[Presentation control — 2 clicks to reveal content; one additional click advances to the next slide. Not spoken.]*

The simulated outcomes do not always follow expectations exactly. With 48 motes, Causal Reserve Joint ACO decreases energy from 142.29 to 136.79 millijoules, while received packets decrease from 472.25 to 471 on average. With 54 motes, Causal Reserve Joint ACO receives slightly more packets, while Causal Efficiency ACO receives fewer. This short-run study alone cannot establish a lifetime improvement; a separate lifetime study follows.

## Slide 44 — Case study: live Intel ACO step-by-step

*[Presentation control — 2 clicks to reveal content; one additional click advances to the next slide. Not spoken.]*

This screenshot comes from our own software. It allows us to inspect the routing tree, the selected sensing sources and the forwarding relays. In the live demonstration, we will use the separate Intel experiment page to toggle Hill Climbing, and the step-by-step page to inspect six ACO iterations. This makes the algorithm's behavior easier to explain.

## Slide 45 — Lifetime protocol: a separate exploratory study

*[Presentation control — 1 click to reveal content; one additional click advances to the next slide. Not spoken.]*

The original lifetime study uses hypothetical battery budgets of six or twelve millijoules per mote, not measured battery capacity. Runs last at most 120 rounds, with replanning every 20 rounds. Useful joint service requires coverage of at least 0.60 and delivery over potential demand of at least 0.25, with three consecutive failures defining service loss. Events beyond the horizon are censored.

## Slide 46 — Research positioning: network lifetime

*[Presentation control — 2 clicks to reveal content; one additional click advances to the next slide. Not spoken.]*

Dietrich and Dressler explain that network lifetime depends on application requirements rather than only the first node that dies. Priyadarshi's deployment study provides another multi-objective perspective. We use this distinction to report first-node death separately from useful service rounds.

## Slide 47 — Later first-node death does not guarantee longer service

*[Presentation control — 3 clicks to reveal content; one additional click advances to the next slide. Not spoken.]*

In the original 48-mote nominal lifetime study, Causal Efficiency ACO has the highest first-node-death value, 53.67 rounds, versus 32.25 for Reactive ACO. Yet its useful service lasts 77.08 rounds on average, below Reactive ACO's 89. Causal Reserve Joint ACO reaches 40.83 rounds for FND and 88 service rounds. A later first death is therefore not equivalent to longer service.

## Slide 48 — Intel lifetime: HC saves energy, not always service

*[Presentation control — 2 clicks to reveal content; one additional click advances to the next slide. Not spoken.]*

We then conducted a separate HC lifetime comparison using 24 pairs, or 48 runs, with twelve millijoules per node and a 120-round horizon. Energy decreases in all four selective-policy groups, but service rounds decrease in three groups. Only 54-mote Causal Efficiency ACO shows a small service increase, from 70.50 to 71.25. First-node-death results are mixed, and Causal Efficiency ACO HND is censored; we cannot claim consistent lifetime improvement. This is the original-policy HC-only lifetime study, not a twelve-configuration lifetime experiment.

## Slide 49 — Locked synthetic validation

*[Presentation control — 3 clicks to reveal content; one additional click advances to the next slide. Not spoken.]*

Our original synthetic protocol contains 24 validation topologies, 36 holdout topologies and 44 rounds per topology. The chosen Causal Efficiency ACO policy passed all 15 locked validation gates against the fixed Reactive ACO comparator. This evidence belongs to the original Hill Climbing-off policy. The new extension has separate exploratory tests and is not covered by those 15 gates. Causal Reserve Joint ACO passed 13 of 15 gates on separate validation seeds (HC OFF). The 24 validation and 36 holdout topologies refer to the locked Efficiency protocol; the Reserve Joint result uses its own validation set. Both added switches are off.

## Slide 50 — Causal Efficiency ACO after relay faults

*[Presentation control — 2 clicks to reveal content; one additional click advances to the next slide. Not spoken.]*

After relay faults, the holdout averages show delivered packets decreasing slightly from 153.08 to 152.92 and connected coverage from 47.15 to 47.08 percent. Energy also falls slightly, from 37.620 to 37.505 millijoules, but its confidence interval includes zero. Joint service remains 11.63 rounds. Passing validation is not the same as winning every metric.

## Slide 51 — Dashboard controls: three ACOs × four modes

*[Presentation control — 3 clicks to reveal content; one additional click advances to the next slide. Not spoken.]*

The screenshots show the actual controls on both branches. Each of three ACO families has four independent configurations: OFF/OFF, ON/OFF, OFF/ON and ON/ON. Synthetic OFF/OFF retains the original policies; Greedy adds sensing-source selection and Hill Climbing refines routes. In Intel, the factorial baseline starts with all reachable sources; the original policies remain separate, and HC refines source sets. Use the compare-all button or switch modes independently.

## Slide 52 — Intel Lab: all 12 configurations

*[Presentation control — 2 clicks to reveal content; one additional click advances to the next slide. Not spoken.]*

This table reports all twelve configurations at both 48 and 54 motes, averaging four paired seeds per size at PDR 0.12, radius four metres and 24 rounds. At 48 motes, Reactive ACO consumes 204.98 mJ, versus 139.41 with Greedy, 200.91 with HC and 134.58 with both. The Reserve Joint and Efficiency rows show the same comparison for their own baselines. Lower energy must be interpreted alongside connected coverage and served potential demand. These are exploratory simulation results, not measured battery energy.

## Slide 53 — Demo sequence for the defense

*[Presentation control — 2 clicks to reveal content; one additional click advances to the next slide. Not spoken.]*

Open the original validation: Reactive ACO is not scored, Reserve Joint passed 13/15 and Efficiency 15/15. Select the three tabs, then compare all twelve configurations in synthetic and Intel Lab. Export the CSV. In Reports, open Slides and validation to show the reproduction summary, Q1/Q2 source CSV and evidence ZIP. Return to slide 54.

## Slide 54 — Answers to our research questions

*[Presentation control — 1 click to reveal content; one additional click advances to the next slide. Not spoken.]*

Our results answer the four questions with qualifications. Fewer active sources can save energy but may reduce connected coverage and potential demand served. The base benchmark shows substantial energy savings, but later first-node death does not always extend service. Causal Efficiency ACO passes the original locked gates, while holdout trade-offs remain.

## Slide 55 — What is supported—and what is not

*[Presentation control — 3 clicks to reveal content; one additional click advances to the next slide. Not spoken.]*

The strongest evidence is a measurable trade-off between service and energy, with Causal Reserve Joint ACO providing a smaller coverage loss than Causal Efficiency ACO in the base benchmark. We have not established a global optimum, physical battery lifetime or universal superiority. Future work should calibrate the energy model, include time-varying link quality and MAC effects, and test independent deployments.

## Slide 56 — Recent research: extending the project

*[Presentation control — 2 clicks to reveal content; one additional click advances to the next slide. Not spoken.]*

The 2026 paper by Quan La Van and colleagues combines ACO, local search, Steiner placement and binary search for k-coverage and k-connectivity. Kandasamy and Karuppusamy study lifetime-aware ACO routing. These works motivate future improvements, but we do not implement Steiner placement, k-connectivity or either complete published method in our demo.

## Slide 57 — Reproducibility and research lessons

*[Presentation control — 3 clicks to reveal content; one additional click advances to the next slide. Not spoken.]*

The latest Linux rerun matched 1,728 Intel benchmark rows, 576 lifetime rows, and 96 Intel and 24 synthetic factorial rows. Holdout statistics, paired confidence intervals and the original validation scores of 13/15 and 15/15 also matched. We checked nine papers, seven Q1 and two Q2 by SJR. This supports reproducibility, not universal superiority. Windows GUI and native PowerPoint playback still require verification.

## Slide 58 — Pseudocode: Intel routing and selection

*[Presentation control — 2 clicks to reveal content; one additional click advances to the next slide. Not spoken.]*

This appendix summarizes the actual Intel implementation. We initialize pheromone, generate nine trees in each of six iterations, evaluate their scores, evaporate pheromone and reinforce the best iteration tree. We then use the original policy if selected; otherwise Greedy OFF means all reachable sources and Greedy ON means the coverage-based subset. We optionally refine that sensing set through Hill Climbing, preserve required relays and simulate packet delivery. This is not a generic multipath routing algorithm.

## Slide 59 — Locked validation: all 15 criteria

*[Presentation control — 1 click to reveal content; one additional click advances to the next slide. Not spoken.]*

The appendix reproduces the fifteen criteria from the dashboard. Reactive ACO is a comparator and is not scored. Causal Reserve Joint ACO fails two gates: real route updates and mean received packets. Causal Efficiency ACO passes all fifteen on its respective locked validation set. These results apply only to the original synthetic policies, not the new Greedy and HC combinations.

## Slide 60 — Q1/Q2 journal references (1/3)

*[Presentation control — 1 click to reveal content; one additional click advances to the next slide. Not spoken.]*

The first reference page lists foundational work on ACO, connected deployment and WSN lifetime. On 2 December 2026, the nine DOI and SJR entries were rechecked. Q1 and Q2 are journal-level ranks for the specified category and year, not individual paper scores. The reference-source CSV is available in Reports.

## Slide 61 — Q1/Q2 journal references (2/3)

*[Presentation control — 1 click to reveal content; one additional click advances to the next slide. Not spoken.]*

The second reference page lists Kurian's binary ACO and Hill Climbing work, Tawfeek's energy-aware routing work, and Priyadarshi's multi-objective deployment study. Their methods help motivate different components of our project. Our own empirical results are stored separately in our CSV files.

## Slide 62 — Q1/Q2 journal references (3/3)

*[Presentation control — 1 click to reveal content; one additional click advances to the next slide. Not spoken.]*

The final reference page includes the WSN survey and two recent 2026 studies. The recent papers use the SJR 2025 ranking as specified in the slide. Intel Berkeley Lab is listed separately as a measured dataset, not a ranked journal article.

## Slide 63 — Thank you & Q&A

*[Presentation control — 1 click to reveal content; one additional click advances to the next slide. Not spoken.]*

To conclude, our project provides a working comparison of three ACO strategies with independent Greedy and Hill Climbing extensions, evaluated through controlled simulations and measured network inputs. The main finding is that coverage, connectivity, energy and service must be considered together. Thank you for listening. We welcome your questions and feedback.

---

# Part B. Live demonstration script (after slide 53)

Instructions in **square brackets** are actions, not spoken lines. Allow approximately 5–8 minutes depending on execution time. If a run is slow, use the saved CSV and explicitly identify it as a previously recorded result.

## Preparation before the defense

- Extract `ACO_WSN_DONG_BO_EN.zip` in full and launch `START_FOR_ALL.bat`. Prepare the environment before the presentation. The bundled guide specifies Python 3.11–3.14 and NumPy for the synthetic branch.
- After environment setup, close the demo, run `KIEM_TRA_WINDOWS.bat`, inspect its log and reopen the demo. Test PowerPoint with F5. Do not claim Windows execution was verified unless you have actually completed this check on the presentation machine.
- Have slides 33, 49, 52 and 53, `ACO_FACTORIAL_2X2.csv`, `INTEL_2X2_SUMMARY.csv`, `SYNTHETIC_FACTORIAL_2X2.csv`, `SYNTHETIC_2X2_COMPARISON.csv`, `VALIDATION_15_GATES.csv`, `HC_PAIRED.csv`, `HC_SYNTHETIC_PAIRED.csv`, `HC_LIFETIME_PAIRED.csv`, the report PDF and saved screenshots available. Record HC OFF values before rerunning HC ON.

## D1. Overview and original validation

**[Open Overview, then Validation gates and the validation/holdout comparisons. Enable presentation mode if needed.]**

**[Open Validation Analysis; click each of the three tabs and inspect the highlighted matrix column.]**

“This is the dashboard developed by our group. It compares three methods: Reactive ACO, Causal Reserve Joint ACO and Causal Efficiency ACO. The validation table displays the original locked results with both extensions disabled. Reactive is the comparator, not scored; Reserve Joint passed 13 of 15 gates. Causal Efficiency ACO passed all 15 gates, but those gates do not validate the new Greedy or HC extensions or prove superiority on every metric.”

**[In the saved per-seed coverage section, select Holdout, Sink-connected coverage and the overlay display if useful.]**

“This chart shows coverage for the saved synthetic benchmark by seed. We keep stored evidence separate from newly generated runs so that a single live seed is not confused with the validation dataset.”

## D2. Synthetic 7×7 — Greedy OFF / HC OFF

**[Open Run a New Topology. Set seed 61000, grid 7×7 · 48 sensor + Sink, Aggregate matched, Surge, Single relay failure, and set both Greedy and Hill Climbing to OFF · original policy. Click Run three-ACO comparison.]**

“We will use a seven-by-seven grid with 48 sensors and a sink, for 44 rounds under surge traffic and Single relay failure. Seed 61000 identifies the configuration. First, we disable both Greedy and Hill Climbing to obtain the original-policy comparator results. Each policy bases its decisions on available observations.”

**[Record energy, delivered packets and connected coverage for all three policies. Inspect the round slider or replay the 44 rounds. Export the current CSV if needed.]**

“The round control allows us to inspect the network around a fault. Connected coverage measures monitoring cells whose sensing sources have a route to the sink. The delivered-packet count records simulated transmission outcomes. We save the baseline before activating the local optimization.”

## D3. Synthetic 7×7 — independent Greedy / HC comparison

**[Change only Hill Climbing to ON · refine routing tree. Keep the same seed, topology, traffic and fault; run again.]**

“Now we enable Hill Climbing. It tries local parent changes while preserving the sensing schedule and reachability. It rejects cycles, increased peak battery pressure and new budget violations, and accepts lower predicted energy. All three ACOs, including Reactive, receive HC; the both-OFF mode is the comparator. We will compare the displayed energy, delivery and coverage for the two runs.”

**[Read the actual displayed values. If an accepted-move count is shown, explain that it counts parent changes, not removed sensors. Do not substitute slide averages for seed 61000; report a zero improvement or adverse result honestly if observed.]**

“In the earlier saved two-seed, two-scenario HC comparison (only the two optimized ACOs), synthetic energy savings were small, approximately 0.18 to 0.27 percent, and no delivery loss was observed in those cases. The single live seed may differ from the reported means.”

**[In synthetic, enable Greedy alone, then both switches, or click Compare all 12 configurations. Compare each family with its original policy.]** Greedy preserves connected coverage and at least 95% of forecast demand from connected sources. Actual delivery can decline.

## D4. Intel Lab — original and pure ACO baseline

**[Open Intel Lab Experiments. Set 48 motes + sink · 49 logical nodes, seed 44053, 4 seeds, PDR 0.12, radius 4 m. To replay the original selective policies, tick Original policies (before extensions) and run. Then untick it; leave both Greedy and Hill Climbing unchecked and click Run ACO on Intel Lab data.]**

“The original policies remain available. In the new independent experiment, all three ACO families start with every reachable source when both switches are off. Reactive ACO is the comparator for its three enhancements.”

## D5. Intel Lab — independent component comparison

**[Enable only Greedy and run. Enable only Hill Climbing and run. Enable both and run. Alternatively select Compare all 12 configurations and export the factorial CSV.]**

“Greedy selects sensing sources to reach the coverage target. Hill Climbing can refine either the full reachable set or the Greedy set; it preserves initial coverage and at least 95 percent of expected deliveries and accepts only lower expected energy, up to twenty moves. Compare energy, connected coverage, sensing count and delivered demand. Lower energy alone does not prove better service.”

## D6. ACO step-by-step

**[Open ACO Step-by-Step, select Causal Reserve Joint ACO and 48 sensor + Sink; use seed 44053 if a seed field is available. Click Run and record six ACO steps and move the Update iteration slider from one to six.]**

“This page visualizes ACO tree search. Each iteration evaluates nine candidate trees, for six iterations in total. Pheromone decays by a factor of 0.83 and the best iteration tree receives a reinforcement of 1.3 on its edges. We can inspect the best tree so far and the objective score. This page explains ACO search itself; the Hill Climbing comparison is performed on the separate Intel experiment page.”

## D7. Reports and lifetime evidence

**[Open Reports; download the Intel and synthetic factorial CSVs, their summaries and the locked gate matrix; show the HC lifetime CSV and slide 48.]**

“The project stores the results as CSV files for reproducibility. The HC lifetime study is separate: 48 runs with a hypothetical 12-millijoule battery budget per node and a maximum of 120 rounds. Energy decreases in all four selective-policy groups, but useful service rounds decrease in three. We therefore do not claim that Hill Climbing consistently extends network lifetime.”

**[Return to PowerPoint and continue at slide 54.]**

“This concludes our live demonstration. The two branches show that the implemented methods can be executed and compared under the model, and that the trade-offs remain important. We will now summarize our findings and future work.”

# Part C. Quick defense questions and answers

**1. Is Hill Climbing actually implemented?** Yes. It refines the full reachable sensing set or the Greedy subset in Intel Lab and locally rewires parent links in synthetic. It is optional. In both new 2×2 experiments, Hill Climbing can also refine Reactive ACO; Intel refines sources and synthetic refines parent links.

**2. Is this Kurian's Binary ACO plus Hill Climbing?** No. That paper motivates local refinement. Our implementation uses an ACO routing tree, Greedy and a separate local search, not a replication of the published method.

**3. Why is actual coverage below 96 or 87 percent?** Those are relative targets over the attainable coverage union, not absolute coverage over all 1,312 cells.

**4. Why choose 95 percent and 20 steps?** They are design choices to constrain expected-delivery loss and search effort. We have not established their optimality or completed a full sensitivity study.

**5. Does HC guarantee that delivery never decreases?** No. The Intel guard retains at least 95 percent of initial expected deliveries. Sampled packet outcomes can still decrease. The earlier HC-only synthetic pairs showed no observed loss; the newer factorial tests show that delivery can decrease.

**6. Why not always choose Causal Efficiency ACO?** It reduces total energy but may reduce coverage, served potential demand and service rounds. Causal Reserve Joint ACO offers a different trade-off; the choice depends on application requirements.

**7. What is the difference between FND and service lifetime?** FND marks first-node battery depletion. Service lifetime depends on coverage and delivery requirements. A network can lose useful service while many nodes are still alive.

**8. Is Intel a real experiment or a simulation?** Coordinates, PDR and voltage are measured inputs. Packet delivery, modeled energy and simulated lifetime are outputs of our model, not physical measurements of our implementation.

**9. Do the 15 passed gates validate HC?** No. They belong to the locked synthetic HC-OFF protocol. HC is evaluated in separate exploratory paired tests.

**10. Why might the live result differ from a slide?** The original saved benchmark averages many seeds and predates the live voltage integration and HC. A current single-seed run is separate. OFF/ON comparisons should use identical current inputs.

**11. Is global optimality proven?** No. ACO and Hill Climbing are heuristic search methods; HC can stop at a local optimum or at its move limit.

**12. Has the software been tested on Windows?** A batch launcher and automated check are included. The reported development checks were run on Linux; Windows compatibility should be confirmed on the actual defense machine.
