"""Periodic terrain geometry in the original segmented-profile style."""
from pathlib import Path
import json, math, hashlib, platform, csv
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

ROOT=Path(__file__).resolve().parents[3]
SOURCE=ROOT/'code/exo/q2/configs/reference34.json'
OUT=ROOT/'results/member-b-tests/EXO-Q2-HANDOFF_2026-12-03/terrain/figures'
COLORS={'Ramp':'#2E5D87','Stairs':'#F8924C','Level':'#83C7DC'}
TITLES=['T0  |  Baseline: 9° ramp, 0.15 m riser',
        'T1  |  6° ramp', 'T2  |  Stairs first',
        'T3  |  0.18 m riser', 'T4  |  0.20 m riser']


def geometry(route,platforms):
    s=h=0.; rows=[]
    for i,segment in enumerate(route):
        if 'riser_m' in segment:
            kind='Stairs'
            length=segment['riser_count']*math.hypot(segment['riser_m'],segment['tread_m'])
            rise=segment['direction']*segment['riser_count']*segment['riser_m']
        else:
            kind='Level' if segment['slope_deg']==0 else 'Ramp'
            length=segment['length_m'];rise=length*math.sin(math.radians(segment['slope_deg']))
        rows.append(dict(index=i,kind=kind,s0=s,s1=s+length,h0=h,h1=h+rise,rest_site=i in platforms))
        s+=length;h+=rise
    return rows,s,h


def main():
    report=json.loads(SOURCE.read_text(encoding='utf-8'))
    profiles=[]
    for t in ['T0','T1','T2','T3','T4']:
        cases=[c for c in report['cases'] if c['terrain']==t and c['capacity_scale']==1]
        assert len(cases)==6
        case=cases[0]
        assert all(c['config']['route']==case['config']['route'] and c['platform_indices']==case['platform_indices'] for c in cases)
        rows,length,rise=geometry(case['config']['route'],case['platform_indices'])
        if 'period_path_m' in case: assert math.isclose(length,case['period_path_m'],abs_tol=1e-7)
        if 'period_ascent_m' in case: assert math.isclose(rise,case['period_ascent_m'],abs_tol=1e-7)
        assert len(rows)==18 and sum(r['rest_site'] for r in rows)==6
        profiles.append(dict(terrain=t,period_path_m=length,period_ascent_m=rise,segments=rows))
    OUT.mkdir(parents=True,exist_ok=False)
    plt.rcParams.update({'font.family':'sans-serif','font.sans-serif':['Arial','DejaVu Sans'],
                         'font.size':11,'axes.spines.top':False,'axes.spines.right':False,
                         'svg.fonttype':'none','pdf.fonttype':42,'axes.labelcolor':'#25384a',
                         'text.color':'#25384a','xtick.color':'#25384a','ytick.color':'#25384a'})
    fig,axes=plt.subplots(5,1,figsize=(12,14.2),sharex=True,sharey=True)
    fig.subplots_adjust(left=.09,right=.98,bottom=.065,top=.94,hspace=.43)
    max_distance=max(2*p['period_path_m'] for p in profiles)
    max_height=max(2*p['period_ascent_m'] for p in profiles)
    for ax,p,title in zip(axes,profiles,TITLES):
        length,rise=p['period_path_m'],p['period_ascent_m']
        for cycle in range(2):
            for r in p['segments']:
                xs=[(r['s0']+cycle*length)/1000,(r['s1']+cycle*length)/1000]
                ys=[r['h0']+cycle*rise,r['h1']+cycle*rise]
                color=COLORS[r['kind']]
                ax.fill_between(xs,ys,0,color=color,alpha=.09,linewidth=0)
                ax.plot(xs,ys,color=color,linewidth=2.3,solid_capstyle='butt')
                if r['rest_site']:
                    ax.plot(xs[1],ys[1],marker='o',markersize=4,markerfacecolor='white',markeredgecolor=COLORS['Ramp'],markeredgewidth=1.3)
        ax.axvline(length/1000,color='#8899a6',linewidth=1,linestyle=(0,(5,5)))
        ax.text(length/2000,.94,'Cycle 1',transform=ax.get_xaxis_transform(),ha='center',fontsize=10)
        ax.text(1.5*length/1000,.94,'Cycle 2',transform=ax.get_xaxis_transform(),ha='center',fontsize=10)
        # Show the actual beginning of the next cycle, rather than an arbitrary direction.
        first=p['segments'][0]
        endx=2*length/1000;endy=2*rise
        ax.annotate('',xy=(endx+.30,endy+.30*1000*(first['h1']-first['h0'])/(first['s1']-first['s0'])),
                    xytext=(endx,endy),arrowprops=dict(arrowstyle='-|>',color=COLORS[first['kind']],lw=1.6,linestyle='--'))
        ax.set_title(title,loc='left',pad=8,fontsize=12)
        ax.set_xlim(0,(max_distance+650)/1000)
        ax.set_ylim(0,max_height*1.17)
        ax.set_yticks([0,1000,2000,3000,4000])
        ax.grid(axis='y',color='#dce4e9',linewidth=.6)
        ax.set_axisbelow(True)
    handles=[Line2D([0],[0],color=v,lw=2.5,label=k) for k,v in COLORS.items()]
    handles.append(Line2D([0],[0],marker='o',color='none',markeredgecolor=COLORS['Ramp'],markerfacecolor='white',label='Rest site'))
    fig.legend(handles=handles,loc='upper center',ncol=4,bbox_to_anchor=(.53,.985),frameon=False)
    fig.supylabel('Relative elevation (m)',x=.015,fontsize=13)
    fig.supxlabel('Distance along route (km)',y=.02,fontsize=13)
    for ext in ['png','pdf','svg']:
        fig.savefig(OUT/f'terrain-route-comparison.{ext}',dpi=300,bbox_inches='tight',pad_inches=.15,facecolor='white')
    plt.close(fig)
    meta=dict(profiles=profiles,status='constructed periodic geometry, not measured terrain; two configured cycles displayed',
              source_sha256=hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
              script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              python=platform.python_version(),matplotlib=matplotlib.__version__,random_seed='not applicable')
    (OUT/'geometry.json').write_text(json.dumps(meta,indent=2),encoding='utf-8')
    with (OUT/'period-summary.csv').open('w',newline='',encoding='utf-8') as f:
        writer=csv.DictWriter(f,fieldnames=['terrain','period_path_m','period_ascent_m'])
        writer.writeheader()
        writer.writerows({k:p[k] for k in writer.fieldnames} for p in profiles)
    print(OUT)


if __name__=='__main__':main()
