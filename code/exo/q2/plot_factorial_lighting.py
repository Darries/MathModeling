"""Lighting-only preview; read existing validated simulations, never resimulate."""
import csv, json, hashlib, argparse
from pathlib import Path
import numpy as np
import pyvista as pv
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap, Normalize
from matplotlib.lines import Line2D

def main():
    p=argparse.ArgumentParser(); p.add_argument('--run',type=Path,required=True); p.add_argument('--output',type=Path,required=True); p.add_argument('--fatigue',type=float,choices=(0,.2,.4),default=.2); p.add_argument('--thin-wire',action='store_true'); p.add_argument('--trend-surface',action='store_true'); a=p.parse_args()
    if a.trend_surface:a.thin_wire=True
    rows=list(csv.DictReader((a.run/'summary.csv').open(encoding='utf-8-sig')))
    assert json.loads((a.run/'report.json').read_text())['passed']
    selected=[r for r in rows if float(r['initial_fatigue'])==a.fatigue]
    assert len(selected)==30
    assert {(r['person'],r['terrain'],float(r['capacity_scale'])) for r in selected}=={(p,t,c) for p in ('tourist','rescue') for t in ('T0','T1','T2','T3','T4') for c in (.8,1,1.2)}
    assert all(np.isfinite(float(r['ascent_m'])) and 0<=float(r['ascent_m'])<=5000 and r['stop'] in ('battery_depleted','fatigue_limit') for r in selected)
    a.output.mkdir(parents=True,exist_ok=False)
    cmap=LinearSegmentedColormap.from_list('ascent',['#FFF4D9','#C9EDE8','#83C7DC','#4F93C2','#2E5D87']); norm=Normalize(0,5000)
    panels=[]
    for person in ('tourist','rescue'):
        pl=pv.Plotter(off_screen=True,window_size=(1500,1350),lighting='none'); pl.set_background('white')
        pl.add_mesh(pv.Plane(center=(2,1,-.035),direction=(0,0,1),i_size=5.1,j_size=3.1),color='#F1F5F7',ambient=.5,diffuse=.5)
        if a.trend_surface:
            coarse=np.array([[next(float(r['ascent_m'])/1000 for r in selected if r['person']==person and r['terrain']==f'T{x}' and float(r['capacity_scale'])==c) for c in (.8,1,1.2)] for x in range(5)])
            xs=np.linspace(0,4,81);ys=np.linspace(0,2,41)
            zx=np.array([np.interp(xs,np.arange(5),coarse[:,y]) for y in range(3)]).T
            zz=np.array([np.interp(ys,np.arange(3),row) for row in zx])
            assert np.allclose(zz[::20,::20],coarse) and zz.min()>=coarse.min()-1e-9 and zz.max()<=coarse.max()+1e-9
            xx,yy=np.meshgrid(xs,ys,indexing='ij');surface=pv.StructuredGrid(xx,yy,zz)
            surface['ascent_m']=(zz*1000).ravel(order='F')
            pl.add_mesh(surface,scalars='ascent_m',cmap=cmap,clim=(0,5000),show_scalar_bar=False,opacity=.32,smooth_shading=True,ambient=.6,diffuse=.4,specular=.16,specular_power=24)
        if a.thin_wire and not a.trend_surface:
            lookup={(int(r['terrain'][1:]),round((float(r['capacity_scale'])-.8)*5)):float(r['ascent_m'])/1000 for r in selected if r['person']==person}
            for x in range(5):
                for y in range(2):
                    pl.add_mesh(pv.Line((x,y,lookup[x,y]),(x,y+1,lookup[x,y+1])).tube(radius=.009),color='#536D7D',ambient=.85,diffuse=.15)
            for x in range(4):
                for y in range(3):
                    start=np.array([x,y,lookup[x,y]]);end=np.array([x+1,y,lookup[x+1,y]])
                    for lo in np.arange(0,1,.13):
                        pl.add_mesh(pv.Line(start+lo*(end-start),start+min(lo+.065,1)*(end-start)).tube(radius=.007),color='#718796',ambient=.85,diffuse=.15)
        for r in selected:
            if r['person']!=person: continue
            x=int(r['terrain'][1:]); y=(float(r['capacity_scale'])-.8)*5; z=float(r['ascent_m'])/1000
            dx,dy=(.055,.05) if a.thin_wire else (.17,.14)
            pl.add_mesh(pv.Box(bounds=(x-dx,x+dx,y-dy,y+dy,0,z)),color=cmap(norm(z*1000))[:3],ambient=.5,diffuse=.5,specular=.22,specular_power=28,show_edges=True,edge_color='#426078',line_width=.8)
            # Polygon markers are actual scene geometry and obey depth testing.
            star=r['stop']=='battery_depleted'; n=10 if star else 3
            angles=np.arange(n)*2*np.pi/n+np.pi/2; radii=np.full(n,.12)
            if star: radii[1::2]=.05
            points=np.c_[x+radii*np.cos(angles),y+radii*np.sin(angles),np.full(n,z+.025)]
            mesh=pv.PolyData(points,np.r_[n,np.arange(n)])
            pl.add_mesh(mesh,color='white',ambient=1,diffuse=0,specular=0,show_edges=True,edge_color='#172938',line_width=2)
        for xpos in range(5):
            pl.add_point_labels([[xpos,-.48,0]],[f'T{xpos}'],font_size=24,text_color='#223746',show_points=False,shape=None,always_visible=True)
        for ypos,c in enumerate((.8,1,1.2)):
            pl.add_point_labels([[4.65,ypos,0]],[f'{c:.1f}'],font_size=24,text_color='#223746',show_points=False,shape=None,always_visible=True)
        for end in ((4.4,-.35,0),(-.4,2.35,0),(-.4,-.35,5)):
            pl.add_mesh(pv.Line((-.4,-.35,0),end).tube(radius=.006),color='#9CAEB9',ambient=1,diffuse=0)
        for ztick in range(6):
            pl.add_point_labels([[-.62,-.35,ztick]],[str(ztick*1000)],font_size=24,text_color='#334B5D',show_points=False,shape=None,always_visible=True)
        pl.add_light(pv.Light(position=(-3,-5,10),focal_point=(2,1,0),intensity=.85,light_type='scene light'))
        pl.add_light(pv.Light(position=(7,4,7),focal_point=(2,1,1),intensity=.3,light_type='scene light'))
        if not a.trend_surface:pl.enable_shadows()
        pl.enable_anti_aliasing('ssaa')
        pl.camera_position=[(10,-13,11),(2,1,1.7),(0,0,1)]; pl.enable_parallel_projection(); pl.camera.parallel_scale=4.4
        panels.append(pl.screenshot(a.output/f'{person}-render.png')); pl.close()
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':12,'pdf.fonttype':42})
    fig,axs=plt.subplots(1,2,figsize=(12,6),layout='constrained')
    for ax,img,title in zip(axs,panels,('Tourist','Rescue')):
        ax.imshow(img); ax.axis('off'); ax.set_title(title+f' | $F_0={a.fatigue:g}$',fontsize=14)
        ax.text(.48,.07,'Terrain',transform=ax.transAxes,ha='center'); ax.text(.86,.16,'Capacity $C$',transform=ax.transAxes,ha='center')
        ax.text(.035,.58,'Ascent (m)',transform=ax.transAxes,ha='center',rotation=90)
    fig.legend(handles=[Line2D([],[],marker='*',ls='',markerfacecolor='white',markeredgecolor='#172938',markersize=12,label='Battery depletion'),Line2D([],[],marker='^',ls='',markerfacecolor='white',markeredgecolor='#172938',markersize=8,label='Fatigue limit')],loc='outside upper center',ncol=2,frameon=False)
    fig.colorbar(plt.cm.ScalarMappable(norm=norm,cmap=cmap),ax=axs,shrink=.65,label='Cumulative ascent (m)',pad=.02)
    for ext in ('png','pdf'): fig.savefig(a.output/f'factorial90-3d-lighting-F{a.fatigue:g}.{ext}',dpi=300)
    plt.close(fig)
    with (a.output/'plot-data.csv').open('x',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=selected[0].keys()); w.writeheader(); w.writerows(selected)
    meta={'source_sha256':hashlib.sha256((a.run/'summary.csv').read_bytes()).hexdigest(),'script_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'pyvista':pv.__version__,'vtk':pv.vtk_version_info,'numpy':np.__version__,'matplotlib':matplotlib.__version__,'cases':30,'initial_fatigue':.2,'random_seed':'not applicable','geometry_z_scale':'ascent_m / 1000; axis labels remain metres; response-chart display aspect only','lighting':{'ambient':.5,'diffuse':.5,'specular':.22,'specular_power':28,'shadows':True},'camera':[[10,-13,11],[2,1,1.7],[0,0,1]],'data_check':'30 selected rows copied without numerical changes','skill_reference':'pyvista/pyvista-skills@be30775a734b7faed2fef0937902af579509495d; reviewed instructions, original local implementation; no external script execution','note':'Rendered panels are raster images embedded in PDF; shading changes apparent color. Read heights and companion heatmap for exact comparisons.'}
    meta['initial_fatigue']=a.fatigue
    meta['thin_wire']=a.thin_wire
    meta['connections']='Solid along sampled capacity; dashed across categorical terrain, visual guides only. No filled surface or fitted prediction.' if a.thin_wire else 'none'
    if a.trend_surface:
        meta['connections']='81x41 bilinear display mesh per panel; opacity .32; exact sample knots, no overshoot; categorical terrain connections are illustrative, not physical intermediate predictions or new simulations.'
        meta['lighting']['shadows']=False
    (a.output/'metadata.json').write_text(json.dumps(meta,indent=2),encoding='utf-8')
    print(a.output)

if __name__=='__main__':main()
