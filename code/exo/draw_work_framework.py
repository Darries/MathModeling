"""Original workflow schematic; reference paper used for organization only."""
from pathlib import Path
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch,FancyArrowPatch
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'paper/exo-2027/figures/overview'
OUT.mkdir(parents=True,exist_ok=True)
fig,ax=plt.subplots(figsize=(10,6.7));ax.set(xlim=(0,10),ylim=(0,6.7));ax.axis('off')
def arrow(a,b,color='#526B7A'):
    ax.add_patch(FancyArrowPatch(a,b,arrowstyle='-|>',mutation_scale=12,lw=1.3,color=color))
def panel(x,y,title,items,color,fill):
    ax.add_patch(FancyBboxPatch((x,y),4.35,2.55,boxstyle='round,pad=.08',facecolor=fill,edgecolor=color,lw=1.4,linestyle=(0,(5,3))))
    ax.text(x+2.175,y+2.25,title,ha='center',va='center',fontsize=12,fontweight='bold',color=color)
    for i,t in enumerate(items):
        yy=y+1.48-i*.59
        ax.add_patch(FancyBboxPatch((x+.23,yy),3.89,.43,boxstyle='round,pad=.035',facecolor='white',edgecolor=color,lw=.8))
        ax.text(x+2.175,yy+.215,t,ha='center',va='center',fontsize=10,color='#203B4C')
        if i<2:arrow((x+2.175,yy-.035),(x+2.175,yy-.12),color)
panel(.18,3.55,'Task 1 | Energy model',[
    'Slope, stairs, speed and carried mass','Unequipped / worn / assisted states','Metabolic, mechanical and electrical power'], '#2E5D87','#F0F6FA')
panel(5.45,3.55,'Task 2 | Dynamic endurance',[
    'Shared route simulation and initial state','Fatigue feedback, recovery and battery use','First-limit ascent and stopping cause'], '#31888B','#F0F9F7')
panel(.18,.42,'Task 3 | Risk assessment',[
    'Passive load after battery depletion','Gait timing mismatch and collision loss','Joint-moment exceedance and feasibility'], '#D57D3C','#FFFAF0')
panel(5.45,.42,'Task 4 | Control and deployment',[
    'Terrain / fatigue / battery-based assistance','Joint battery-policy and hierarchical search','Fleet size, cost-benefit and charging plans'], '#487A9C','#F1F7FA')
arrow((4.65,4.82),(5.31,4.82))
arrow((2.35,3.43),(2.35,3.07))
arrow((7.62,3.43),(7.62,3.07))
arrow((4.65,1.70),(5.31,1.70))
# Q2 supplies the state and motion context for Q3, independently of Q4.
ax.annotate('',xy=(4.64,2.72),xytext=(5.35,3.62),arrowprops=dict(arrowstyle='-|>',lw=1.2,color='#526B7A'))
ax.text(5,6.53,'Tourist and rescue scenarios',ha='center',fontsize=12,color='#203B4C')
fig.subplots_adjust(left=.01,right=.99,top=.99,bottom=.01)
for ext in ('pdf','svg','png'):fig.savefig(OUT/f'our-work-framework.{ext}',dpi=230,facecolor='white',bbox_inches='tight',pad_inches=.08)
plt.close(fig)
