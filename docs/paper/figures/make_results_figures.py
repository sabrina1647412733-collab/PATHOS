from pathlib import Path
from datetime import date
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from sqlalchemy import select
from app.db import SessionLocal
from app import models as m
from app.research_compute import evaluate, simulate

out = Path(__file__).parent
with SessionLocal() as db:
    source = db.scalar(select(m.DataSource).where(m.DataSource.name == 'WHO COVID-19 weekly'))
    disease = db.scalar(select(m.Disease).where(m.Disease.name == 'COVID-19'))
    country = db.scalar(select(m.Country).where(m.Country.iso2 == 'DE'))
    rows = list(db.scalars(select(m.Observation).where(
        m.Observation.country_id == country.id,
        m.Observation.source_id == source.id,
        m.Observation.disease_id == disease.id,
        m.Observation.metric == 'new_cases',
        m.Observation.period_end >= date(2021, 1, 3),
        m.Observation.period_end <= date(2023, 1, 1),
    ).order_by(m.Observation.period_end)))
    split = sum(r.period_end < date(2022, 10, 2) for r in rows)
    values = [float(r.value) for r in rows]
    result = evaluate(values, split, 1)
    test_rows = rows[split:]
    x = list(range(len(test_rows)))
    fig, ax = plt.subplots(figsize=(8.4, 4.2), dpi=200)
    ax.plot(x, [float(r.value) for r in test_rows], label='Observed (WHO reported)', color='#2d3f48', linewidth=2)
    ax.plot(x, result['ridge'], label='Ridge recursive', color='#b67c66', linewidth=1.8)
    ax.plot(x, result['baseline'], label='Persistence baseline', color='#7f9ba3', linewidth=1.6, linestyle='--')
    ticks = sorted(set([0, len(x)//2, len(x)-1]))
    ax.set_xticks(ticks, [str(test_rows[i].period_end) for i in ticks], rotation=0)
    ax.set_title('Germany: fixed-origin holdout (COVID-19 weekly reported cases)', fontsize=10)
    ax.set_xlabel('Reporting week'); ax.set_ylabel('Reported persons / week')
    ax.grid(alpha=.2); ax.legend(frameon=False, fontsize=8)
    fig.tight_layout(); fig.savefig(out / 'forecast_de.png', bbox_inches='tight', facecolor='white')
    print('forecast', result['metrics']['ridge']['mae'], result['metrics']['baseline']['mae'])

sim = simulate(100000, 20, 10, 0, .35, 5.2, 7, 180)
fig, ax = plt.subplots(figsize=(8.4, 4.2), dpi=200)
days = [r['day'] for r in sim['rows']]
ax.plot(days, [r['I'] for r in sim['rows']], label='Infectious (I)', color='#b56b55', linewidth=2)
ax.plot(days, [r['E'] for r in sim['rows']], label='Exposed (E)', color='#c6a168', linewidth=1.7)
ax.set_title('SEIR scenario: illustrative parameters, not a forecast', fontsize=10)
ax.set_xlabel('Day'); ax.set_ylabel('Persons (simulated)')
ax.grid(alpha=.2); ax.legend(frameon=False, fontsize=8)
fig.tight_layout(); fig.savefig(out / 'seir_default.png', bbox_inches='tight', facecolor='white')
print('seir', sim['peak_infected'], sim['peak_day'])
