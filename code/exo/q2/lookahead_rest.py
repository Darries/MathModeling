"""Platform look-ahead using the same simulator; no fitted physiology changes."""
from dataclasses import replace,asdict
from simulator import simulate
from threshold_rest import ThresholdRestPolicy
from recovery import RecoveryParameters,rest_time_to_target


class LookaheadRestPolicy:
    def __init__(self,trigger,resume,platform_indices,energy_model,assistance_policy,
                 speed_ratio_model,extrapolation_approval):
        self.threshold=ThresholdRestPolicy(trigger,resume,tuple(platform_indices),'user-approved next-platform forecast')
        self.energy_model=energy_model
        self.assistance_policy=assistance_policy
        self.speed_ratio_model=speed_ratio_model
        self.extrapolation_approval=extrapolation_approval
        self.decisions=[]

    def forecast(self,state,index,config):
        n=len(config.route);future=[]
        for count in range(1,n+1):
            following=(index+count)%n
            future.append(config.route[following])
            if following in self.threshold.platform_indices:break
        else:raise ValueError('No next platform in periodic route')
        remaining=config.max_time_s-state.time_s
        if remaining<=config.event_time_tolerance_s:
            return dict(stop='time_limit',maximum_fatigue=state.fatigue,time_s=0)
        fc=replace(config,route=tuple(future),initial_fatigue=state.fatigue,
                   initial_battery_Wh=state.battery_Wh,rest_duration_s=0,
                   walk_interval_s=remaining,max_time_s=remaining)
        def global_state(local):
            return replace(local,time_s=local.time_s+state.time_s,distance_m=local.distance_m+state.distance_m,
                           elevation_m=local.elevation_m+state.elevation_m,ascent_m=local.ascent_m+state.ascent_m,
                           metabolic_J=local.metabolic_J+state.metabolic_J)
        def energy(p,s,d,local,mode,assist):
            return self.energy_model(p,s,d,global_state(local),mode,assist)
        def assistance(local,s,mode):return self.assistance_policy(global_state(local),s,mode)
        speed=(None if self.speed_ratio_model is None else
               lambda local,s:self.speed_ratio_model(global_state(local),s))
        result=simulate(fc,energy,assistance,speed_ratio_model=speed,
                        extrapolation_approval=self.extrapolation_approval)
        peak=max([state.fatigue]+[i['end'].fatigue for i in result['trajectory']])
        return dict(stop=result['stop_reason'],maximum_fatigue=peak,
                    time_s=result['final_state'].time_s,
                    distance_m=result['final_state'].distance_m,
                    next_platform_index=following)

    def __call__(self,state,index,config):
        if index not in self.threshold.platform_indices:return 0.
        if self.threshold.trigger>=config.fatigue_limit or config.recovery_per_s<=0:
            raise ValueError('Trigger must precede fatigue limit and recovery must be positive')
        pre=None
        reason='fatigue_threshold' if state.fatigue>=self.threshold.trigger else 'continue'
        if reason=='continue':
            pre=self.forecast(state,index,config)
            if pre['stop'] in ('fatigue_limit','simultaneous'):reason='predicted_fatigue_before_platform'
        duration=0.;post=None
        if reason!='continue':
            if state.fatigue>self.threshold.resume:
                duration=rest_time_to_target(state.fatigue,self.threshold.resume,RecoveryParameters(config.recovery_per_s))
                remaining_e=max(0,state.battery_Wh-5*duration/3600)
                # This policy is explicitly tied to the approved 5W standby,
                # supported seated rest. It must not silently serve another device.
                rested=replace(state,fatigue=self.threshold.resume,battery_Wh=remaining_e,
                               time_s=state.time_s+duration,metabolic_J=state.metabolic_J+config.resting_metabolic_W*duration)
                post=self.forecast(rested,index,config) if remaining_e>0 else dict(stop='battery_depleted_during_rest')
            else:
                # Never increase fatigue to resume or invent a deeper recovery rule.
                post=dict(stop='resume_target_insufficient',maximum_fatigue=state.fatigue)
        self.decisions.append(dict(state=asdict(state),platform_index=index,reason=reason,
                                   rest_seconds=duration,skip_rest_forecast=pre,after_rest_forecast=post))
        return duration
