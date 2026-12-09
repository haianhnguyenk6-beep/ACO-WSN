from pathlib import Path
import csv, statistics as st
import numpy as np
O = Path(__file__).resolve().parent
A = ['reactive_aco', 'reserve_joint_aco', 'efficiency_aco']
N = ['Reactive ACO', 'Causal Reserve Joint ACO', 'Causal Efficiency ACO']
S = ['Reactive', 'Reserve Joint', 'Efficiency']
C = ['#2368A2', '#008C80', '#D28A28']
rows = list(csv.DictReader((O / 'RAW_3_ACO.csv').open(encoding='utf-8-sig')))
life = list(csv.DictReader((O / 'LIFETIME_RAW_3_ACO.csv').open(encoding='utf-8-sig')))
metrics = ['connected_coverage', 'delivery_per_potential', 'energy_mj', 'active_sensors', 'relay_awake', 'energy_per_delivery_mj']
labels = ['Coverage kết nối (%)', 'Giao gói / nhu cầu (%)', 'Năng lượng (mJ)', 'Nguồn hoạt động', 'Nút thức', 'mJ/gói nhận']
factors = [100, 100, 1, 1, 1, 1]
scenarios = ['base', 'link_stress', 'small_radius']
stats = []
paired = []
rng = np.random.default_rng(20261130)
for count in ['48', '54']:
    for sc in scenarios:
        groups = {a: sorted([r for r in rows if r['split'] == 'holdout' and r['motes'] == count and (r['scenario'] == sc) and (r['algorithm_key'] == a)], key=lambda r: int(r['seed'])) for a in A}
        assert all((len(g) == 48 for g in groups.values()))
        assert len({tuple((r['seed'] for r in g)) for g in groups.values()}) == 1
        for m, f in zip(metrics, factors):
            vals = {a: np.array([float(r[m]) * f for r in groups[a]]) for a in A}
            idx = rng.integers(0, 48, size=(2500, 48))
            for a, v in vals.items():
                lo, hi = np.quantile(v[idx].mean(axis=1), [0.025, 0.975])
                stats.append(dict(motes=count, scenario=sc, algorithm=a, metric=m, n=48, mean=v.mean(), sd=v.std(ddof=1), ci95_low=lo, ci95_high=hi))
                if a != A[0]:
                    d = v - vals[A[0]]
                    lo, hi = np.quantile(d[idx].mean(axis=1), [0.025, 0.975])
                    paired.append(dict(motes=count, scenario=sc, algorithm=a, reference=A[0], metric=m, n=48, mean_difference=d.mean(), ci95_low=lo, ci95_high=hi))

def save_csv(name, rr):
    with (O / name).open('w', newline='', encoding='utf-8-sig') as f:
        w = csv.DictWriter(f, fieldnames=list(rr[0]))
        w.writeheader()
        w.writerows(rr)
save_csv('THONG_KE_HOLDOUT_3_ACO.csv', stats)
save_csv('CI_GHEP_CAP_3_ACO.csv', paired)

def val(a, m, c='48', sc='base'):
    return next((r for r in stats if r['motes'] == c and r['scenario'] == sc and (r['algorithm'] == a) and (r['metric'] == m)))

def fmt(v, n=2):
    return f'{v:.{n}f}'.replace('.', ',')

def v(a, m, c='48', sc='base'):
    return val(a, m, c, sc)['mean']

def lval(a, m, sc='nominal', count='48', cap='12.0'):
    return st.mean((float(r[m]) for r in life if r['split'] == 'holdout' and r['algorithm_key'] == a and (r['scenario'] == sc) and (r['motes'] == count) and (r['battery_capacity_mj'] == cap)))
