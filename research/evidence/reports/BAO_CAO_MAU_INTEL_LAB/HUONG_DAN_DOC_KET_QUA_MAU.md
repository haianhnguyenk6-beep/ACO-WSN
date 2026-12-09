# Intel Berkeley Lab: exploratory modeled experiments on measured PDR

Source: https://db.csail.mit.edu/labdata/labdata.html
Offline PDR values quantized to 16-bit (max abs error <= 7.63e-6); positions are measured.
Each seed independently runs ACO + Monte Carlo packet simulation; the underlying measured PDR matrix is unchanged.

| Motes | Algorithm | Mean connected coverage (model) | Mean sensing coverage (model) | Mean energy mJ (model) | Mean delivery/potential (model) |
|---:|---|---:|---:|---:|---:|
| 48 | Reactive ACO | 0.7805 | 0.7805 | 204.55 | 0.5858 |
| 48 | Causal Reserve Joint ACO | 0.7536 | 0.7536 | 142.14 | 0.4043 |
| 48 | Causal Efficiency ACO | 0.6851 | 0.6851 | 104.76 | 0.3124 |
| 54 | Reactive ACO | 0.8590 | 0.8590 | 229.15 | 0.5674 |
| 54 | Causal Reserve Joint ACO | 0.8272 | 0.8272 | 160.37 | 0.3945 |
| 54 | Causal Efficiency ACO | 0.7546 | 0.7546 | 117.20 | 0.3076 |

**Attention:** Intel Lab did not measure this experiment's sensing radius/energy consumption. The tables/plots are model outputs, not field measurements.
Do not mix this exploratory sample with historical sealed V113 validation or holdout.
