"""Sampled continuous-input responses; do not smooth threshold transitions."""
import argparse,csv,json,hashlib
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap,Normalize,ListedColormap
from matplotlib.lines import Line2D
import pyvista as pv

def main():
    p=argparse.ArgumentParser();p.add_argument('--run',type=Path,required=True);p.add_argument('--output',type=Path);a=p.parse_args();out=a.output or a.run/'figures'
    report=json.loads((a.run/'report.json').read_text());assert report['passed']
    rows=list(csv.DictReader((a.run/'summary.csv').open(encoding='utf-8-sig')));out.mkdir(exist_ok=False)
    fs=sorted({float(r['initial_fatigue']) for r in rows});cs=sorted({float(r['capacity_scale']) for r in rows});n=len(fs)
    assert len(rows)==2*n*len(cs) and len(cs)==n
    cmap=LinearSegmentedColormap.from_list('team',['#FFF4D9','#C9EDE8','#83C7DC','#4F93C2','#2E5D87']);norm=Normalize(0,5000)
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':11,'pdf.fonttype':42,'svg.fonttype':'none'})
    arrays={};transition_count={}
    for person in ('tourist','rescue'):
        lookup={(float(r['capacity_scale']),float(r['initial_fatigue'])):r for r in rows if r['person']==person}
        assert len(lookup)==n*n
        z=np.array([[float(lookup[c,f]['ascent_m']) for f in fs] for c in cs]);stop=np.array([[lookup[c,f]['stop_reason']=='battery_depleted' for f in fs] for c in cs]);rests=np.array([[int(lookup[c,f]['rest_count']) for f in fs] for c in cs])
        assert np.all(np.isfinite(z));arrays[person]=(z,stop,rests)
    for kind in ('ascent','stopping'):
        fig,axs=plt.subplots(1,2,figsize=(10,4.5),layout='constrained',sharex=True,sharey=True)
        for ax,person in zip(axs,('tourist','rescue')):
            z,stop,rests=arrays[person];X,Y=np.meshgrid(fs,cs)
            if kind=='ascent':
                im=ax.pcolormesh(X,Y,z,cmap=cmap,norm=norm,shading='nearest',rasterized=False)
                for code,marker in ((True,'*'),(False,'^')):
                    mask=stop==code;ax.scatter(X[mask],Y[mask],marker=marker,s=25,c='white',edgecolors='#172938',linewidths=.55)
            else:
                im=ax.pcolormesh(X,Y,stop.astype(int),cmap=ListedColormap(['#FDC567','#4F93C2']),vmin=0,vmax=1,shading='nearest')
                ax.scatter(X,Y,s=8,color='#334B5D',alpha=.65)
            ax.set(xlabel='Initial fatigue $F_0$',ylabel='Capacity $C$',title=person.capitalize(),xticks=[0,.1,.2,.3,.4],yticks=[.8,.9,1,1.1,1.2],xlim=(-.025,.425),ylim=(.775,1.225))
        if kind=='ascent':fig.colorbar(im,ax=axs,shrink=.85,label='Cumulative ascent (m)')
        fig.legend(handles=[Line2D([],[],marker='*' if kind=='ascent' else 's',ls='',markerfacecolor='white' if kind=='ascent' else '#4F93C2',markeredgecolor='#172938',label='Battery depletion'),Line2D([],[],marker='^' if kind=='ascent' else 's',ls='',markerfacecolor='white' if kind=='ascent' else '#FDC567',markeredgecolor='#172938',label='Fatigue limit')],loc='outside upper center',ncol=2,frameon=False)
        for ext in ('png','pdf','svg'):fig.savefig(out/f'continuous-{kind}.{ext}',dpi=300)
        plt.close(fig)
    panels=[]
    for person in ('tourist','rescue'):
        z,stop,rests=arrays[person];X,Y=np.meshgrid(np.arange(n),np.arange(n));points=np.c_[X.ravel(),Y.ravel(),z.ravel()/600]
        faces=[];omitted=0
        for j in range(n-1):
            for i in range(n-1):
                for tri in ((j*n+i,j*n+i+1,(j+1)*n+i), (j*n+i+1,(j+1)*n+i+1,(j+1)*n+i)):
                    inds=np.array(tri)
                    # No bridging across known changes in stopping class or rest count.
                    if len(set(stop.ravel()[inds]))>1 or len(set(rests.ravel()[inds]))>1:
                        omitted+=1;continue
                    faces.extend([3,*tri])
        transition_count[person]={'triangles':len(faces)//4,'omitted_transition_triangles':omitted}
        pl=pv.Plotter(off_screen=True,window_size=(1450,1250),lighting='none');pl.set_background('white')
        if faces:
            mesh=pv.PolyData(points,np.array(faces));mesh['ascent_m']=z.ravel()
            pl.add_mesh(mesh,scalars='ascent_m',cmap=cmap,clim=(0,5000),show_scalar_bar=False,ambient=.45,diffuse=.55,specular=.2,specular_power=25,show_edges=True,edge_color='#5D7B89',line_width=.5)
        markers=pv.PolyData(points+np.array([0,0,.025])).glyph(scale=False,geom=pv.Sphere(radius=.065,theta_resolution=10,phi_resolution=10))
        pl.add_mesh(markers,color='#223746',ambient=.65,diffuse=.35)
        for axis_end in ((8.4,-.5,0),(-.5,8.4,0),(-.5,-.5,5000/600)):
            pl.add_mesh(pv.Line((-.5,-.5,0),axis_end).tube(radius=.012),color='#9CAEB9',ambient=1,diffuse=0)
        label_points=[];labels=[]
        for idx in (0,2,4,6,8):
            label_points.extend([[idx,-.9,0],[8.8,idx,0]]);labels.extend([f'{fs[idx]:g}',f'{cs[idx]:g}'])
        for height in range(0,5001,1000):label_points.append([-.9,-.5,height/600]);labels.append(str(height))
        pl.add_point_labels(label_points,labels,font_size=23,text_color='#334B5D',show_points=False,shape=None,always_visible=True)
        pl.add_light(pv.Light(position=(-5,-8,20),focal_point=(4,4,1),intensity=.8,light_type='scene light'))
        pl.add_light(pv.Light(position=(15,10,16),focal_point=(4,4,1),intensity=.35,light_type='scene light'))
        pl.enable_shadows();pl.enable_anti_aliasing('ssaa');pl.camera_position=[(19,-25,24),(4,4,3),(0,0,1)];pl.enable_parallel_projection();pl.camera.parallel_scale=8.4
        panels.append(pl.screenshot(out/f'{person}-surface.png'));pl.close()
    fig,axs=plt.subplots(1,2,figsize=(11,5.3),layout='constrained')
    for ax,img,person in zip(axs,panels,('tourist','rescue')):
        ax.imshow(img);ax.axis('off');ax.set_title(person.capitalize());ax.text(.46,.06,'Initial fatigue $F_0$',transform=ax.transAxes,ha='center');ax.text(.87,.18,'Capacity $C$',transform=ax.transAxes,ha='center');ax.text(.025,.58,'Ascent (m)',transform=ax.transAxes,rotation=90,ha='center')
    fig.colorbar(plt.cm.ScalarMappable(norm=norm,cmap=cmap),ax=axs,shrink=.7,label='Cumulative ascent (m)')
    for ext in ('png','pdf'):fig.savefig(out/f'continuous-surface.{ext}',dpi=300)
    plt.close(fig)
    (out/'metadata.json').write_text(json.dumps(dict(source_sha256=hashlib.sha256((a.run/'summary.csv').read_bytes()).hexdigest(),script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),cases=len(rows),surface='Piecewise linear within sampled triangles sharing stopping class and rest count; transition triangles omitted; no smooth interpolation; dark points are actual simulations',transition_faces=transition_count,pyvista=pv.__version__,matplotlib=matplotlib.__version__,random_seed='not applicable'),indent=2),encoding='utf-8')
    print(out)
if __name__=='__main__':main()
