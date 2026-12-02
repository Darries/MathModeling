"""Prototype: piecewise-frozen walking rates and exact exponential rest recovery.

No physiological defaults or production energy model are supplied.
"""
from dataclasses import dataclass
from math import sin, radians, exp, isfinite, hypot, atan2, degrees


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


def simulate(config, energy_model, policy):
    """energy_model(person, segment, device, state, mode, assist) -> Power.

    Policy(state, segment, mode) returns caller-defined assist settings.
    Callback may wrap A's baseline with B's feedback adapter; no repeated correction.
    Stairs use diagonal geometry; callback must distinguish segment.kind.
    At a boundary rest uses the upcoming segment; mode='rest' must govern power.
    """
    c = config
    if (not c.accepted_domain_statuses or
            any(s not in ('in_domain','assumption_based') for s in c.accepted_domain_statuses)):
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
    state = State(0, 0, 0, 0, c.initial_fatigue, c.initial_battery_Wh, 0)
    trajectory = []
    def finish(reason):
        return dict(final_state=state, stop_reason=reason, trajectory=trajectory,
                    numerical_method='piecewise-frozen rates; exact rest decay',
                    scientific_validation='not performed')
    battery_hit = c.battery_enabled and state.battery_Wh <= 0
    fatigue_hit = state.fatigue >= c.fatigue_limit
    if battery_hit or fatigue_hit:
        return finish('simultaneous' if battery_hit and fatigue_hit else
                      'battery_depleted' if battery_hit else 'fatigue_limit')
    index, boundary, mode, mode_left = 0, c.route[0].length_m, 'walk', c.walk_interval_s
    while state.time_s < c.max_time_s:
        seg = c.route[index]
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
        h = min(horizon, tb, tf)
        # A tie is a time-based numerical classification, not an extra integration step.
        bh = tb <= h + c.event_time_tolerance_s
        fh = tf <= h + c.event_time_tolerance_s
        old = state
        dh = speed*sin(radians(seg.slope_deg))*h
        state = State(old.time_s+h, old.distance_m+speed*h, old.elevation_m+dh,
                      old.ascent_m+max(dh, 0),
                      old.fatigue+rate*h if mode == 'walk' else
                      old.fatigue*exp(-c.recovery_per_s*h),
                      max(0, old.battery_Wh-p.P_electric_W*h/3600)
                      if c.battery_enabled else old.battery_Wh,
                      old.metabolic_J+p.P_met_W*h)
        trajectory.append(dict(start=old, end=state, mode=mode, power=p,
                               segment_index=index))
        if bh or fh:
            return finish('simultaneous' if bh and fh else
                          'battery_depleted' if bh else 'fatigue_limit')
        if speed and state.distance_m >= boundary-1e-9:
            index += 1
            if index == len(c.route):
                return finish('route_completed')
            boundary += c.route[index].length_m
        mode_left -= h
        if mode_left <= 1e-9:
            if mode == 'walk' and c.rest_duration_s > 0:
                mode, mode_left = 'rest', c.rest_duration_s
            else:
                mode, mode_left = 'walk', c.walk_interval_s
    return finish('time_limit')
