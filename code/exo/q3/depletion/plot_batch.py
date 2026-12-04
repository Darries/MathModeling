"""Next-platform continuation results; deterministic scenarios, not probabilities."""
import argparse,csv,json,hashlib
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

def main():
    p=argparse.ArgumentParser();p.add_argument('--run',type=Path,required=True);p.add_argument('--output',type=Path);a=p.parse_args();assert json.loads((a.run/'export-audit.json').read_text())['passed']
    rows=list(csv.DictReader((a.run/'summary.csv').open(encoding='utf-8-sig')));out=a.output or a.run/'figures';out.mkdir(exist_ok=False)
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':11,'pdf.fonttype':42,'svg.fonttype':'none'})
    fig,axs=plt.subplots(1,2,figsize=(10,3.7),layout='constrained',sharex=True,sharey=True)
    for ax,person in zip(axs,('tourist','rescue')):
        for success,marker in ((True,'o'),(False,'^')):
            subset=[r for r in rows if r['person']==person and (r['target_reached']=='True')==success]
            ax.scatter([float(r['required_distance_m']) for r in subset],[float(r['fatigue_end']) for r in subset],s=58,marker=marker,color='#4F93C2' if success else '#EF6F6C',edgecolors='#2E5D87',linewidth=.65,alpha=.8)
        ax.axhline(1,color='#6F7B83',ls='--',lw=.9);ax.set(xlabel='Distance to platform (m)',ylabel='Final fatigue $F$',title=person.capitalize(),ylim=(.75,1.025));ax.spines[['top','right']].set_visible(False)
    fig.legend(handles=[Line2D([],[],marker='o',ls='',color='#4F93C2',label='Platform reached'),Line2D([],[],marker='^',ls='',color='#EF6F6C',label='Fatigue limit')],loc='outside upper center',ncol=2,frameon=False)
    for ext in ('png','pdf','svg'):fig.savefig(out/f'next-platform-outcomes.{ext}',dpi=300)
    plt.close(fig)
    (out/'metadata.json').write_text(json.dumps(dict(case_count=len(rows),source_sha256=hashlib.sha256((a.run/'summary.csv').read_bytes()).hexdigest(),script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),random_seed='not applicable',note='Some deterministic points may overlap; counts belong in the accompanying table. No population probability implied.'),indent=2),encoding='utf-8')
    print(out)
if __name__=='__main__':main()
