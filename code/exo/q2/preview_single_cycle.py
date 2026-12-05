"""Single-cycle 2D/3D geometry previews; does not change simulation inputs."""
import argparse,json,math,hashlib,platform
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
from draw_terrain_profiles import geometry,COLORS

ROOT=Path(__file__).resolve().parents[3]
SOURCE=ROOT/'code/exo/q2/configs/factorial90.json'

def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    a.output.mkdir(parents=True,exist_ok=False)
    design=json.loads(SOURCE.read_text(encoding='utf-8'));profiles=[]
    for name in ('T0','T1','T2','T3','T4'):
        cases=[c for c in design['cases'] if c['terrain']==name]
        case=cases[0];route=case['config']['route'];rows,L,H=geometry(route,case['platform_indices'])
        assert all(c['config']['route']==route and c['platform_indices']==case['platform_indices'] for c in cases)
        assert len(rows)==18 and sum(r['rest_site'] for r in rows)==6
        assert all(math.isfinite(r[k]) for r in rows for k in ('s0','s1','h0','h1'))
        profiles.append(dict(terrain=name,segments=rows,route=route,path_m=L,ascent_m=H))
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'pdf.fonttype':42,
        'svg.fonttype':'none','axes.spines.top':False,'axes.spines.right':False})
    handles=[Line2D([],[],color=c,lw=2.5,label=k) for k,c in COLORS.items()]
    handles.append(Line2D([],[],marker='o',color='none',markeredgecolor=COLORS['Ramp'],markerfacecolor='white',label='Rest site'))
    fig,axes=plt.subplots(5,2,figsize=(11.8,10.3),gridspec_kw={'width_ratios':[2.25,1]},sharex='col',sharey='col')
    fig.subplots_adjust(left=.075,right=.98,bottom=.075,top=.90,hspace=.34,wspace=.15)
    for row,profile in enumerate(profiles):
        for col,segments in enumerate((profile['segments'],profile['segments'][:3])):
            ax=axes[row,col]
            for seg in segments:
                x=[seg['s0']/1000,seg['s1']/1000];z=[seg['h0'],seg['h1']];c=COLORS[seg['kind']]
                ax.fill_between(x,z,0,color=c,alpha=.10);ax.plot(x,z,color=c,lw=2.4)
                if seg['rest_site']:ax.plot(x[1],z[1],'o',ms=4,mfc='white',mec=COLORS['Ramp'])
            ax.text(.015,.84,profile['terrain'],transform=ax.transAxes,fontweight='bold')
            ax.grid(axis='y',color='#DFE5E9',lw=.6);ax.set_axisbelow(True)
            ax.set_xlim(0,8.4 if col==0 else 1.4);ax.set_ylim(0,2050 if col==0 else 350)
            ax.set_yticks([0,1000,2000] if col==0 else [0,150,300])
    axes[0,0].set_title('Single cycle',pad=10);axes[0,1].set_title('First module',pad=10)
    for ax in axes[-1]:ax.set_xlabel('Path distance (km)')
    fig.supylabel('Relative elevation (m)',x=.012)
    fig.legend(handles=handles,ncol=4,loc='upper center',bbox_to_anchor=(.52,.985),frameon=False)
    save(fig,a.output,'terrain-single-cycle-2d');plt.close(fig)
    fig=plt.figure(figsize=(12,7.3));ax=fig.add_subplot(111,projection='3d',computed_zorder=False)
    for idx,profile in enumerate(profiles):
        for seg in profile['segments']:
            x=[seg['s0']/1000,seg['s1']/1000];z=[seg['h0'],seg['h1']];c=COLORS[seg['kind']]
            poly=[(x[0],idx,0),(x[0],idx,z[0]),(x[1],idx,z[1]),(x[1],idx,0)]
            ax.add_collection3d(Poly3DCollection([poly],facecolor=c,edgecolor='none',alpha=.11,zorder=1))
            ax.plot(x,[idx,idx],z,color=c,lw=2.6,zorder=3)
            if seg['rest_site']:ax.scatter(x[1],idx,z[1],s=17,c='white',edgecolors=COLORS['Ramp'],depthshade=False,zorder=4)
    ax.set(xlim=(0,8.4),ylim=(-.25,4.25),zlim=(0,2050),xlabel='Path distance (km)',ylabel='Profile',zlabel='Relative elevation (m)')
    ax.set_yticks(range(5),[p['terrain'] for p in profiles]);ax.set_zticks([0,500,1000,1500,2000])
    ax.set_box_aspect((2.6,1.65,1.1));ax.view_init(elev=25,azim=-62)
    for axis in (ax.xaxis,ax.yaxis,ax.zaxis):
        axis.pane.fill=False;axis._axinfo['grid']['color']=(.87,.90,.92,.65)
    fig.legend(handles=handles,ncol=4,loc='upper center',bbox_to_anchor=(.5,.98),frameon=False)
    fig.subplots_adjust(left=.02,right=.91,bottom=.03,top=.93)
    save(fig,a.output,'terrain-single-cycle-3d');plt.close(fig)
    meta=dict(status='constructed geometry preview; no model changes; one configured period; six modules',
        third_axis='categorical profile separation, not lateral position',vertical_exaggeration='none specified; axis lengths differ in units and 3D is illustrative',
        source=str(SOURCE.relative_to(ROOT)),source_sha256=hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
        script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),profiles=profiles,
        python=platform.python_version(),matplotlib=matplotlib.__version__,random_seed='not applicable',checks='90 route/config consistency checks; finite geometry; 18 segments and 6 nodes per profile')
    (a.output/'geometry-verification.json').write_text(json.dumps(meta,indent=2),encoding='utf-8')
    (a.output/'README.md').write_text('''# 单周期地形试稿 · 2026-12-05

未修改路线参数、仿真或论文，未自动上传。
二维左侧为一个配置周期（6个路段组合），右侧为首个组合放大；五组共享坐标尺度。
台阶段画为该段平均剖面，不表示已画出每一级踏步。休息点为空心圆，非实际休息事件。
三维第三轴仅区分T0—T4，非真实横向坐标；透明帘幕帮助定位高度，没有填造横向地形。透视图不用于直接量测坡角。
优先建议二维作主图，三维仅辅助比较。PDF/SVG为矢量图，PNG用于审阅。
输入为factorial90.json；数据、源码校验值及运行环境见geometry-verification.json，无随机过程。几何细节与原有geometry函数一致。
运行：python code/exo/q2/preview_single_cycle.py --output <新目录>；需Matplotlib。
''',encoding='utf-8')
    print(a.output)

def save(fig,out,name):
    for ext in ('png','pdf','svg'):fig.savefig(out/f'{name}.{ext}',dpi=220,bbox_inches='tight',pad_inches=.18,facecolor='white')

if __name__=='__main__':main()
