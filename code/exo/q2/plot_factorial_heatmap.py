"""Publication heatmap: approved factorial Q2 results, no interpolation."""
import argparse,csv,json,hashlib,math
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.colors import LinearSegmentedColormap,Normalize

def main():
 parser=argparse.ArgumentParser();parser.add_argument('--run',type=Path,required=True);parser.add_argument('--output',type=Path);args=parser.parse_args()
 report=json.loads((args.run/'report.json').read_text(encoding='utf-8'))
 if not report.get('passed') or report['case_count']!=90:raise ValueError('Require 90 completed cases with all checks passed')
 rows=list(csv.DictReader((args.run/'summary.csv').open(encoding='utf-8-sig')))
 persons=('tourist','rescue');fatigues=(0,.2,.4);capacities=(.8,1,1.2);terrains=('T0','T1','T2','T3','T4')
 lookup={(r['person'],float(r['initial_fatigue']),float(r['capacity_scale']),r['terrain']):r for r in rows}
 expected={(p,f,c,t) for p in persons for f in fatigues for c in capacities for t in terrains}
 if len(rows)!=90 or set(lookup)!=expected:raise ValueError('Factorial grid incomplete or duplicated')
 if any(r['stop'] not in ('battery_depleted','fatigue_limit','simultaneous') for r in rows):raise ValueError('Censored case cannot be plotted as completed capacity')
 out=args.output if args.output is not None else args.run/'figures';out.mkdir(parents=True,exist_ok=False)
 plt.rcParams.update({'font.family':'DejaVu Sans','font.size':12,'pdf.fonttype':42,'svg.fonttype':'none'})
 cmap=LinearSegmentedColormap.from_list('team_ascent',['#FFF4D9','#C9EDE8','#83C7DC','#4F93C2','#2E5D87'])
 maximum=math.ceil(max(float(r['ascent_m']) for r in rows)/500)*500
 norm=Normalize(0,maximum)
 fig,axes=plt.subplots(2,3,figsize=(11,5.4),layout='constrained')
 records=[]
 for i,p in enumerate(persons):
  for j,f in enumerate(fatigues):
   ax=axes[i,j];data=np.array([[float(lookup[(p,f,c,t)]['ascent_m']) for t in terrains] for c in capacities])
   im=ax.imshow(data,cmap=cmap,norm=norm,origin='lower',aspect='auto',interpolation='nearest')
   for y,c in enumerate(capacities):
    for x,t in enumerate(terrains):
     r=lookup[(p,f,c,t)];height=float(r['ascent_m']);reason={'battery_depleted':'E','fatigue_limit':'F','simultaneous':'E+F'}[r['stop']]
     rgba=cmap(norm(height));lum=.2126*rgba[0]+.7152*rgba[1]+.0722*rgba[2]
     ink='white' if lum<.48 else '#172938'
     ax.text(x,y+.18,f'{height:.0f}',ha='center',va='center',fontsize=13,color=ink)
     for dx,marker in ([(-.12,'*'),(.12,'^')] if reason=='E+F' else [(0,'*' if reason=='E' else '^')]):
      ax.scatter(x+dx,y-.24,marker=marker,s=100 if marker=='*' else 58,c=ink,linewidths=.35,edgecolors=ink,zorder=4)
     records.append(dict(case_id=r['case_id'],person=p,initial_fatigue=f,capacity_scale=c,terrain=t,ascent_m=height,stop=r['stop']))
   ax.set(xticks=range(5),xticklabels=terrains,yticks=range(3),yticklabels=['0.8','1.0','1.2'])
   if i==0:ax.set_title(f'$F_0 = {f:g}$',pad=10)
   if j==0:ax.set_ylabel(p.capitalize()+'\nCapacity scale $C$')
   ax.set_xticks(np.arange(-.5,5,1),minor=True);ax.set_yticks(np.arange(-.5,3,1),minor=True)
   ax.grid(which='minor',color='white',lw=1.6);ax.tick_params(which='minor',bottom=False,left=False)
   for spine in ax.spines.values():spine.set_visible(False)
 fig.colorbar(im,ax=axes,shrink=.85,pad=.025,label='Cumulative ascent (m)')
 fig.supxlabel('Terrain profile',fontsize=11)
 fig.legend(handles=[Line2D([],[],marker='*',markersize=11,ls='',color='#172938',label='Battery depletion'),
                     Line2D([],[],marker='^',markersize=8,ls='',color='#172938',label='Fatigue limit')],
            loc='outside upper center',ncol=2,frameon=False,fontsize=11)
 for ext in ('png','pdf','svg'):fig.savefig(out/f'factorial90-ascent.{ext}',dpi=300,bbox_inches='tight',pad_inches=.08)
 plt.close(fig)
 with (out/'figure-data.csv').open('x',encoding='utf-8-sig',newline='') as stream:
  writer=csv.DictWriter(stream,fieldnames=list(records[0]));writer.writeheader();writer.writerows(records)
 metadata=dict(input_summary_sha256=hashlib.sha256((args.run/'summary.csv').read_bytes()).hexdigest(),
   input_report_sha256=hashlib.sha256((args.run/'report.json').read_bytes()).hexdigest(),script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
   matplotlib=matplotlib.__version__,numpy=np.__version__,color_range_m=[0,maximum],interpolation='none: all 90 cells are simulated',stop_markers={'battery_depleted':'star','fatigue_limit':'triangle','simultaneous':'star and triangle'},
   outputs={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in out.iterdir() if p.is_file()})
 (out/'figure-metadata.json').write_text(json.dumps(metadata,indent=2),encoding='utf-8')
 (out/'README.md').write_text('''# Q2全因子热力图

横向比较地形，纵向比较体能；三列面板分别为初始疲劳0/0.2/0.4，上下两排为游客/救援组合场景。全部面板共用色标，格内数字为累计爬升（m，四舍五入到整数），星号表示电空、三角形表示疲劳到限。精确值见figure-data.csv与上级summary.csv。

每格均为独立数值仿真，不做插值。更高颜色不是更低风险的证明；两类人员同时改变体重与负重，不能当作职业能力排名。体能C只改变疲劳累积系数，不改变恢复率。休息策略仍为平台限定600秒休息、20分钟恢复半时。

T3/T4也改变每周期高程和路径长度，不能视作固定高程的单因素台阶实验。初始疲劳可能通过平台休息的离散选择产生非单调结果。长期外推没有营养、脱水或恢复能力衰减项。

图表使用scientific-figure-making技能的矢量输出和版式规范，使用团队蓝—浅青—浅黄色序列色。PNG为300dpi，PDF/SVG为矢量。数据与绘图脚本哈希见figure-metadata.json。
''',encoding='utf-8')
 print('Saved heatmap to',out)

if __name__=='__main__':main()
