"""Show remaining terrain and actual fatigue use, without extrapolating failures."""
import argparse,json,hashlib
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

def main():
    p=argparse.ArgumentParser();p.add_argument('--run',type=Path,required=True);p.add_argument('--output',type=Path);a=p.parse_args();assert json.loads((a.run/'verification.json').read_text())['passed']
    data=json.loads((a.run/'details.json').read_text());lookup={d['summary']['case_id']:d for d in data}
    keys=['tourist-T1-F0','tourist-T1-F0.2','tourist-T1-F0.4','tourist-T1-F0.4-C0.8','tourist-T1-F0.2-C1.2','tourist-T0-F0.2']
    selected=[lookup[k] for k in keys];out=a.output or a.run/'figures';out.mkdir(exist_ok=False)
    colors={'ramp':'#83C7DC','stairs':'#4F93C2','level':'#FDC567'}
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'pdf.fonttype':42,'svg.fonttype':'none'})
    fig,(ax,bx)=plt.subplots(1,2,figsize=(11.5,4.6),layout='constrained',sharey=True,gridspec_kw={'width_ratios':[1.4,1]})
    labels=[]
    for y,d in enumerate(selected):
        s=d['summary'];labels.append(f"{s['terrain']}  C={s['capacity_scale']:g}  $F_0$={s['initial_fatigue']:g}")
        for seg in d['profile']:
            ax.barh(y,seg['length_m'],left=seg['start_m'],height=.48,color=colors[seg['kind']],edgecolor='white',linewidth=.6)
        unused=s['required_distance_m']-s['actual_distance_m']
        if unused>1e-6:ax.barh(y,unused,left=s['actual_distance_m'],height=.48,color='white',alpha=.72,hatch='///',edgecolor='#B5BDC2',linewidth=.4)
        failed=s['stop_reason']=='fatigue_limit'
        ax.plot(s['actual_distance_m'],y,marker='^' if failed else 'o',ms=7,color='#EF6F6C' if failed else '#2E5D87',markeredgecolor='#243C4D',zorder=4)
        left=0
        for kind in ('ramp','stairs','level'):
            used=d['costs'][kind]['fatigue_increment'];bx.barh(y,used,left=left,height=.48,color=colors[kind],edgecolor='white',linewidth=.6);left+=used
        bx.plot([left,s['fatigue_budget']],[y,y],color='#8998A2',lw=1,zorder=0)
        bx.plot(s['fatigue_budget'],y,marker='|',color='#172938',ms=17,mew=1.8)
    ax.set(yticks=range(len(labels)),yticklabels=labels,xlabel='Distance from depletion (m)',title='Remaining route')
    bx.set(xlabel=r'Fatigue increment $\Delta F$',title='Fatigue budget')
    ax.invert_yaxis()
    for axis in (ax,bx):axis.spines[['top','right']].set_visible(False);axis.grid(axis='x',color='#E2E7EA',lw=.6);axis.set_axisbelow(True)
    handles=[Patch(facecolor=colors[k],label=k.capitalize()) for k in ('stairs','level')]+[Patch(facecolor='white',hatch='///',edgecolor='#B5BDC2',label='Not traversed'),Line2D([],[],marker='o',ls='',color='#2E5D87',label='Platform reached'),Line2D([],[],marker='^',ls='',color='#EF6F6C',label='Fatigue limit'),Line2D([],[],marker='|',ls='',color='#172938',markersize=11,label='Available margin')]
    fig.legend(handles=handles,loc='outside upper center',ncol=6,frameon=False,columnspacing=1.2)
    for ext in ('png','pdf','svg'):fig.savefig(out/f'fatigue-route-mechanism.{ext}',dpi=300)
    plt.close(fig)
    (out/'metadata.json').write_text(json.dumps(dict(case_ids=keys,selection='four failures and two illustrative tourist comparisons, not a balanced causal experiment',source_sha256=hashlib.sha256((a.run/'details.json').read_bytes()).hexdigest(),script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),matplotlib=matplotlib.__version__,numpy=np.__version__,random_seed='not applicable',note='Hatched road is not traversed. Fatigue bars integrate actual traversal only; no beyond-limit extrapolation.'),indent=2),encoding='utf-8')
    print(out)
if __name__=='__main__':main()
