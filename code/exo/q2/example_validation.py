"""Run: python code/exo/q2/example_validation.py. No files are created."""
from route_api import load_case
from validation_api import validate_case

if __name__=='__main__':
    report=validate_case(load_case('rescue-T4-F0.2'))
    print('Passed:',report['passed'])
    print('Failed checks:',report['failed_checks'])
    print(report['summary'])
