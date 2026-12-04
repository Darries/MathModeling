"""Deterministic mechanism diagram; run in the existing matplotlib environment."""
from pathlib import Path
import hashlib,json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch,FancyArrowPatch
O=Path(__file__).resolve().parents[1]/'figures/q2'
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':11,'pdf.fonttype':42,'svg.fonttype':'none'})
fig,ax=plt.subplots(figsize=(9,4.3));ax.set(xlim=(-.3,9.2),ylim=(-.8,4.4));ax.axis('off')
blue='#2E5D87';red='#EF6F6C';cyan='#C9EDE8'
def box(x,y,w,h,text,color):
 ax.add_patch(FancyBboxPatch((x-w/2,y-h/2),w,h,boxstyle='round,pad=0.08,rounding_size=0.08',fc=color,ec=blue,lw=1.2));ax.text(x,y,text,ha='center',va='center',fontsize=10.5)
def arrow(a,b,color=blue,label=None,xy=None,style='-'):
 ax.add_patch(FancyArrowPatch(a,b,arrowstyle='-|>',mutation_scale=13,lw=1.5,color=color,linestyle=style))
 if label:ax.text(*xy,label,ha='center',va='center',fontsize=9.5,color=color,bbox=dict(fc='white',ec='none',pad=1.2))
box(1,1.9,1.55,.75,'Fatigue $F$','#FFF4D9')
box(4,3.5,2.2,.85,'Speed / cadence\n$r(F)=\\max(0.85,1-0.15F)$',cyan)
box(7.6,3.5,2.3,.85,'Q1 energy model\n$P_{\\mathrm{met},0}(v,f,\\ldots)$','#EAF2F8')
box(7.6,1.9,2.3,.85,'Metabolic power\n$P_r+(P_{\\mathrm{met},0}-P_r)(1+\\gamma F)$','#FFF4D9')
box(4,.1,2.25,.8,'Accumulation\n$\\dot F=a\\max[(P_{\\mathrm{met}}-P_r)/P_{\\mathrm{ref}},0]$','#FCE6E4')
box(1,-.25,1.8,.65,'Rest recovery\n$\\dot F=-k_r F$',cyan)
arrow((1.7,2.3),(2.9,3.2),label='Slowing (−)',xy=(1.95,3.05))
arrow((5.2,3.5),(6.35,3.5),label='Motion',xy=(5.8,3.77))
arrow((7.6,3),(7.6,2.41))
arrow((1.85,1.9),(6.35,1.9),red,'Metabolic amplification (+)',(4.05,2.12))
arrow((7.1,1.4),(5.1,.5),red)
arrow((2.8,.35),(1.55,1.45),red,'Fatigue gain (+)',(1.85,.72))
arrow((1,.15),(1,1.44),blue)
fig.subplots_adjust(left=.01,right=.99,top=.98,bottom=.03)
for ext in ('pdf','svg','png'):fig.savefig(O/f'fatigue-feedback.{ext}',dpi=300,bbox_inches='tight',pad_inches=.08)
plt.close(fig)
print('Saved PDF/SVG/PNG fatigue feedback diagram')
