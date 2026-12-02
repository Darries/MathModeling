"""Adapt explicitly reviewed Q1; never erase domain status for simulation."""
from simulator import Power


def baseline_adapter(q1_model):
    def baseline(person,segment,device,mode,assist):
        if mode!='walk':
            raise ValueError('Q1 rest mapping not delivered; explicit rest model required')
        if segment.kind=='stairs':
            if segment.direction!=1 or segment.stairs_per_footfall!=1:
                raise ValueError('Q1 supports ascending single-riser progression only')
            terrain=dict(kind='stairs',riser_m=segment.riser_m,tread_m=segment.tread_m,
                         risers_per_s=segment.cadence_footfalls_s,slope_deg=segment.slope_deg)
        else:
            terrain=dict(kind='ramp',slope_deg=segment.slope_deg,terrain_factor=1)
        estimate=q1_model(person,terrain,dict(value_m_s=segment.speed_m_s,convention='path'),
                          device,assist,dict(feedback='none',state=0))
        if estimate.P_met_W is None or estimate.domain_status=='unsupported':
            raise ValueError('Q1 unsupported: '+'; '.join(estimate.reasons))
        return Power(estimate.P_met_W,estimate.P_assist_W,estimate.P_electric_W,
                     estimate.domain_status,estimate.source_ids,
                     getattr(estimate,'model_version',''),tuple(estimate.reasons))
    return baseline
