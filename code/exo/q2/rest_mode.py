"""Explicit rest dispatch; no assumed resting load or standby power."""
from math import isfinite
from simulator import Power


def with_explicit_rest(walking_model,rest_model):
    """Models share simulator callback signature; rest_model must return Power.

    Recovery of F stays in the simulator, independent of rest energy accounting.
    """
    def dispatch(person,segment,device,state,mode,assist):
        if mode=='walk':
            return walking_model(person,segment,device,state,mode,assist)
        if mode!='rest':raise ValueError('Unknown movement mode')
        p=rest_model(person,segment,device,state,mode,assist)
        if (not all(isfinite(x) and x>=0 for x in
                    (p.P_met_W,p.P_assist_W,p.P_electric_W))
                or p.P_assist_W!=0 or not p.source_ids):
            raise ValueError('Rest requires finite power, zero assistance and provenance')
        return p
    return dispatch
