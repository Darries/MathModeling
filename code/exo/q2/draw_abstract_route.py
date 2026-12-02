"""Deterministic SVG route profile, standard library only; no geographic data."""
from pathlib import Path
from math import sin, radians, hypot, isclose
import json, csv

ROOT=Path(__file__).resolve().parents[3]
OUT=ROOT/'results/member-b-tests/EXO-Q2-010_2026-12-02_route-profile/revision-03'


def main():
    OUT.mkdir(parents=True,exist_ok=False)
    colors={'Ramp':'#2E5D87','Stairs':'#F8924C','Level':'#83C7DC'}
    rows=[]; s=h=0.0
    for module in range(3):
        for kind,length,rise in [('Ramp',800,800*sin(radians(9))),('Stairs',1000*hypot(.15,.30),150),('Level',200,0)]:
            rows.append(dict(id=len(rows)+1,kind=kind,s0=s,s1=s+length,h0=h,h1=h+rise,length_m=length,rise_m=rise))
            s+=length;h+=rise
    assert isclose(s,4006.2305898749055,abs_tol=1e-8)
    assert isclose(h,825.442716096554,abs_tol=1e-8)
    (OUT/'geometry.json').write_text(json.dumps(dict(status='constructed geometry, not measured terrain',segments=rows,total_path_m=s,total_ascent_m=h),ensure_ascii=False,indent=2),encoding='utf-8')
    with (OUT/'segments.csv').open('w',newline='',encoding='utf-8-sig') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    svg=['<svg xmlns="http://www.w3.org/2000/svg" width="1400" height="760" viewBox="0 0 1400 760">',
         '<rect width="1400" height="760" fill="#fff"/>',
         '<style>text{font-family:Arial,sans-serif;fill:#25384a}</style>']
    def text(x,y,value,size=20,extra=''):
        svg.append(f'<text x="{x}" y="{y}" font-size="{size}" {extra}>{value}</text>')
    def line(x1,y1,x2,y2,color='#dce4e9',width=1):
        svg.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="{width}"/>')
    left,right,top,bottom=115,1300,125,620
    X=lambda z:left+(right-left)*z/4200
    Y=lambda z:bottom-(bottom-top)*z/900
    for value in range(0,901,150):
        line(left,Y(value),right,Y(value));text(left-20,Y(value)+6,str(value),17,'text-anchor="end"')
    for value in range(0,4001,500):
        line(X(value),bottom,X(value),bottom+6,'#536879');text(X(value),bottom+31,f'{value/1000:g}',17,'text-anchor="middle"')
    line(left,bottom,right,bottom,'#536879',2)
    text(80,100,'Relative elevation (m)',22)
    text(700,690,'Distance along route (km)',22,'text-anchor="middle"')
    for row in rows:
        x0,x1,y0,y1=X(row['s0']),X(row['s1']),Y(row['h0']),Y(row['h1'])
        svg.append(f'<polygon points="{x0},{bottom} {x0},{y0} {x1},{y1} {x1},{bottom}" fill="{colors[row["kind"]]}" opacity="0.12"/>')
        line(x0,y0,x1,y1,colors[row['kind']],5)
        if row['kind']=='Level':
            svg.append(f'<circle cx="{x1}" cy="{y1}" r="7" fill="white" stroke="#2E5D87" stroke-width="3"/>')
            label={3:'R1',6:'R2',9:'End'}[row['id']]
            text(x1-8,y1-30,label,16,'text-anchor="end"')
    for i,(kind,color) in enumerate(colors.items()):
        x=460+i*190
        line(x,65,x+30,65,color,5)
        text(x+40,72,'Ramp (9°)' if kind=='Ramp' else kind,21)
    svg.append('<circle cx="1065" cy="65" r="7" fill="white" stroke="#2E5D87" stroke-width="3"/>')
    text(1080,72,'Proposed rest site',20)
    svg.append('</svg>')
    content='\n'.join(svg)
    (OUT/'route-profile.svg').write_text(content,encoding='utf-8')
    (OUT/'route-profile.html').write_text('<!doctype html><meta charset="utf-8"><style>@page{size:1400px 760px;margin:0}body{margin:0}</style>'+content,encoding='utf-8')
    print(OUT)


if __name__=='__main__':main()
