"""Strict-deadline WaterWise-inspired comparator, NOT the published algorithm.

Implements the equal-weight normalized operational carbon/water objective from
Eq. 7 and operational scarcity weighting from Eq. 6 of Jiang et al. (2025),
DOI 10.1145/3710848.3710891. See docs/research/waterwise-deviations.md.
"""
from collections import defaultdict


def apply_objective(candidates, sites):
    groups=defaultdict(list)
    for c in candidates:groups[c.job.id].append(c)
    for choices in groups.values():
        carbon=[c.components['carbon_kg'] for c in choices]
        water=[c.components['water_l']*(1+sites[c.region].scarcity) for c in choices]
        mc,mw=max(carbon,default=0),max(water,default=0)
        for c,co,wa in zip(choices,carbon,water):
            c.cost=.5*(co/mc if mc else 0)+.5*(wa/mw if mw else 0)
            c.components['waterwise_approx_score']=c.cost
            c.components['waterwise_approx_weighted_water']=wa
    return candidates
