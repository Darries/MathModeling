"""Exact first-order recovery of a constructed fatigue index; seconds throughout.

No empirical rate defaults. This is not a fitted whole-body physiology model.
"""
from dataclasses import dataclass
from math import exp,log,isfinite,inf


def _nonnegative(value,name):
    if isinstance(value,bool) or not isinstance(value,(int,float)) or not isfinite(value) or value<0:
        raise ValueError(f'{name} must be a finite nonnegative number')
    return value


@dataclass(frozen=True)
class RecoveryParameters:
    recovery_per_s: float

    def __post_init__(self):
        _nonnegative(self.recovery_per_s,'recovery_per_s')

    @classmethod
    def from_half_time(cls,half_time_s):
        _nonnegative(half_time_s,'half_time_s')
        if half_time_s==0:raise ValueError('half_time_s must be positive')
        return cls(log(2)/half_time_s)


def fatigue_after_rest(F_start,rest_seconds,recovery_params):
    """F(tau)=F_start exp(-k tau); no clock-time or prior-exercise dependence."""
    _nonnegative(F_start,'F_start');_nonnegative(rest_seconds,'rest_seconds')
    return F_start*exp(-recovery_params.recovery_per_s*rest_seconds)


def rest_time_to_target(F_start,F_target,recovery_params):
    """Zero if already at/below target; infinity for unreachable exact zero/no recovery."""
    _nonnegative(F_start,'F_start');_nonnegative(F_target,'F_target')
    if F_start<=F_target:return 0.
    if F_target==0 or recovery_params.recovery_per_s==0:return inf
    return log(F_start/F_target)/recovery_params.recovery_per_s


def recovery_rate(fatigue,recovery_params):
    """Instantaneous dF/dtau, in fatigue-index units per second (nonpositive)."""
    _nonnegative(fatigue,'fatigue')
    return -recovery_params.recovery_per_s*fatigue
