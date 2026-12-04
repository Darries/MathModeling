"""Joint-specific sagittal net-moment screening; pure standard library.

2026-12-02 user approved: per-side hip/knee/ankle, absolute moment,
strict exceedance of a supplied threshold; synchronous same-axis subtraction.
Mass-scaled literature templates are separately approved assumption estimates.
No file, network, subprocess, fatigue derating, or power-to-peak inference.
"""
from math import isfinite

MODEL_VERSION = 'q3-joint-0.1'

def finite(value, label):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not isfinite(value):
        raise ValueError(f'{label} must be a finite number')
    return float(value)

def vector(values, label):
    return [finite(v, label) for v in values]

def joint_risk(time_s, demand_Nm, assist_Nm, *, metadata, assist_metadata,
               threshold_Nm, max_gap_s, source_ids, data_status):
    """Analyze one joint/side/axis over its observed interval.

    Demand already includes body, load and device once. Assist is the delivered
    interaction moment, not motor-shaft torque. Both are piecewise linear on
    the exact same grid; no interpolation between separate clocks is hidden.
    Peak is a sampled/PWL peak, not a guaranteed intersample physiological peak.
    """
    required = ('joint', 'side', 'plane', 'positive_direction', 'units')
    for key in required:
        if not metadata.get(key) or metadata.get(key) != assist_metadata.get(key):
            raise ValueError(f'Missing or mismatched joint metadata: {key}')
    if metadata['joint'] not in ('hip', 'knee', 'ankle') or metadata['side'] not in ('left','right'):
        raise ValueError('Explicit hip/knee/ankle and left/right required')
    if metadata['plane'] != 'sagittal' or metadata['units'] != 'N m':
        raise ValueError('This version only supports sagittal moments in N m')
    if data_status not in ('measured_inverse_dynamics', 'literature_inverse_dynamics',
                            'assumption_estimate', 'software_fixture'):
        raise ValueError('Explicit supported evidence status required')
    if not source_ids or any(not isinstance(s, str) or not s for s in source_ids):
        raise ValueError('Nonempty source identifiers required')
    threshold = finite(threshold_Nm, 'threshold_Nm')
    gap = finite(max_gap_s, 'max_gap_s')
    if threshold <= 0 or gap <= 0:
        raise ValueError('Threshold and maximum gap must be positive')
    time, demand, assist = (vector(v,n) for v,n in
                            [(time_s,'time_s'),(demand_Nm,'demand_Nm'),(assist_Nm,'assist_Nm')])
    if len(time) < 2 or len(time) != len(demand) or len(time) != len(assist):
        raise ValueError('At least two aligned samples required')
    if any(not 0 < b-a <= gap for a,b in zip(time,time[1:])):
        raise ValueError('Times must increase; missing-data gaps are not bridged')
    human = [finite(d-u, 'human moment') for d,u in zip(demand,assist)]
    peak_index = max(range(len(time)), key=lambda i: abs(human[i]))
    duration = integral = 0.0
    onset = None
    for i,(a,b) in enumerate(zip(human,human[1:])):
        cuts = [0.0, 1.0]
        if b != a:
            cuts += [(level-a)/(b-a) for level in (-threshold,threshold)
                     if 0 < (level-a)/(b-a) < 1]
        cuts.sort()
        dt = time[i+1]-time[i]
        for lo,hi in zip(cuts,cuts[1:]):
            if abs(a+(b-a)*(lo+hi)/2) > threshold:
                duration += (hi-lo)*dt
                e0 = max(0.0, abs(a+(b-a)*lo)-threshold)
                e1 = max(0.0, abs(a+(b-a)*hi)-threshold)
                integral += (e0+e1)/2*(hi-lo)*dt
                if onset is None:
                    onset = time[i]+lo*dt
    peak = abs(human[peak_index])
    return dict(model_version=MODEL_VERSION, metadata=dict(metadata),
                data_status=data_status, domain_status='assumption_based' if data_status=='assumption_estimate' else data_status,
                threshold_Nm=threshold, source_ids=list(source_ids),
                time_s=time, human_Nm=human, peak_human_moment_Nm=peak,
                peak_signed_human_moment_Nm=human[peak_index], peak_time_s=time[peak_index],
                peak_excess_Nm=max(0.0,peak-threshold), peak_ratio=peak/threshold,
                exceedance_duration_s=duration, excess_integral_Nm_s=integral,
                observed_duration_s=time[-1]-time[0],
                exceedance_fraction=duration/(time[-1]-time[0]),
                first_exceedance_boundary_s=onset, overloaded=peak>threshold,
                coverage='observed interval only; piecewise-linear samples',
                clinical_safety_claim=False)

