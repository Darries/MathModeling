"""Constructed fatigue hysteresis at specified platform ends."""
from dataclasses import dataclass
from math import isfinite
from recovery import RecoveryParameters,rest_time_to_target


@dataclass(frozen=True)
class ThresholdRestPolicy:
    trigger: float
    resume: float
    platform_indices: tuple
    provenance: str

    def __post_init__(self):
        if (not all(isinstance(x,(int,float)) and not isinstance(x,bool) and isfinite(x) for x in (self.trigger,self.resume))
                or not 0<self.resume<self.trigger or not self.provenance.strip()
                or not self.platform_indices or any(type(i) is not int or i<0 for i in self.platform_indices)):
            raise ValueError('Require ordered positive thresholds, platform indices and provenance')

    def __call__(self,state,index,config):
        if self.trigger>=config.fatigue_limit or config.recovery_per_s<=0:
            raise ValueError('Trigger below fatigue limit and positive recovery required')
        if index not in self.platform_indices or state.fatigue<self.trigger:
            return 0.0
        # Walking F is nondecreasing in the present model: a prior request remains
        # active until the next platform, without a separate persistent flag.
        return rest_time_to_target(state.fatigue,self.resume,RecoveryParameters(config.recovery_per_s))
