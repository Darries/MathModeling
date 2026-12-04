"""Prototype: piecewise-frozen walking rates and exact exponential rest recovery.

No physiological defaults or production energy model are supplied.
"""
from dataclasses import dataclass, replace
from math import sin, radians, isfinite, hypot, atan2, degrees
from recovery import RecoveryParameters,fatigue_after_rest


@dataclass(frozen=True)
class Segment:
    length_m: float
    slope_deg: float
    speed_m_s: float

    @property
    def kind(self):
        return 'slope'


@dataclass(frozen=True)
class StairSegment:
    """Continuous equivalent diagonal geometry, NOT a stair metabolic model.

    cadence_footfalls_s counts contacts across stairs_per_footfall risers.
    Partial risers may be traversed at stopping events; no discrete gait physics.
    Landings must be separate Segment entries.
    """
    riser_m: float
    tread_m: float
    riser_count: int
    cadence_footfalls_s: float
    stairs_per_footfall: int
    direction: int

    def __post_init__(self):
        if (not all(isfinite(v) and v>0 for v in
                    (self.riser_m,self.tread_m,self.cadence_footfalls_s))
                or type(self.riser_count) is not int or self.riser_count<=0
                or type(self.stairs_per_footfall) is not int
                or self.stairs_per_footfall<=0
                or self.riser_count % self.stairs_per_footfall
                or type(self.direction) is not int or self.direction not in (-1,1)):
            raise ValueError('Invalid stair geometry or cadence')

    @property
    def kind(self):
        return 'stairs'

    @property
    def length_m(self):
        return self.riser_count*hypot(self.riser_m,self.tread_m)

    @property
    def slope_deg(self):
        return self.direction*degrees(atan2(self.riser_m,self.tread_m))

    @property
    def speed_m_s(self):
        return self.cadence_footfalls_s*self.stairs_per_footfall*hypot(self.riser_m,self.tread_m)


@dataclass(frozen=True)
class State:
    time_s: float
    distance_m: float
    elevation_m: float
    ascent_m: float
    fatigue: float
    battery_Wh: float
    metabolic_J: float


@dataclass(frozen=True)
class Power:
    P_met_W: float
    P_assist_W: float
    P_electric_W: float
    domain_status: str
    source_ids: tuple
    model_version: str = ''
    reasons: tuple = ()


@dataclass(frozen=True)
class Config:
    route: tuple
    person: dict
    device: dict
    initial_fatigue: float
    fatigue_limit: float
    initial_battery_Wh: float
    battery_enabled: bool
    resting_metabolic_W: float
    reference_net_metabolic_W: float
    accumulation_per_s: float
    recovery_per_s: float
    walk_interval_s: float
    rest_duration_s: float
    dt_s: float
    max_time_s: float
    event_time_tolerance_s: float
    accepted_domain_statuses: tuple = ('in_domain',)


def route_cursor(route, distance_m):
    """Canonical periodic cursor, including cycle/segment boundary normalization."""
    if not isfinite(distance_m) or distance_m < 0:
        raise ValueError('Invalid route distance')
    length=sum(seg.length_m for seg in route)
    cycle=int(distance_m/length);local=distance_m-cycle*length
    for index,seg in enumerate(route):
        if local < seg.length_m-1e-7:
            return dict(cycle_index=cycle,segment_index=index,segment_offset_m=max(0.,local))
        local-=seg.length_m
    return dict(cycle_index=cycle+1,segment_index=0,segment_offset_m=0.)