def scale_template(moment_Nm_per_kg, *, body_mass_kg, load_kg, device_mass_kg,
                   normalization, approval_id):
    """Approved fixed-shape, total-carried-mass scenario approximation.

    A body-mass-normalized unloaded template becomes (m+L+D)*template.
    This is NOT the source's normalization rule or load-response validation.
    Never apply this to an already loaded template or add another mass penalty.
    """
    if normalization != 'unloaded_body_mass' or not approval_id:
        raise ValueError('Requires unloaded body-mass template and approval ID')
    m,L,D = [finite(x,'mass') for x in (body_mass_kg,load_kg,device_mass_kg)]
    if m <= 0 or L < 0 or D < 0:
        raise ValueError('Invalid body/load/device mass')
    return [(m+L+D)*x for x in vector(moment_Nm_per_kg,'template')]

def template_domain(request, source_condition):
    """Exact condition gate; no unapproved geometry/speed extrapolation.

    Conditions use path speed in m/s. Stair source speeds, if inferred from
    two risers per stride, are explicitly geometry-derived descriptors.
    A field not available from the source is a coverage gap, not a match.
    """
    kind=request.get('kind')
    if kind not in ('ramp','stairs') or source_condition.get('kind')!=kind:
        return dict(supported=False,reasons=['Terrain type mismatch or missing'])
    keys=['path_speed_m_s']+(['slope_deg'] if kind=='ramp' else ['riser_m','tread_m'])
    reasons=[]
    for key in keys:
        if key not in request or key not in source_condition:
            reasons.append('Missing '+key)
        elif abs(finite(request[key],key)-finite(source_condition[key],key))>1e-8:
            reasons.append('Unmatched '+key+'; no extrapolation implemented')
    return dict(supported=not reasons,reasons=reasons)

def feasible_assist(demand_Nm, *, threshold_Nm, lower_Nm, upper_Nm):
    """Exact pointwise interval intersection and minimum-|u| solution.

    |d-u| <= T iff d-T <= u <= d+T. Hardware/power/phase bounds must
    already be included in [lower,upper]. No torque-rate/battery guarantee.
    """
    d,T,lo,hi = [finite(x,'interval input') for x in
                 (demand_Nm,threshold_Nm,lower_Nm,upper_Nm)]
    if T <= 0 or lo > hi:
        raise ValueError('Invalid threshold or actuator bounds')
    a,b = max(d-T,lo), min(d+T,hi)
    if a > b:
        u = min(max(d,lo),hi)
        return dict(feasible=False,lower_Nm=None,upper_Nm=None,command_Nm=None,
                    minimum_possible_abs_human_Nm=abs(d-u),
                    residual_excess_Nm=max(abs(d-u)-T,0.0))
    u = min(max(0.0,a),b)
    return dict(feasible=True,lower_Nm=a,upper_Nm=b,command_Nm=u,
                minimum_possible_abs_human_Nm=max(0.0,lo-d,d-hi),
                residual_excess_Nm=0.0)

