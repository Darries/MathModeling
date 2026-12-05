import copy,json,math,unittest
from run_b_sensitivity import build_cases,DESIGN

class DesignChecks(unittest.TestCase):
    def test_no_baseline_mutation_and_exact_design(self):
        d=json.loads(DESIGN.read_text());before=copy.deepcopy(d);cases=build_cases(d)
        self.assertEqual(d,before);self.assertEqual(len(cases),36)
        self.assertEqual(sum(c['parameter_id']=='BASE' for c in cases),4)
        for c in cases:
            if c['parameter_id']=='P03':self.assertAlmostEqual(c['config']['recovery_per_s']*c['parameter_value']*60,math.log(2),places=14)

if __name__=='__main__':unittest.main()
