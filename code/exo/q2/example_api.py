"""Run from repository root: python code/exo/q2/example_api.py."""
from route_api import load_case,simulate_route

if __name__=='__main__':
    case=load_case('rescue-T4-F0.2')
    result=simulate_route(case)
    print(result['summary'])
