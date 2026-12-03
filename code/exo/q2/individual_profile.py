"""Explicit personal fatigue inputs; no population defaults or calibration."""
from dataclasses import dataclass, replace
from math import isfinite
from recovery import RecoveryParameters


@dataclass(frozen=True)
class IndividualProfile:
    initial_fatigue: float
    capacity_scale: float
    recovery_half_time_s: float

    def __post_init__(self):
        values=(self.initial_fatigue,self.capacity_scale,self.recovery_half_time_s)
        if any(isinstance(x,bool) or not isinstance(x,(int,float)) or not isfinite(x) for x in values):
            raise ValueError('Personal inputs must be finite numbers')
        if self.initial_fatigue<0 or self.capacity_scale<=0 or self.recovery_half_time_s<=0:
            raise ValueError('Require F0 >= 0, C > 0 and positive half-time in seconds')


def configure_individual(base_config, profile, *, reference_accumulation_per_s):
    """Return new config; explicit reference rate prevents cumulative C scaling.

    Body/load, terrain, policy, thresholds, power reference and battery unchanged.
    Half-time acts only during rest; no assertion of clinical validity.
    """
    k=reference_accumulation_per_s
    if isinstance(k,bool) or not isinstance(k,(int,float)) or not isfinite(k) or k<0:
        raise ValueError('Reference accumulation must be finite and nonnegative')
    return replace(base_config,initial_fatigue=profile.initial_fatigue,
                   accumulation_per_s=k/profile.capacity_scale,
                   recovery_per_s=RecoveryParameters.from_half_time(profile.recovery_half_time_s).recovery_per_s)
