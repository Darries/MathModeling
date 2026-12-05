"""Callable team interface; delegates to the sole simulator.simulate implementation.

No output files are created. Callbacks must be side-effect-free because look-ahead
evaluates them on independent predicted states as well as the actual trajectory.
"""
import copy,json,sys
from pathlib import Path
from dataclasses import dataclass,replace,asdict
from typing import Callable
from simulator import Config,Segment,StairSegment,Power,simulate
from q1_adapter import baseline_adapter
from fatigue_feedback import with_fatigue_feedback
from rest_mode import with_explicit_rest
from assistance_policy import AssistancePolicy
from fatigue_speed import FatigueSpeedPolicy
from fixed_duration_rest import FixedDurationRestPolicy

ROOT=Path(__file__).resolve().parents[3]
Q1=ROOT/'code/exo/q1'
if not (Q1/'energy_model.py').is_file():
    raise ImportError('Q2 requires the repository Q1 model at code/exo/q1/energy_model.py; this Q2-only handoff intentionally does not bundle it.')
if str(Q1) not in sys.path:sys.path.insert(0,str(Q1))
from energy_model import energy_model

DEFAULT_MANIFEST=Path(__file__).parent/'configs/current-small4.json'
DEFAULT_APPROVAL='Shared constructed endurance-oriented model; exploratory Q1 domains explicitly retained; not human calibration'


def load_case(case_id,manifest_path=None):
    """Read one uniquely named input case; return an independent editable dict."""
    path=DEFAULT_MANIFEST if manifest_path is None else Path(manifest_path)
    design=json.loads(path.read_text(encoding='utf-8'))
    matches=[c for c in design['cases'] if c['case_id']==case_id]
    if len(matches)!=1:raise ValueError(f'Expected exactly one case named {case_id!r}; found {len(matches)}')
    return copy.deepcopy(matches[0])


@dataclass
class PreparedSimulation:
    config: Config
    energy_callback: Callable
    assistance_callback: Callable
    motion_callback: Callable
    rest_callback: FixedDurationRestPolicy
    approval: str

    @property
    def kwargs(self):
        return dict(repeat_route=True,node_rest_model=self.rest_callback,
                    speed_ratio_model=self.motion_callback,extrapolation_approval=self.approval)


def prepare_simulation(case,*,dt_s=.5,assistance_policy=None):
    """Assemble approved model components without integrating or writing files.

    Changing physiology requires an explicit edited input, not hidden defaults.
    The .41 mapping, 23W default command cap and .10 feedback match this candidate.
    """
    case=copy.deepcopy(case)
    values=dict(case['config'])
    values['route']=tuple(StairSegment(**s) if 'riser_m' in s else Segment(**s) for s in values['route'])
    values['accepted_domain_statuses']=tuple(values['accepted_domain_statuses'])
    config=replace(Config(**values),dt_s=dt_s)
    if config.rest_duration_s!=0:raise ValueError('Use only the configured fixed-duration platform rest protocol')
    rest=case['rest']
    if rest.get('type')!='fixed_duration_platform_lookahead':raise ValueError('Unsupported rest protocol')
    motion=FatigueSpeedPolicy(**case['speed_policy'],provenance='approved constructed slowdown')
    if assistance_policy is None:
        p=case['assistance_mechanical_W']
        assistance_policy=AssistancePolicy('terrain',p['ramp'],p['stairs'],p['level'],.41,23,'approved constructed commands')
    if not callable(assistance_policy):raise ValueError('assistance_policy must be callable')
    standby=config.device['auxiliary_W']
    callback=with_explicit_rest(with_fatigue_feedback(baseline_adapter(energy_model),config.resting_metabolic_W,lambda f:1+.1*f,'B-gamma-.1'),
                               lambda *a:Power(config.resting_metabolic_W,0,standby,'assumption_based',('B-supported-seated-rest',)))
    approval=case.get('approval',DEFAULT_APPROVAL)
    policy=FixedDurationRestPolicy(rest['trigger'],rest['duration_s'],tuple(case['platform_indices']),callback,assistance_policy,motion,approval)
    return PreparedSimulation(config,callback,assistance_policy,motion,policy,approval)


def simulate_route(case,*,dt_s=.5,assistance_policy=None):
    """Run a configured Q2 ascent and return trajectory, stop, states and summary.

    case: full case dict, e.g. load_case('rescue-T4-F0.2').
    assistance_policy: optional pure callback(state, actual_segment, mode)->dict.
    No file output, no Q3 restart, no parameter optimization or human calibration.
    One call uses one timestep; batch runner separately checks 1s versus .5s.
    """
    p=prepare_simulation(case,dt_s=dt_s,assistance_policy=assistance_policy)
    result=simulate(p.config,p.energy_callback,p.assistance_callback,**p.kwargs)
    walk=rest=0.;rest_count=0;previous_mode=None
    for step in result['trajectory']:
        duration=step['end'].time_s-step['start'].time_s
        if step['mode']=='rest':
            rest+=duration
            if previous_mode!='rest':rest_count+=1
        else:walk+=duration
        previous_mode=step['mode']
    end=result['final_state']
    result.update(config=asdict(p.config),q3_restart_policy=('shared_default' if assistance_policy is None else 'custom'),decision_log=copy.deepcopy(p.rest_callback.decisions),
                  initial_state=asdict(result['trajectory'][0]['start']) if result['trajectory'] else asdict(end),
                  summary=dict(case_id=case.get('case_id'),stop_reason=result['stop_reason'],time_s=end.time_s,
                               walking_time_s=walk,rest_time_s=rest,rest_count=rest_count,distance_m=end.distance_m,
                               elevation_m=end.elevation_m,ascent_m=end.ascent_m,fatigue=end.fatigue,battery_Wh=end.battery_Wh,
                               metabolic_J=end.metabolic_J))
    return result
