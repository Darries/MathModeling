"""Discrete Q2 response charts: no interpolated terrain or spatial exaggeration."""
import argparse,csv,json,hashlib
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap,Normalize
from matplotlib.lines import Line2D
from matplotlib.cm import ScalarMappable

def main():
 p=argparse.ArgumentParser();p.add_argument('--run',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
 report=json.loads((a.run/'report.json').read_text());rows=list(csv.DictReader((a.run/'summary.csv').open(encoding='utf-8-sig')))
 expected={(p,f,c,t) for p in ('tourist','rescue') for f in (0,.2,.4) for c in (.8,1,1.2) for t in ('T0','T1','T2','T3','T4')}
 data={(r['person'],float(r['initial_fatigue']),float(r['capacity_scale']),r['terrain']):r for r in rows}
 if not report['passed'] or len(rows)!=90 or set(data)!=expected:raise ValueError('Require complete validated 90-case grid')
 a.output.mkdir(parents=True,exist_ok=False)
 plt.rcParams.update({'font.family':'DejaVu Sans','font.size':11,'pdf.fonttype':42,'svg.fonttype':'none'})
 cmap=LinearSegmentedColormap.from_list('team_ascent',['#FFF4D9','#C9EDE8','#83C7DC','#4F93C2','#2E5D87']);norm=Normalize(0,5000)
 artists=[]
 for F in (0,.2,.4):
  fig=plt.figure(figsize=(11,5.7),layout='constrained')
  axes=[fig.add_subplot(1,2,k+1,projection='3d',computed_zorder=False) for k in range(2)]
  for ax,person in zip(axes,('tourist','rescue')):
   for y,C in enumerate((.8,1,1.2)):
    for x,t in enumerate(('T0','T1','T2','T3','T4')):
     r=data[(person,F,C,t)];z=float(r['ascent_m']);reason=r['stop']
     if reason not in ('battery_depleted','fatigue_limit'):raise ValueError('Unexpected stopping class; extend legend explicitly')
     ax.bar3d(x-.17,y-.14,0,.34,.28,z,color=cmap(norm(z)),edgecolor='#355A73',linewidth=.35,shade=False,zsort='average',zorder=1)
     ax.scatter([x],[y],[z],marker='*' if reason=='battery_depleted' else '^',s=82 if reason=='battery_depleted' else 45,
                 c='white',edgecolors='#172938',linewidths=.9,depthshade=False,zorder=100)
     artists.append(dict(case_id=r['case_id'],terrain=t,capacity_scale=C,initial_fatigue=F,ascent_m=z,stop=reason))
   ax.set(xticks=range(5),xticklabels=['T0','T1','T2','T3','T4'],yticks=range(3),yticklabels=['0.8','1.0','1.2'],
          zlim=(0,5000),zticks=[0,1000,2000,3000,4000,5000],xlabel='Terrain',ylabel='Capacity $C$',zlabel='Ascent (m)')
   ax.set_title(person.capitalize()+f' | $F_0={F:g}$',pad=9)
   ax.set_box_aspect((1.65,1,1.15));ax.view_init(elev=28,azim=-58)
   ax.tick_params(axis='both',labelsize=9,pad=0);ax.zaxis.set_tick_params(labelsize=9,pad=1)
   ax.xaxis.labelpad=5;ax.yaxis.labelpad=6;ax.zaxis.labelpad=5
   for axis in (ax.xaxis,ax.yaxis,ax.zaxis):
    axis.pane.set_facecolor((1,1,1,1));axis.pane.set_edgecolor('#DEE5EA');axis._axinfo['grid']['color']='#E0E7EC';axis._axinfo['grid']['linewidth']=.5
  fig.legend(handles=[Line2D([],[],marker='*',markersize=11,ls='',markerfacecolor='white',markeredgecolor='#172938',label='Battery depletion'),
                       Line2D([],[],marker='^',markersize=8,ls='',markerfacecolor='white',markeredgecolor='#172938',label='Fatigue limit')],
             loc='outside upper center',ncol=2,frameon=False)
  fig.colorbar(ScalarMappable(norm=norm,cmap=cmap),ax=axes,shrink=.65,pad=.06,label='Cumulative ascent (m)')
  for ext in ('png','pdf','svg'):fig.savefig(a.output/f'factorial90-3d-F{F:g}.{ext}',dpi=300,bbox_inches='tight',pad_inches=.18)
  plt.close(fig)
 assert len(artists)==90
 with (a.output/'plot-data.csv').open('x',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(artists[0]));w.writeheader();w.writerows(artists)
 meta=dict(source_summary_sha256=hashlib.sha256((a.run/'summary.csv').read_bytes()).hexdigest(),script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
   matplotlib=matplotlib.__version__,numpy=np.__version__,random_seed='not applicable',interpolation='none; categorical terrain bars',
   chart_data_count=90,range_m=[0,5000],view=dict(elevation_deg=28,azimuth_deg=-58),vertical_exaggeration='not applicable: response chart, not spatial terrain',
   skills=['team-scientific-plot-style','scientific-figure-making for companion heatmap'],
   outputs={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in a.output.iterdir() if p.is_file()})
 (a.output/'metadata.json').write_text(json.dumps(meta,indent=2),encoding='utf-8')
 (a.output/'README.md').write_text('''# 三维响应图（2026-12-04）

三张图分别固定初始疲劳0/.2/.4，每张左右为游客/救援。x为离散地形类别，y为体能水平（等间距0.8/1/1.2），z为累计爬升。每根柱对应实际完成的一个构造案例，星号为电空、三角为疲劳到限。全图统一0–5000m色标和竖轴。

不是新的数学模型，也不是空间地形模型。T0–T4不能连续插值，所以用离散细柱而非光滑曲面。不采用空间垂向2倍放大，关闭柱面阴影以保持颜色与数值一致。三维图可能存在遮挡，应与二维热力图一同阅读；精确数字见plot-data.csv。

颜色与立体风格参考团队三维绘图技能：本图量为单向爬升能力，沿用二维总览的浅黄—浅青—蓝顺序，避免为满足完整反向色卡而引入不必要的中点语义。保持白底与适度视角，不改变模拟值。

没有重新仿真或修改参数。输入/源码哈希、依赖、视角和所有90个绘制值见metadata.json与plot-data.csv。原二维图保留。未上传原始数据。
''',encoding='utf-8')
 print('Rendered 3 views, 90 bars, no interpolation:',a.output)

if __name__=='__main__':main()
