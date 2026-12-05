"""Compact first-module comparison from the unchanged 90-case design."""
from pathlib import Path
import sys,json,hashlib
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'code/exo/q2'))
from draw_terrain_profiles import geometry
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
SOURCE=ROOT/'code/exo/q2/configs/factorial90.json'
OUT=ROOT/'results/q2-concise-20261206'
OUT.mkdir(exist_ok=False,parents=True)
data=json.loads(SOURCE.read_text());profiles=[]
plt.rcParams.update({'font.size':10,'pdf.fonttype':42,'svg.fonttype':'none','axes.spines.top':False,'axes.spines.right':False})
fig,ax=plt.subplots(figsize=(8.4,3.3))
for t,c,style in zip(range(5),['#2E5D87','#4F93C2','#EF6F6C','#FDC567','#3B9A98'],['-','--','-.',':','-']):
    cases=[x for x in data['cases'] if x['terrain']==f'T{t}'];case=cases[0]
    assert all(x['config']['route']==case['config']['route'] for x in cases)
    rows,L,H=geometry(case['config']['route'],case['platform_indices']);rows=rows[:3]
    x=[0]+[r['s1']/1000 for r in rows];z=[0]+[r['h1'] for r in rows]
    ax.plot(x,z,color=c,ls=style,lw=2,label=f'T{t}')
    ax.plot(x[-1],z[-1],'o',ms=4,mfc='white',mec=c)
    profiles.append(dict(terrain=f'T{t}',segments=rows))
ax.set(xlabel='Path distance (km)',ylabel='Relative elevation (m)',xlim=(0,1.42),ylim=(0,350),yticks=[0,100,200,300])
ax.grid(color='#DFE6EA',lw=.6);ax.set_axisbelow(True)
ax.legend(ncol=5,loc='upper left',frameon=False)
fig.tight_layout()
for ext in ('pdf','png','svg'):fig.savefig(OUT/f'terrain-module.{ext}',dpi=260)
(OUT/'geometry.json').write_text(json.dumps(dict(profiles=profiles,source_sha256=hashlib.sha256(SOURCE.read_bytes()).hexdigest(),script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),matplotlib=matplotlib.__version__,status='unchanged constructed route, first three segments only; no random process'),indent=2))
