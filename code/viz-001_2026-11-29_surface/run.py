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
from matplotlib.colors import Normalize
from matplotlib.cm import ScalarMappable

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'results/viz-001_2026-11-29_surface/run-001_2026-11-29_A'
parser = argparse.ArgumentParser()
parser.add_argument('--revision', default='02', choices=['02','03','04'])
OUT = OUT / ('revision-' + parser.parse_args().revision)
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
cmap = plt.get_cmap('viridis')

fig = plt.figure(figsize=(8, 6))
ax = fig.add_subplot(projection='3d')
s = ax.plot_surface(X, Y, Z/1000, cmap=cmap, vmin=-1.4, vmax=-.2)
ax.set(xlabel='x (km)', ylabel='y (km)', zlabel='Elevation (km)',
       title='Draft: synthetic basin (not observed data)')
fig.colorbar(s, ax=ax, shrink=.65, label='Elevation (km)', pad=.12)
fig.savefig(OUT/'01_draft.png', dpi=180)
plt.close(fig)

fig = plt.figure(figsize=(12, 6.2), facecolor='white')
ax = fig.add_subplot(121, projection='3d')
ax.plot_surface(X, Y, Z/1000, facecolors=cmap(norm(Z)), shade=False,
                rcount=81, ccount=101, linewidth=0, antialiased=False)
ax.set(xlabel='x (km)', ylabel='y (km)', zlabel='Elevation (km)',
       xlim=(-5,5), ylim=(-4,4), zlim=(-1.4,-.2), title='A  |  Surface at true spatial scale')
ax.set_box_aspect((10,8,1.2))
ax.view_init(elev=28, azim=-55)
ax.tick_params(labelsize=8)
ax.set_zticks([-1.4, -.2])
ax2 = fig.add_subplot(122)
ax2.pcolormesh(X, Y, Z, cmap=cmap, norm=norm, shading='auto', rasterized=True)
cs=ax2.contour(X, Y, Z, levels=[-1200,-900,-600,-300], colors='white', linewidths=.8)
ax2.clabel(cs, inline=True, fontsize=8, fmt='%d m')
ax2.plot(0,0,'+',color='white',markersize=9)
ax2.set(xlabel='x (km)', ylabel='y (km)', title='B  |  Plan view and elevation contours')
ax2.set_aspect('equal')
fig.colorbar(ScalarMappable(norm=norm,cmap=cmap), ax=ax2, shrink=.8,
             label='Elevation (m)', pad=.04)
fig.suptitle('Synthetic basin | controlled plotting test', fontsize=16, fontweight='bold', y=.97)
fig.text(.5,.035,'SIMULATED DATA - not real seafloor measurements. Vertical exaggeration: 1x.\n'
         'z = -200 - 1200 exp[-(x/2)^2 - (y/1.5)^2] m; x, y in km.',
         ha='center', fontsize=10, color='#374151')
fig.subplots_adjust(left=.04,right=.94,bottom=.18,top=.84,wspace=.30)
fig.savefig(OUT/'02_reviewed.png', dpi=240)
fig.savefig(OUT/'02_reviewed.pdf')
plt.close(fig)
record={'date':'2026-11-29','skill':'scientific-surface-draft v0.2',
        'data_kind':'deterministic synthetic teaching data','random_seed':None,
        'seed_reason':'no randomness','python':platform.python_version(),
        'numpy':np.__version__,'matplotlib':matplotlib.__version__,
        'checks':checks,'min_elevation_m':float(Z.min()),'max_elevation_m':float(Z.max()),
        'grid_sha256':hashlib.sha256((OUT/'grid.csv').read_bytes()).hexdigest(),
        'script_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'skill_sha256':hashlib.sha256((ROOT/'skills/visualization/scientific-surface-draft/SKILL.md').read_bytes()).hexdigest(),
        'scope':'same-example self-check; no independent or held-out test'}
(OUT/'checks.json').write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(record,ensure_ascii=False,indent=2))