def ideal_relief(demand_Nm, *, threshold_Nm):
    """Minimum-magnitude same-axis torque with no actuator limits.

    Algebraic requirement only; its negative-work parts may be unavailable
    under Q1's positive-power-only assumptions. Not a device performance claim.
    """
    d,T=finite(demand_Nm,'demand_Nm'),finite(threshold_Nm,'threshold_Nm')
    if T <= 0:
        raise ValueError('Positive threshold required')
    return d-min(max(d,-T),T)

def interaction_work(time_s, moment_Nm, angular_velocity_rad_s):
    """Integrate positive/negative product of two PWL histories exactly.

    Split at zeros of moment and velocity. Their product is quadratic, so
    endpoint trapezoids alone are not exact. Zero angular velocity never
    requires division; static torque remains possible at zero mechanical work.
    """
    t,u,w=(vector(v,n) for v,n in [(time_s,'time'),(moment_Nm,'moment'),(angular_velocity_rad_s,'velocity')])
    if len(t)<2 or len(t)!=len(u) or len(t)!=len(w) or any(b<=a for a,b in zip(t,t[1:])):
        raise ValueError('Aligned increasing time series required')
    positive=negative=negative_duration=0.0
    for i,dt in enumerate(b-a for a,b in zip(t,t[1:])):
        a,b,c,d=u[i],u[i+1]-u[i],w[i],w[i+1]-w[i]
        cuts=[0.0,1.0]
        for offset,slope in [(a,b),(c,d)]:
            if slope and 0 < -offset/slope < 1: cuts.append(-offset/slope)
        cuts=sorted(set(cuts))
        def primitive(s): return a*c*s+(a*d+b*c)*s*s/2+b*d*s*s*s/3
        for lo,hi in zip(cuts,cuts[1:]):
            value=dt*(primitive(hi)-primitive(lo))
            mid=(lo+hi)/2
            if (a+b*mid)*(c+d*mid)>=0: positive+=max(0.0,value)
            else: negative+=min(0.0,value); negative_duration+=(hi-lo)*dt
    return dict(positive_work_J=positive,negative_work_J=negative,
                negative_power_duration_s=negative_duration,
                average_positive_power_W=positive/(t[-1]-t[0]))

def planar_segment(*, mass_kg, inertia_kg_m2, com_m, proximal_m, distal_m,
                   com_accel_m_s2, angular_accel_rad_s2, gravity_m_s2,
                   distal_force_N, distal_moment_Nm, external_loads):
    """One Newton-Euler segment, x forward/y up, CCW moment positive.

    Forces/moments are applied TO this segment. external_loads is a list of
    (application_point_xy_m, force_xy_N, free_moment_Nm). No anthropometric
    defaults. Chain recursion uses minus the child's proximal wrench.
    A segment moment is a NET moment, not muscle force or contact pressure.
    """
    m,I=finite(mass_kg,'mass'),finite(inertia_kg_m2,'inertia')
    if m < 0 or I < 0:
        raise ValueError('Negative segment mass or inertia')
    def xy(v):
        w=vector(v,'xy')
        if len(w)!=2: raise ValueError('Expected two coordinates')
        return w
    c,p,d,a,g,Fd=map(xy,(com_m,proximal_m,distal_m,com_accel_m_s2,gravity_m_s2,distal_force_N))
    loads=[(xy(point),xy(force),finite(moment,'free moment')) for point,force,moment in external_loads]
    Fp=[m*(a[k]-g[k])-Fd[k]-sum(F[k] for _,F,_ in loads) for k in range(2)]
    def cross(point,force):
        return (point[0]-c[0])*force[1]-(point[1]-c[1])*force[0]
    Mp=I*finite(angular_accel_rad_s2,'angular accel')-finite(distal_moment_Nm,'distal moment')
    Mp-=cross(p,Fp)+cross(d,Fd)+sum(cross(point,F)+moment for point,F,moment in loads)
    return dict(proximal_force_N=Fp,proximal_moment_Nm=Mp)
