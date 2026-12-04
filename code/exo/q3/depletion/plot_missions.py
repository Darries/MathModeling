"""Counts of competing first limits at shared task targets, not risk probabilities."""
import argparse,json,hashlib
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

def main():
    p=argparse.ArgumentParser();p.add_argument('--run',type=Path,required=True);a=p.parse_args();r=json.loads((a.run/'report.json').read_text());assert r['passed']
    targets=r['targets_ascent_m'];out=a.run/'figures';out.mkdir(exist_ok=False)
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':11,'pdf.fonttype':42,'svg.fonttype':'none'})
    fig,axs=plt.subplots(1,2,figsize=(10,4),layout='constrained',sharey=True)
    classes=[('target_before_limit','Target reached','#C9EDE8'),('fatigue_before_target','Fatigue first','#FDC567'),('battery_before_target','Battery first','#EF6F6C')]
    for ax,person in zip(axs,('tourist','rescue')):
        subsets=[next(x for x in r['counts'] if x['person']==person and x['target_ascent_m']==t) for t in targets]
        assert all(set(s['statuses'])<=set(x[0] for x in classes) for s in subsets),'Extend legend for ties/censoring'
        base=np.zeros(len(targets))
        for key,label,color in classes:
            values=np.array([s['statuses'].get(key,0) for s in subsets]);ax.bar(np.arange(len(targets)),values,bottom=base,width=.65,color=color,edgecolor='white',linewidth=.8,label=label)
            for i,v in enumerate(values):
                if v:ax.text(i,base[i]+v/2,str(v),ha='center',va='center',fontsize=10,color='#233746')
            base+=values
        assert np.all(base==45)
        ax.set(xticks=np.arange(len(targets)),xticklabels=[f'{t/1000:g}' for t in targets],xlabel='Target ascent (km)',ylabel='Case count',title=person.capitalize(),ylim=(0,47),yticks=[0,15,30,45]);ax.spines[['top','right']].set_visible(False)
    handles,labels=axs[0].get_legend_handles_labels();fig.legend(handles,labels,loc='outside upper center',ncol=3,frameon=False)
    for ext in ('png','pdf','svg'):fig.savefig(out/f'mission-first-limits.{ext}',dpi=300)
    plt.close(fig)
    (out/'metadata.json').write_text(json.dumps(dict(case_count=90,evaluations=r['evaluations'],source_sha256=hashlib.sha256((a.run/'missions.csv').read_bytes()).hexdigest(),script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),matplotlib=matplotlib.__version__,numpy=np.__version__,random_seed='not applicable',note='Same 90 cases at each goal, not independent new simulations. 4/5 km are long-task stress checks, not validated operating recommendations. Counts are unweighted constructed-scenario counts, not population probabilities.'),indent=2),encoding='utf-8');print(out)
if __name__=='__main__':main()
