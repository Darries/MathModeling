"""Deterministic teaching terrain; no real bathymetry or external scripts."""
from pathlib import Path
import hashlib
import json
import platform
import argparse
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.patheffects as pe
from matplotlib.colors import Normalize, LinearSegmentedColormap
from matplotlib.cm import ScalarMappable

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'results/viz-001_2026-11-29_surface/run-002_2026-11-29_A/reversed-02'
OUT.mkdir(parents=True, exist_ok=False)
x = np.linspace(-5, 5, 101)
y = np.linspace(-4, 4, 81)
X, Y = np.meshgrid(x, y)
Z = -200 - 1200 * np.exp(-((X / 2)**2 + (Y / 1.5)**2))  # metres
checks = {
    'grid_shape_81_by_101': Z.shape == (81, 101),
    'all_finite': bool(np.isfinite(Z).all()),
    'center_minus_1400_m': bool(np.isclose(Z[40, 50], -1400)),
    'range_minus_1400_to_minus_200_m': bool(((Z >= -1400) & (Z <= -200)).all()),
    'x_symmetry': bool(np.allclose(Z, Z[:, ::-1])),
    'y_symmetry': bool(np.allclose(Z, Z[::-1, :])),
    'off_center_x2_y0': bool(np.isclose(Z[40, 70], -200 - 1200/np.e)),
}
assert all(checks.values()), checks
np.savetxt(OUT/'grid.csv', np.column_stack([X.ravel(), Y.ravel(), Z.ravel()]),
           delimiter=',', header='x_km,y_km,elevation_m', comments='', fmt='%.10f')
plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 10})
norm = Normalize(-1400, -200)
palette = ['#2E5D87','#4F93C2','#83C7DC','#C9EDE8','#FFF4D9','#FDC567','#F8924C','#EF6F6C']
palette = palette[::-1]
cmap = LinearSegmentedColormap.from_list('user_reference', palette, N=256)

checks['low_elevation_is_coral'] = bool(np.allclose(cmap(norm(-1400))[:3], matplotlib.colors.to_rgb('#EF6F6C')))
checks['high_elevation_is_blue'] = bool(np.allclose(cmap(norm(-200))[:3], matplotlib.colors.to_rgb('#2E5D87')))
assert all(checks.values())
fig = plt.figure(figsize=(12, 6.2), facecolor='white')
ax = fig.add_subplot(121, projection='3d')
ax.plot_surface(X, Y, Z/1000, facecolors=cmap(norm(Z)), shade=False,
                rcount=81, ccount=101, linewidth=0, antialiased=False)
ax.set(xlabel='x (km)', ylabel='y (km)', zlabel='Elevation (km)',
       xlim=(-5,5), ylim=(-4,4), zlim=(-1.4,-.2), title='A  |  Surface | vertical scale 2x')
ax.set_box_aspect((10,8,2.4))
ax.view_init(elev=32, azim=-55)
ax.tick_params(labelsize=8)
ax.set_zticks([-1.4, -.8, -.2])
ax2 = fig.add_subplot(122)
ax2.pcolormesh(X, Y, Z, cmap=cmap, norm=norm, shading='auto', rasterized=True)
cs=ax2.contour(X, Y, Z, levels=[-1200,-900,-600,-300], colors='white', linewidths=.8)
labels = ax2.clabel(cs, inline=True, fontsize=8, fmt='%d m')
for label in labels:
    label.set_path_effects([pe.withStroke(linewidth=2, foreground='#29495E')])
ax2.plot(0,0,'+',color='white',markersize=9)
ax2.set(xlabel='x (km)', ylabel='y (km)', title='B  |  Plan view and elevation contours')
ax2.set_aspect('equal')
fig.colorbar(ScalarMappable(norm=norm,cmap=cmap), ax=ax2, shrink=.8,
             label='Elevation (m)', pad=.04)
fig.suptitle('Synthetic basin | reversed palette test 002', fontsize=16, fontweight='bold', y=.97)
fig.text(.5,.035,'SIMULATED DATA - not real seafloor measurements. Vertical exaggeration: 2x (display only).\n'
         'z = -200 - 1200 exp[-(x/2)^2 - (y/1.5)^2] m; x, y in km.',
         ha='center', fontsize=10, color='#374151')
fig.subplots_adjust(left=.04,right=.94,bottom=.18,top=.84,wspace=.30)
fig.savefig(OUT/'02_reviewed.png', dpi=240)
fig.savefig(OUT/'02_reviewed.pdf')
plt.close(fig)
record={'date':'2026-11-29','skill':'scientific-surface-draft v0.2 + user palette override', 'palette':palette, 'vertical_exaggeration':2, 'elevation_angle':32,
        'data_kind':'deterministic synthetic teaching data','random_seed':None,
        'seed_reason':'no randomness','python':platform.python_version(),
        'numpy':np.__version__,'matplotlib':matplotlib.__version__,
        'checks':checks,'min_elevation_m':float(Z.min()),'max_elevation_m':float(Z.max()),
        'grid_sha256':hashlib.sha256((OUT/'grid.csv').read_bytes()).hexdigest(),
        'script_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'skill_sha256':hashlib.sha256((ROOT/'skills/visualization/scientific-surface-draft/SKILL.md').read_bytes()).hexdigest(),
        'scope':'same-example self-check; no independent or held-out test'}
previous = ROOT/'results/viz-001_2026-11-29_surface/run-001_2026-11-29_A/revision-03/grid.csv'
record['checks']['same_grid_as_round_1'] = (OUT/'grid.csv').read_bytes() == previous.read_bytes()
assert record['checks']['same_grid_as_round_1']
(OUT/'checks.json').write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(record,ensure_ascii=False,indent=2))
