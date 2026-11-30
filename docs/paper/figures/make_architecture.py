from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

out = Path(__file__).with_name('architecture.png')
fig, ax = plt.subplots(figsize=(12, 6.2), dpi=200)
ax.set_xlim(0, 12); ax.set_ylim(0, 6.2); ax.axis('off')
fig.patch.set_facecolor('#f7f7f4')

def box(x, y, w, h, title, lines, color):
    p = FancyBboxPatch((x, y), w, h, boxstyle='round,pad=0.04,rounding_size=0.12',
                       linewidth=1.2, edgecolor='#53656c', facecolor=color)
    ax.add_patch(p)
    ax.text(x + w/2, y + h - .22, title, ha='center', va='top', fontsize=11, weight='bold', color='#24343b')
    ax.text(x + w/2, y + h - .52, '\n'.join(lines), ha='center', va='top', fontsize=8.2, color='#3c4c53', linespacing=1.5)

def arrow(x1, y1, x2, y2, label=''):
    ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle='-|>', mutation_scale=12,
                                 linewidth=1.1, color='#8a6a5a'))
    if label:
        ax.text((x1+x2)/2, (y1+y2)/2 + .12, label, ha='center', va='bottom', fontsize=7.5, color='#7d5d50')

box(0.4, 4.35, 3.1, 1.35, 'Browser / Client', ['React 19 + TypeScript', 'MapLibre GL / Three.js', 'Zustand state; responsive UI'], '#e9efe9')
box(4.2, 4.35, 3.0, 1.35, 'FastAPI API', ['session auth / RBAC', 'atlas + research endpoints', 'micro upload / evaluation'], '#e7edf2')
box(7.9, 4.35, 3.5, 1.35, 'Compute workers', ['Otsu + morphology', 'watershed isolation', 'bootstrap / SEIR / Ridge'], '#f1e9e0')
box(4.2, 1.2, 3.0, 1.7, 'PostgreSQL 17 + PostGIS', ['countries / events', 'weekly observations', 'users / sessions / artifacts'], '#e6e9df')
box(7.9, 1.2, 3.5, 1.7, 'Local evidence store', ['original microscopy images', 'labels / overlays / CSV', 'evidence ZIP + SHA256'], '#efeadf')
box(0.4, 1.2, 3.1, 1.7, 'Open data sources', ['WHO COVID-19 weekly', 'JHU CSSE China', 'Natural Earth / open anatomy'], '#f1e6e2')
arrow(3.5, 5.0, 4.2, 5.0, 'HTTPS / JSON')
arrow(7.2, 5.0, 7.9, 5.0, 'jobs')
arrow(5.7, 4.35, 5.7, 2.9, 'SQLAlchemy')
arrow(9.65, 4.35, 9.65, 2.9, 'files')
arrow(3.5, 2.0, 4.2, 2.0, 'sync')
arrow(6.8, 2.0, 7.9, 2.0, 'provenance')
ax.text(6.0, 0.55, 'Figure 1. PATHOS system architecture: data, API, compute and reproducibility layers.',
        ha='center', va='center', fontsize=9, color='#53656c')
fig.tight_layout()
fig.savefig(out, bbox_inches='tight', facecolor=fig.get_facecolor())
print(out)
