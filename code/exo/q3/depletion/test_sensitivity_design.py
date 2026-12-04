import unittest,json
from pathlib import Path
from sensitivity_design import variant,build_cases
from depletion_api import ROOT
from route_api import prepare_simulation

class DesignTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.design=json.loads((ROOT/'code/exo/q2/configs/factorial90.json').read_text());cls.base=next(c for c in cls.design['cases'] if c['case_id']=='tourist-T0-F0.2')
    def test_mass_energy_distribution_and_original_unchanged(self):
        before=json.dumps(self.base,sort_keys=True);c=variant(self.base,4,.60);d=c['config']['device']
        self.assertEqual(c['config']['initial_battery_Wh'],720);self.assertEqual(d['mass_distribution_kg']['waist'],6)
        self.assertEqual(sum(d['mass_distribution_kg'].values()),8.5);self.assertEqual(d['body_mass_kg'],4.5)
        self.assertEqual(c['config']['person'],self.base['config']['person']);self.assertEqual(json.dumps(self.base,sort_keys=True),before)
    def test_efficiency_changes_electric_not_human_at_same_state(self):
        from simulator import State
        state=State(0,0,0,0,.2,360,0);powers=[]
        for efficiency in (.55,.60,.70):
            prepared=prepare_simulation(variant(self.base,2,efficiency));seg=prepared.config.route[0]
            powers.append(prepared.energy_callback(prepared.config.person,seg,prepared.config.device,state,'walk',prepared.assistance_callback(state,seg,'walk')))
        self.assertEqual(powers[0].P_met_W,powers[2].P_met_W)
        self.assertGreater(powers[0].P_electric_W,powers[1].P_electric_W);self.assertGreater(powers[1].P_electric_W,powers[2].P_electric_W)
    def test_design_is_balanced_and_baseline_unique(self):
        cases=build_cases(self.design);self.assertEqual(len(cases),36);self.assertEqual(len({c['case_id'] for c in cases}),36)
        self.assertEqual(sum(c['sensitivity_group']=='baseline' for c in cases),6)
        for c in cases:prepare_simulation(c)
    def test_invalid_ranges(self):
        for m,e in [(0,.6),(5,.6),(2,.5),(2,.71),(True,.6)]:
            with self.assertRaises(ValueError):variant(self.base,m,e)
if __name__=='__main__':unittest.main()
