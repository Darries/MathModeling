import unittest
from simulator import Power,simulate
from test_simulator import config


class DomainPolicyTests(unittest.TestCase):
    def run_status(self,status,accepted):
        return simulate(config(max_time_s=1,accepted_domain_statuses=accepted),
                        lambda *a:Power(200,0,0,status,('test',)),lambda *a:{})

    def test_explicit_assumption_acceptance(self):
        r=self.run_status('assumption_based',('in_domain','assumption_based'))
        self.assertEqual(r['stop_reason'],'time_limit')
        self.assertEqual(r['trajectory'][0]['power'].domain_status,'assumption_based')

    def test_default_rejects_assumptions(self):
        with self.assertRaises(ValueError):self.run_status('assumption_based',('in_domain',))

    def test_extrapolation_and_unsupported_rejected(self):
        for status in ('extrapolation','unsupported'):
            with self.assertRaises(ValueError):self.run_status(status,('in_domain','assumption_based'))
        with self.assertRaises(ValueError):self.run_status('extrapolation',('extrapolation',))
