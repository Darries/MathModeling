"""Exact identities for the approved steady-state model; no physiological fit.

Depends on SymPy. Reads no external expressions and executes no parsed code.
Writes a fresh JSON report only. Model coefficients and scenarios are unchanged.
"""
import argparse
import json
from pathlib import Path
import platform
import sympy as s

parser=sym_parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument("--output",type=Path,required=True)
args=parser.parse_args()
if args.output.exists():
    raise FileExistsError("Use a new output file")
m,v,k,eh,em=s.symbols("m v k eta_h eta_em",positive=True)
L,D,G,p,aux,mt,ms,mf=s.symbols("L D G p aux m_t m_s m_f",nonnegative=True)
def baseline(load):
    return s.Rational(3,2)*m+2*(m+load)*(load/m)**2+k*(m+load)*(s.Rational(3,2)*v**2+s.Rational(7,20)*v*G)
dist=s.Rational(23,10)*(mt+ms)+s.Rational(23,2)*mf
P0=baseline(L)
Poff=baseline(L+D)+dist
Pon=Poff-p/eh
Pel=p/em+aux
checks=[]
def identity(name,residual):
    reduced=s.factor(s.simplify(residual))
    assert reduced==0,(name,reduced)
    checks.append(dict(name=name,residual=str(reduced),passed=True))
identity("unloaded ramp normalization",baseline(0)/m-(s.Rational(3,2)+k*(s.Rational(3,2)*v**2+s.Rational(7,20)*v*G)))
identity("zero device recovers baseline",Poff.subs({D:0,mt:0,ms:0,mf:0})-P0)
identity("positive assistance metabolic mapping",Pon-Poff+p/eh)
identity("zero assistance recovers worn baseline",Pon.subs(p,0)-Poff)
identity("electrical input separates auxiliary",Pel-p/em-aux)
identity("human output independent of drive efficiency",s.diff(Pon,em))
identity("electrical input independent of human mapping",s.diff(Pel,eh))
identity("break-even mechanical power",(Pon-P0).subs(p,eh*(Poff-P0)))
identity("relative location coefficients",dist-((s.Rational(56,10)-s.Rational(33,10))*(mt+ms)+(s.Rational(148,10)-s.Rational(33,10))*mf))
h,d,f=s.symbols("h d f",positive=True)
identity("stair vertical-speed geometry",(v*h/s.sqrt(h*h+d*d)).subs(v,f*s.sqrt(h*h+d*d))-h*f)
q=s.symbols("q",positive=True)
stair=s.Rational(6,5)*m+(m+L+D)*q+dist
identity("stair device mass counted once",s.diff(stair,D)-q)
w=s.symbols("w",real=True)
anchors=[s.Rational(1,5)*39/s.sqrt(4021),s.Rational(1,4)*39/s.sqrt(4021),s.Rational(9,25)*39/s.sqrt(4021)]
values=[s.Rational(67,10),s.Integer(8),s.Rational(2691,250)]
segments=[values[i]+(values[i+1]-values[i])*(w-anchors[i])/(anchors[i+1]-anchors[i]) for i in (0,1)]
identity("lower interpolation endpoint",segments[0].subs(w,anchors[0])-values[0])
identity("middle interpolation continuity",segments[0].subs(w,anchors[1])-segments[1].subs(w,anchors[1]))
identity("upper interpolation endpoint",segments[1].subs(w,anchors[2])-values[2])
assert all(s.diff(piece,w).is_positive is True for piece in segments)
checks.append(dict(name="both interpolation slopes positive",passed=True))
args.output.parent.mkdir(parents=True,exist_ok=True)
args.output.write_text(json.dumps(dict(python=platform.python_version(),sympy=s.__version__,
    checks=checks,assumptions="m,v,k,eta_h,eta_em>0; load, device masses, grade, assistance and auxiliary>=0; h,d,f,q>0",
    scope="symbolic identities only; no parameter approval or physiological validation"),indent=2),encoding="utf-8")
print(json.dumps(dict(symbolic_checks=len(checks),passed=True,sympy=s.__version__)))
