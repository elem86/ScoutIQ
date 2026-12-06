"""Transparent percentile preferences, independent of the similarity model."""
from dataclasses import dataclass
from math import isfinite
import numpy as np
import pandas as pd

@dataclass(frozen=True)
class Preference:
    metric: str
    direction: str = 'highest'
    weight: float = 1.0
    low: float = 40.0
    high: float = 60.0

    def __post_init__(self):
        if not isinstance(self.metric,str) or not self.metric or self.direction not in ('highest','lowest','target'):
            raise ValueError('Invalid metric or preference direction')
        if not isfinite(self.weight) or self.weight <= 0:
            raise ValueError('Importance must be positive and finite')
        if not (0 <= self.low <= self.high <= 100):
            raise ValueError('Target range must be ordered and within 0–100')


def score_preferences(frame, preferences):
    """Return scores/contributions; require all selected percentile evidence.

    Target utility = 100 minus distance to nearest point in desired band.
    Contributions are points out of 100, not percentages of player ability.
    """
    prefs=tuple(preferences)
    if not prefs or len({p.metric for p in prefs}) != len(prefs):
        raise ValueError('Select at least one preference and use each metric once')
    # Scale first, so even very large finite weights can be normalized safely.
    largest=max(p.weight for p in prefs)
    scaled=[p.weight/largest for p in prefs]; total=sum(scaled)
    out=pd.DataFrame(index=frame.index)
    contributions=[]
    for p,w in zip(prefs,scaled):
        v=pd.to_numeric(frame['pct__'+p.metric],errors='coerce').astype(float)
        v=v.where(np.isfinite(v)&v.between(0,100))
        if p.direction=='highest': u=v
        elif p.direction=='lowest': u=100-v
        else: u=100-(p.low-v).clip(lower=0)-(v-p.high).clip(lower=0)
        out['utility__'+p.metric]=u
        col='contribution__'+p.metric
        out[col]=u*(w/total); contributions.append(col)
    out['weighted_fit']=out[contributions].sum(axis=1,min_count=len(prefs))
    return out
