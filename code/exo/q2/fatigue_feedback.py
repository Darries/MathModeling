"""Member B feedback adapter. The multiplier is supplied, never calibrated here."""
from dataclasses import replace
from math import isfinite
from simulator import Power


def reference_resting_power(person):
    """Problem-reference bookkeeping baseline, NOT Q1's internal constant terms."""
    mass=person.get('body_mass_kg')
    if isinstance(mass,bool) or not isinstance(mass,(int,float)) or not isfinite(mass) or mass<=0:
        raise ValueError('Positive body_mass_kg required')
    return 1.2*mass


def decompose_baseline(gross_W, reference_rest_W):
    """Preserve A's gross output exactly; do not clamp a negative net residual."""
    if (not all(isfinite(v) for v in (gross_W,reference_rest_W))
            or reference_rest_W<0 or gross_W<reference_rest_W):
        raise ValueError('Invalid gross/reference decomposition')
    return reference_rest_W,gross_W-reference_rest_W


def with_fatigue_feedback(baseline_model, resting_metabolic_W, multiplier,
                          feedback_source_id):
    """Wrap a fatigue-free model using plan 2; preserve mechanical/electric power.

    baseline_model(person, segment, device, mode, assist) -> Power (gross metabolic).
    multiplier(F) -> dimensionless gain, g(0)=1, g(F)>=1.
    This wrapper does not choose linear/exponential gain or its parameters.
    """
    if not isfinite(resting_metabolic_W) or resting_metabolic_W < 0:
        raise ValueError('Invalid resting metabolic power')
    if not feedback_source_id or not isfinite(multiplier(0)) or abs(multiplier(0)-1)>1e-12:
        raise ValueError('Source and g(0)=1 are required')

    def corrected(person, segment, device, state, mode, assist):
        p=baseline_model(person,segment,device,mode,assist)
        if not all(isfinite(v) and v>=0 for v in
                   (p.P_met_W,p.P_assist_W,p.P_electric_W)):
            raise ValueError('Invalid baseline power')
        if mode=='rest':
            return p
        if mode!='walk' or not isfinite(state.fatigue) or state.fatigue<0:
            raise ValueError('Invalid mode or fatigue')
        gain=multiplier(state.fatigue)
        if not isfinite(gain) or gain<1 or p.P_met_W<resting_metabolic_W:
            raise ValueError('Invalid gain or baseline net metabolic power')
        rest,net=decompose_baseline(p.P_met_W,resting_metabolic_W)
        return replace(p,P_met_W=rest+net*gain,
                       source_ids=tuple(p.source_ids)+(feedback_source_id,))
    return corrected
