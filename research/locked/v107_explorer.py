"""V107: bounded pheromone-guided *local* ACO edge search, no future data.

A candidate may enter only through one changed parent and remains sink-rooted.
The ranking rewards pheromone and low transmission energy; no exogenous
traffic schedule, future fault or hidden source demand is used.
"""
from __future__ import annotations
from v68_core import edge_tx
from v106_diagnostics import validate_route

def neighbors(net,battery,baseline,pheromone,limit=30):
    opts=[]
    for node,old in sorted(baseline.items()):
        if node==0 or battery[node]<=0:continue
        for parent in sorted(net.edges[node]):
            if parent==old or (parent and battery[parent]<=0):continue
            c=dict(baseline);c[node]=parent
            if not validate_route(net,battery,baseline,c)[0]:continue
            tx=edge_tx(net.edges[node][parent]);old_tx=edge_tx(net.edges[node][old])
            tau=max(.1,float(pheromone.get((node,parent),1.0)))
            # Biased toward high pheromone and cheaper links; deterministic order.
            score=tx/(tau**.35)+.1*(tx-old_tx)
            opts.append((score,node,parent,c))
    opts.sort(key=lambda x:(x[0],x[1],x[2]))
    return opts[:limit]
