"""V109: causal recovery rule after observed QoS deterioration.

May only wake additional sensors, never suppress another packet request.
"""
from __future__ import annotations

def recovery_awake(current,alive,recent_service,margin=.065):
    readings=list(recent_service)[-4:]
    if len(readings)<4:return frozenset(current),False
    regression=max(readings[:-1])-readings[-1]
    if regression>margin and readings[-1]<.90:
        return frozenset(alive),frozenset(alive)!=frozenset(current)
    return frozenset(current),False
