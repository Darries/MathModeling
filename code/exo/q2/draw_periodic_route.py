"""Two displayed cycles of an unbounded constructed ascent, SVG only."""
from pathlib import Path
from math import sin,radians,hypot,isclose
import json,csv

ROOT=Path(__file__).resolve().parents[3]
OUT=ROOT/'results/member-b-tests/EXO-Q2-010_2026-12-02_route-profile/revision-04'


def main():
    OUT.mkdir(parents=True,exist_ok=False)
    colors={'Ramp':'#2E5D87','Stairs':'#F8924C','Level':'#83C7DC'}
    period=[];s=h=0.
    for _ in range(3):
        for kind,length,rise in [('Ramp',800,800*sin(radians(9))),('Stairs',1000*hypot(.15,.3),150),('Level',200,0)]:
            period.append(dict(segment=len(period)+1,kind=kind,s0=s,s1=s+length,h0=h,h1=h+rise,length_m=length,rise_m=rise));s+=length;h+=rise
    assert isclose(s,4006.2305898749055,abs_tol=1e-8) and isclose(h,825.442716096554,abs_tol=1e-8)
    rows=[dict(p,cycle=c+1,s0=p['s0']+c*s,s1=p['s1']+c*s,h0=p['h0']+c*h,h1=p['h1']+c*h) for c in range(2) for p in period]
    (OUT/'geometry.json').write_text(json.dumps(dict(status='constructed infinite upward route; two displayed cycles only',period_path_m=s,period_ascent_m=h,period_segments=period,displayed_segments=rows,stop='first battery depletion or fatigue limit, not cycle boundary'),indent=2),encoding='utf-8')
    with (OUT/'segments.csv').open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    svg=['<svg xmlns="http://www.w3.org/2000/svg" width="1400" height="760" viewBox="0 0 1400 760">','<rect width="1400" height="760" fill="white"/>','<style>text{font-family:Arial,sans-serif;fill:#25384a}</style>']
    def text(x,y,value,size=20,extra=''):svg.append(f'<text x="{x}" y="{y}" font-size="{size}" {extra}>{value}</text>')
    def line(x1,y1,x2,y2,color='#dce4e9',width=1,extra=''):svg.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="{width}" {extra}/>')
    left,right,top,bottom=115,1300,150,620
    X=lambda z:left+(right-left)*z/8700
    Y=lambda z:bottom-(bottom-top)*z/1800
    for v in range(0,1801,300):
        line(left,Y(v),right,Y(v));text(left-20,Y(v)+6,str(v),17,'text-anchor="end"')
    for v in range(0,8001,1000):
        line(X(v),bottom,X(v),bottom+6,'#536879');text(X(v),bottom+31,str(v//1000),17,'text-anchor="middle"')
    line(left,bottom,right,bottom,'#536879',2)
    text(80,120,'Relative elevation (m)',22)
    text(700,690,'Distance along route (km)',22,'text-anchor="middle"')
    line(X(s),top,X(s),bottom,'#8899a6',1.5,'stroke-dasharray="6 6"')
    text(X(s/2),138,'Cycle 1',20,'text-anchor="middle"');text(X(1.5*s),138,'Cycle 2',20,'text-anchor="middle"')
    for p in rows:
        x0,x1,y0,y1=X(p['s0']),X(p['s1']),Y(p['h0']),Y(p['h1']);color=colors[p['kind']]
        svg.append(f'<polygon points="{x0},{bottom} {x0},{y0} {x1},{y1} {x1},{bottom}" fill="{color}" opacity="0.10"/>')
        line(x0,y0,x1,y1,color,4)
        if p['kind']=='Level':
            svg.append(f'<circle cx="{x1}" cy="{y1}" r="6" fill="white" stroke="#2E5D87" stroke-width="2.5"/>')
            if p['cycle']==1:text(x1-8,y1-20,f'R{p["segment"]//3}',16,'text-anchor="end"')
    svg.append('<defs><marker id="arrow" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0,0 L8,4 L0,8" fill="#2E5D87"/></marker></defs>')
    line(X(2*s),Y(2*h),X(2*s+400),Y(2*h+400*sin(radians(9))),'#2E5D87',3,'stroke-dasharray="6 5" marker-end="url(#arrow)"')
    text(X(2*s+180),Y(2*h)-24,'...',25,'text-anchor="middle"')
    for i,(kind,color) in enumerate(colors.items()):
        x=410+i*190;line(x,65,x+30,65,color,4);text(x+40,72,'Ramp (9°)' if kind=='Ramp' else kind,21)
    svg.append('<circle cx="1015" cy="65" r="6" fill="white" stroke="#2E5D87" stroke-width="2.5"/>');text(1030,72,'Rest site',20)
    svg.append('</svg>');content='\n'.join(svg)
    (OUT/'route-profile.svg').write_text(content,encoding='utf-8')
    (OUT/'route-profile.html').write_text('<!doctype html><meta charset="utf-8"><style>@page{size:1400px 760px;margin:0}body{margin:0}</style>'+content,encoding='utf-8')
    print(OUT)


if __name__=='__main__':main()
