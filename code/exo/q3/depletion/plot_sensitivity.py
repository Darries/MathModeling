"""OAT response curves with explicit first-limit markers."""
import argparse,csv,json,hashlib,math
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

def main():
    p=argparse.ArgumentParser();p.add_argument('--run',type=Path,required=True);a=p.parse_args();assert json.loads((a.run/'export-audit.json').read_text())['passed']
    rows=list(csv.DictReader((a.run/'summary.csv').open(encoding='utf-8-sig')));assert len(rows)==36;out=a.run/'figures';out.mkdir(exist_ok=False)
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'pdf.fonttype':42,'svg.fonttype':'none'})
    fig,axs=plt.subplots(2,3,figsize=(11.5,6),layout='constrained',sharey='row')
    for row,parameter in enumerate(('battery_mass_kg','efficiency')):
        selected=[r for r in rows if (float(r['efficiency'])==.6 if row==0 else float(r['battery_mass_kg'])==2)]
        upper=math.ceil(max(float(r['q2_ascent_m']) for r in selected)/1000)*1000
        for col,terrain in enumerate(('T0','T1','T4')):
            ax=axs[row,col]
            for person,color in [('tourist','#4F93C2'),('rescue','#EF6F6C')]:
                subset=sorted([r for r in selected if r['terrain']==terrain and r['person']==person],key=lambda r:float(r[parameter]))
                x=[float(r[parameter]) for r in subset];y=[float(r['q2_ascent_m']) for r in subset]
                ax.plot(x,y,color=color,lw=1.4)
                for r,xx,yy in zip(subset,x,y):ax.scatter(xx,yy,marker='*' if r['q2_stop']=='battery_depleted' else '^',s=80 if r['q2_stop']=='battery_depleted' else 45,color=color,edgecolors='#263F50',linewidths=.5,zorder=3)
            if row==0:ax.set_title(terrain)
            ax.set(xlabel='Battery mass (kg)' if row==0 else 'Efficiency',ylim=(0,upper*1.03),xticks=[1,2,3,4] if row==0 else [.55,.6,.7]);ax.grid(axis='y',color='#DFE6EB',lw=.6);ax.spines[['top','right']].set_visible(False)
            if col==0:ax.set_ylabel('First-limit ascent (m)')
    handles=[Line2D([],[],color='#4F93C2',label='Tourist'),Line2D([],[],color='#EF6F6C',label='Rescue'),Line2D([],[],marker='*',ls='',color='#263F50',markersize=10,label='Battery depletion'),Line2D([],[],marker='^',ls='',color='#263F50',label='Fatigue limit')]
    fig.legend(handles=handles,loc='outside upper center',ncol=4,frameon=False)
    for ext in ('png','pdf','svg'):fig.savefig(out/f'battery-efficiency-oat.{ext}',dpi=300)
    plt.close(fig)
    (out/'metadata.json').write_text(json.dumps(dict(case_count=36,source_sha256=hashlib.sha256((a.run/'summary.csv').read_bytes()).hexdigest(),script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),matplotlib=matplotlib.__version__,numpy=np.__version__,random_seed='not applicable',note='Same baseline shared by OAT curves; rows have different labelled y ranges. Lines connect tested points only, not verified continuous predictions. No physiology validation.'),indent=2),encoding='utf-8');print(out)
if __name__=='__main__':main()
