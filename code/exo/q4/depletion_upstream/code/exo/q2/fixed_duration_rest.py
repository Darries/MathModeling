"""Platform-only fixed-duration rest, with independent next-platform forecasts."""
from dataclasses import asdict,replace
from math import isfinite
from lookahead_rest import LookaheadRestPolicy
from recovery import RecoveryParameters,fatigue_after_rest


class FixedDurationRestPolicy(LookaheadRestPolicy):
    def __init__(self,trigger,duration_s,platform_indices,energy_model,assistance_policy,
                 speed_ratio_model,extrapolation_approval):
        if isinstance(duration_s,bool) or not isinstance(duration_s,(int,float)) or not isfinite(duration_s) or duration_s<=0:
            raise ValueError('Positive finite rest duration required')
        # Parent's resume field is unused; it supplies the forecast helper only.
        super().__init__(trigger,trigger/2,platform_indices,energy_model,assistance_policy,speed_ratio_model,extrapolation_approval)
        self.duration_s=duration_s

    def __call__(self,state,index,config):
        if index not in self.threshold.platform_indices:return 0.
        if not 0<self.threshold.trigger<config.fatigue_limit:raise ValueError('Trigger must precede upper limit')
        pre=self.forecast(state,index,config)
        reason=('fatigue_threshold' if state.fatigue>=self.threshold.trigger else
                'predicted_fatigue_before_platform' if pre['stop'] in ('fatigue_limit','simultaneous') else 'continue')
        duration=self.duration_s if reason!='continue' else 0.
        post=None
        if duration:
            # Matches the explicitly supplied supported-seated-rest callback.
            standby=config.device['auxiliary_W']
            remaining=state.battery_Wh-standby*duration/3600
            rested=replace(state,time_s=state.time_s+duration,battery_Wh=max(0,remaining),
                           fatigue=fatigue_after_rest(state.fatigue,duration,RecoveryParameters(config.recovery_per_s)),
                           metabolic_J=state.metabolic_J+config.resting_metabolic_W*duration)
            post=(self.forecast(rested,index,config) if not config.battery_enabled or remaining>0 else dict(stop='battery_depleted_during_rest'))
        self.decisions.append(dict(state=asdict(state),platform_index=index,reason=reason,rest_seconds=duration,
                                   skip_rest_forecast=pre,after_rest_forecast=post))
        return duration
