"""Vector schematic of the existing Q3 protocol; no simulated data."""
from pathlib import Path
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

OUT=Path(__file__).resolve().parent
fig,ax=plt.subplots(figsize=(10,4.6))
ax.set(xlim=(0,10),ylim=(0,4.6));ax.axis('off')
def box(x,y,w,h,text,color='#C9EDE8',dashed=False):
    ax.add_patch(FancyBboxPatch((x,y),w,h,boxstyle='round,pad=0.08,rounding_size=0.07',
        linewidth=1,edgecolor='#2E5D87',facecolor=color,linestyle='--' if dashed else '-'))
    ax.text(x+w/2,y+h/2,text,ha='center',va='center',fontsize=10,color='#18394C')
def arrow(a,b,dashed=False):
    ax.add_patch(FancyArrowPatch(a,b,arrowstyle='-|>',mutation_scale=12,color='#2E5D87',
        linewidth=1.1,linestyle='--' if dashed else '-'))
box(.15,1.65,2.2,1.1,'Q2 depletion state\nPerson, terrain, speed\nFatigue and device mass')
box(3,3.1,2.55,.7,'Powered wear: $P_{on}$','#83C7DC')
box(3,2.05,2.55,.7,'Unpowered wear: $P_{off}$','#C9EDE8')
box(3,1,2.55,.7,'No device: $P_{none}$','#FFF4D9')
for y in (3.45,2.4,1.35):arrow((2.43,2.2),(2.92,y))
ax.text(4.28,4.12,'Same person, terrain, speed and fatigue',ha='center',fontsize=10)
box(6.5,2.85,3.2,1.1,'Retained-mass burden\n$\Delta P_{carry}=P_{off}-P_{none}$','#FFF4D9')
box(6.5,1.35,3.2,1.1,'Loss of assistance\n$\Delta P_{loss}=P_{off}-P_{on}$','#FDC567')
arrow((5.63,2.4),(6.42,3.4));arrow((5.63,1.35),(6.42,3.4))
arrow((5.63,2.4),(6.42,1.9));arrow((5.63,3.45),(6.42,1.9))
box(3,.08,6.7,.52,'Supplement: off-state continuation to next rest node or fatigue limit',
    '#F4F7F8',True)
arrow((2.43,1.85),(2.92,.34),True)
fig.subplots_adjust(left=.01,right=.99,bottom=.01,top=.99)
for ext in ('pdf','svg','png'):
    fig.savefig(OUT/f'risk-quantification-framework.{ext}',dpi=220,facecolor='white')
plt.close(fig)
