"""Task evaluation of existing first-limit trajectories; no model modification."""
import math
from explain_batch import normalized_segment

def classify_first_limit(target_ascent_m,final_ascent_m,stop_reason,tolerance_m=1e-6,*,target_time_s=None,limit_time_s=None):
    if any(isinstance(v,bool) or not math.isfinite(v) for v in (target_ascent_m,final_ascent_m,tolerance_m)) or target_ascent_m<=0 or final_ascent_m<0 or tolerance_m<0:
        raise ValueError('Finite positive target and nonnegative ascent/tolerance required')
    if final_ascent_m>target_ascent_m+tolerance_m:return 'target_before_limit'
    if abs(final_ascent_m-target_ascent_m)<=tolerance_m:
        if target_time_s is None or limit_time_s is None:raise ValueError('Equal ascent needs first-arrival and limit times; a flat segment can separate them')
        if not all(math.isfinite(x) and x>=0 for x in (target_time_s,limit_time_s)) or target_time_s>limit_time_s+1e-7:raise ValueError('Invalid event times')
        if target_time_s<limit_time_s-1e-7:return 'target_before_limit'
        return {'battery_depleted':'target_at_battery_limit','fatigue_limit':'target_at_fatigue_limit','simultaneous':'target_at_both_limits','time_limit':'target_at_horizon'}.get(stop_reason,'target_at_route_end')
    return {'battery_depleted':'battery_before_target','fatigue_limit':'fatigue_before_target','simultaneous':'both_limits_before_target','time_limit':'censored_before_target','route_completed':'route_end_before_target'}.get(stop_reason,'unsupported_stop')

def task_distance(route,target_ascent_m):
    """First path position attaining target positive ascent on a periodic route."""
    if isinstance(target_ascent_m,bool) or not math.isfinite(target_ascent_m) or target_ascent_m<=0:raise ValueError('Positive finite target required')
    segs=[normalized_segment(x) for x in route];length=sum(x[1] for x in segs);height=sum(max(0,x[1]*x[2]) for x in segs)
    if height<=0:raise ValueError('Route has no positive ascent')
    cycles=int(target_ascent_m//height);remaining=target_ascent_m-cycles*height
    if remaining<=1e-8 and cycles>0:cycles-=1;remaining=height
    distance=cycles*length
    for _,span,sine in segs:
        rise=max(0,span*sine)
        if rise>0 and remaining<=rise+1e-8:return distance+min(span,remaining/sine)
        remaining-=rise;distance+=span
    raise ValueError('Target geometry could not be located')

def interpolate_walk(start,end,target_ascent_m):
    """Exact interpolation within one frozen-rate walking interval, not a spline."""
    dh=end['ascent_m']-start['ascent_m']
    if dh<=0 or not start['ascent_m']-1e-8<=target_ascent_m<=end['ascent_m']+1e-8:raise ValueError('Target must lie in an ascending walking interval')
    fraction=max(0,min(1,(target_ascent_m-start['ascent_m'])/dh))
    return {k:start[k]+fraction*(end[k]-start[k]) for k in start},fraction
