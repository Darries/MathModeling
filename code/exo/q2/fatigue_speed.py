"""Explicit constructed fatigue-speed response, not population calibration."""
from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True)
class FatigueSpeedPolicy:
    beta: float
    minimum_ratio: float
    provenance: str

    def __post_init__(self):
        if any(isinstance(x,bool) or not isinstance(x,(int,float)) or not isfinite(x) for x in (self.beta,self.minimum_ratio)):
            raise ValueError('Finite response parameters required')
        if not 0<=self.beta<=1 or not 0<self.minimum_ratio<=1 or not self.provenance.strip():
            raise ValueError('Require beta in [0,1], minimum in (0,1] and provenance')

    def __call__(self,state,segment):
        if not isfinite(state.fatigue) or state.fatigue<0:
            raise ValueError('Nonnegative finite fatigue required')
        return max(self.minimum_ratio,1-self.beta*state.fatigue)
