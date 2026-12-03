"""Explicit cycle-average mechanical power policies; no fitted device defaults."""
from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True)
class AssistancePolicy:
    name: str
    ramp_W: float
    stairs_W: float
    level_W: float
    mapping_efficiency: float
    power_cap_W: float
    provenance: str

    def __post_init__(self):
        values=(self.ramp_W,self.stairs_W,self.level_W,self.mapping_efficiency,self.power_cap_W)
        if any(isinstance(x,bool) or not isinstance(x,(int,float)) or not isfinite(x) for x in values):
            raise ValueError('Finite numeric policy inputs required')
        if min(self.ramp_W,self.stairs_W,self.level_W,self.power_cap_W)<0 or not 0<self.mapping_efficiency<=1:
            raise ValueError('Nonnegative power and mapping efficiency in (0,1] required')
        if max(self.ramp_W,self.stairs_W,self.level_W)>self.power_cap_W:
            raise ValueError('Requested average mechanical power exceeds declared cap')
        if not self.name.strip() or not self.provenance.strip():
            raise ValueError('Policy name and evidence/construction provenance required')

    def __call__(self,state,segment,mode):
        if mode=='rest':
            power=0.0
        elif mode!='walk':
            raise ValueError('Unknown movement mode')
        elif segment.kind=='stairs':
            power=self.stairs_W
        elif segment.kind=='slope' and segment.slope_deg>=0:
            power=self.level_W if segment.slope_deg==0 else self.ramp_W
        else:
            raise ValueError('Unsupported terrain for this upward/level policy')
        return dict(mechanical_W=power,mapping_efficiency=self.mapping_efficiency)

    @classmethod
    def fixed(cls,power_W,*,mapping_efficiency,power_cap_W,provenance):
        return cls('fixed-average-power',power_W,power_W,power_W,mapping_efficiency,power_cap_W,provenance)