def simulate(config, energy_model, policy, *, rest_after_segments=None,
             extrapolation_approval=None, speed_ratio_model=None,
             repeat_route=False, node_rest_model=None, initial_state=None,
             initial_context=None, target_distance_m=None):
    """energy_model(person, segment, device, state, mode, assist) -> Power.

    Policy(state, segment, mode) returns caller-defined assist settings.
    Callback may wrap A's baseline with B's feedback adapter; no repeated correction.
    Stairs use diagonal geometry; callback must distinguish segment.kind.
    At a boundary rest uses the upcoming segment; mode='rest' must govern power.
    """
    c = config
    rest_plan = {} if rest_after_segments is None else dict(rest_after_segments)
    if type(repeat_route) is not bool:
        raise ValueError('repeat_route must be boolean')
    if node_rest_model is not None and (rest_plan or c.rest_duration_s):
        raise ValueError('State-based node rests cannot combine with other rest schedules')
    if rest_plan and c.rest_duration_s:
        raise ValueError('Node rests and periodic rests cannot be combined')
    for index, duration in rest_plan.items():
        if (type(index) is not int or not 0 <= index < len(c.route)-(0 if repeat_route else 1)
                or isinstance(duration,bool) or not isinstance(duration,(int,float))
                or not isfinite(duration) or duration <= 0):
            raise ValueError('Node rests require a nonterminal segment index and positive seconds')
    allowed = ('in_domain','assumption_based')
    if extrapolation_approval is not None:
        if not isinstance(extrapolation_approval,str) or not extrapolation_approval.strip():
            raise ValueError('Explicit nonempty extrapolation approval record required')
        allowed += ('extrapolation',)
    if (not c.accepted_domain_statuses or
            any(s not in allowed for s in c.accepted_domain_statuses)):
        raise ValueError('Only in_domain and explicitly approved assumption_based may be accepted')
    numeric = [c.initial_fatigue, c.fatigue_limit, c.initial_battery_Wh,
               c.resting_metabolic_W, c.reference_net_metabolic_W,
               c.accumulation_per_s, c.recovery_per_s, c.walk_interval_s,
               c.rest_duration_s, c.dt_s, c.max_time_s, c.event_time_tolerance_s]
    if not all(isfinite(x) for x in numeric):
        raise ValueError('Non-finite configuration')
    if (not c.route or min(numeric) < 0 or c.fatigue_limit <= 0
            or c.reference_net_metabolic_W <= 0 or c.dt_s <= 0
            or c.max_time_s <= 0 or c.walk_interval_s <= 0
            or c.event_time_tolerance_s <= 0):
        raise ValueError('Invalid configuration')
    for seg in c.route:
        if not all(isfinite(x) for x in (seg.length_m, seg.slope_deg, seg.speed_m_s)):
            raise ValueError('Non-finite segment')
        if seg.length_m <= 0 or seg.speed_m_s <= 0 or abs(seg.slope_deg) >= 90:
            raise ValueError('Invalid segment')
    recovery_params = RecoveryParameters(c.recovery_per_s)
    state = State(0, 0, 0, 0, c.initial_fatigue, c.initial_battery_Wh, 0)
    trajectory = []
    cycle = 0
    index, boundary, mode, mode_left = 0, c.route[0].length_m, 'walk', c.walk_interval_s
    rest_context = None
    if initial_state is not None:
        if not repeat_route or not isinstance(initial_state,State):
            raise ValueError('Restart requires State and periodic route')
        vals=tuple(vars(initial_state).values())
        if not all(isfinite(v) and v>=0 for v in vals) or initial_state.fatigue>c.fatigue_limit:
            raise ValueError('Invalid restart state')
        state=initial_state
        cursor=route_cursor(c.route,state.distance_m)
        index,cycle=cursor['segment_index'],cursor['cycle_index']
        boundary=cycle*sum(x.length_m for x in c.route)+sum(x.length_m for x in c.route[:index+1])
        context=initial_context or {}
        mode=context.get('mode','walk');mode_left=context.get('mode_remaining_s',c.walk_interval_s)
        rest_context=context.get('rest_context')
        if mode not in ('walk','rest') or not isfinite(mode_left) or mode_left<0:
            raise ValueError('Invalid restart mode context')
        if mode_left<=1e-9:mode,mode_left,rest_context='walk',c.walk_interval_s,None
    elif initial_context is not None:
        raise ValueError('Mode context requires initial_state')
    if target_distance_m is not None:
        if not isfinite(target_distance_m) or target_distance_m < state.distance_m-1e-7:
            raise ValueError('Target must be finite and not behind state')
    def finish(reason):
        return dict(final_state=state, stop_reason=reason, trajectory=trajectory,
                    numerical_method='piecewise-frozen rates; exact rest decay',
                    rest_after_segments=rest_plan,
                    extrapolation_approval=extrapolation_approval,
                    repeat_route=repeat_route, completed_cycles=cycle,
                    scientific_validation='not performed',
                    resume_context=dict(mode=mode,mode_remaining_s=max(0.,mode_left),
                                        rest_context=rest_context,
                                        pending_boundary_index=(index if mode=='walk' and abs(state.distance_m-boundary)<1e-7 else None)))
    battery_hit = c.battery_enabled and state.battery_Wh <= 0
    fatigue_hit = state.fatigue >= c.fatigue_limit
    if target_distance_m is not None and abs(state.distance_m-target_distance_m)<=1e-7:
        return finish('simultaneous_target_fatigue' if fatigue_hit else 'target_already_reached')
    if battery_hit or fatigue_hit:
        return finish('simultaneous' if battery_hit and fatigue_hit else
                      'battery_depleted' if battery_hit else 'fatigue_limit')
    pending=(initial_context or {}).get('pending_boundary_index')
    if pending is not None and node_rest_model is not None:
        if type(pending) is not int or not 0<=pending<len(c.route):raise ValueError('Invalid pending boundary')
        seconds=node_rest_model(state,pending,c)
        if not isfinite(seconds) or seconds<0:raise ValueError('Invalid rest duration')
        if seconds:
            mode,mode_left='rest',seconds
            rest_context=dict(start_time_s=state.time_s,planned_duration_s=seconds)
    while state.time_s < c.max_time_s:
        seg = c.route[index]
        ratio = 1.0
        if mode == 'walk' and speed_ratio_model is not None:
            ratio = speed_ratio_model(state, seg)
            if (isinstance(ratio,bool) or not isinstance(ratio,(int,float))
                    or not isfinite(ratio) or not 0 < ratio <= 1):
                raise ValueError('Speed ratio must be finite and in (0,1]')
            if isinstance(seg, StairSegment):
                seg = replace(seg,cadence_footfalls_s=seg.cadence_footfalls_s*ratio)
            elif isinstance(seg, Segment):
                seg = replace(seg,speed_m_s=seg.speed_m_s*ratio)
            else:
                raise ValueError('Unsupported segment type for speed adaptation')
        assist = policy(state, seg, mode)
        p = energy_model(c.person, seg, c.device, state, mode, assist)
        if (not all(isfinite(v) and v >= 0 for v in
                    (p.P_met_W, p.P_assist_W, p.P_electric_W))
                or p.domain_status not in c.accepted_domain_statuses or not p.source_ids):
            raise ValueError('Invalid or unsupported energy output')
        if not c.battery_enabled and (p.P_electric_W or p.P_assist_W):
            raise ValueError('Unpowered baseline cannot supply powered assistance')
        speed = seg.speed_m_s if mode == 'walk' else 0
        rate = (c.accumulation_per_s * max(
            (p.P_met_W-c.resting_metabolic_W)/c.reference_net_metabolic_W, 0)
            if mode == 'walk' else 0)
        horizon = min(c.dt_s, mode_left, c.max_time_s-state.time_s)
        if speed:
            horizon = min(horizon, (boundary-state.distance_m)/speed)
        tb = (state.battery_Wh*3600/p.P_electric_W
              if c.battery_enabled and p.P_electric_W > 0 else float('inf'))
        tf = ((c.fatigue_limit-state.fatigue)/rate if rate > 0 else float('inf'))
        tt=((target_distance_m-state.distance_m)/speed
            if target_distance_m is not None and speed else float('inf'))
        h = min(horizon, tb, tf, tt)
        # A tie is a time-based numerical classification, not an extra integration step.
        bh = tb <= h + c.event_time_tolerance_s
        fh = tf <= h + c.event_time_tolerance_s
        old = state
        dh = speed*sin(radians(seg.slope_deg))*h
        state = State(old.time_s+h, old.distance_m+speed*h, old.elevation_m+dh,
                      old.ascent_m+max(dh, 0),
                      old.fatigue+rate*h if mode == 'walk' else
                      fatigue_after_rest(old.fatigue,h,recovery_params),
                      max(0, old.battery_Wh-p.P_electric_W*h/3600)
                      if c.battery_enabled else old.battery_Wh,
                      old.metabolic_J+p.P_met_W*h)
        trajectory.append(dict(start=old, end=state, mode=mode, power=p,
                               segment_index=index, speed_m_s=speed,
                               cycle_index=cycle,
                               speed_ratio=ratio if mode=='walk' else 0,
                               cadence_risers_min=(seg.cadence_footfalls_s*seg.stairs_per_footfall*60
                                                   if mode=='walk' and isinstance(seg,StairSegment) else None)))
        th=target_distance_m is not None and tt<=h+c.event_time_tolerance_s
        if th:
            mode_left-=h
            return finish('simultaneous_target_fatigue' if fh else 'target_reached')
        if bh or fh:
            mode_left-=h
            return finish('simultaneous' if bh and fh else
                          'battery_depleted' if bh else 'fatigue_limit')
        if speed and state.distance_m >= boundary-1e-9:
            completed_index = index
            index += 1
            if index == len(c.route):
                if not repeat_route:
                    return finish('route_completed')
                index = 0
                cycle += 1
            boundary += c.route[index].length_m
            rest_seconds = rest_plan.get(completed_index,0)
            if node_rest_model is not None:
                rest_seconds = node_rest_model(state,completed_index,c)
                if (isinstance(rest_seconds,bool) or not isinstance(rest_seconds,(int,float))
                        or not isfinite(rest_seconds) or rest_seconds < 0):
                    raise ValueError('Node rest callback must return finite nonnegative seconds')
            if rest_seconds > 0:
                mode, mode_left = 'rest', rest_seconds
                rest_context=dict(start_time_s=state.time_s,planned_duration_s=rest_seconds)
                continue
        mode_left -= h
        if mode_left <= 1e-9:
            if mode == 'walk' and c.rest_duration_s > 0:
                mode, mode_left = 'rest', c.rest_duration_s
                rest_context=dict(start_time_s=state.time_s,planned_duration_s=c.rest_duration_s)
            else:
                mode, mode_left = 'walk', c.walk_interval_s
                rest_context=None
    return finish('time_limit')
