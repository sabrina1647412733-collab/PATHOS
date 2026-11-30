import csv
import hashlib
import importlib.util
import json
from pathlib import Path
from fastapi.testclient import TestClient
from app.main import app

ROOT = Path(__file__).resolve().parents[2]


def test_provincial_reports_match_archived_original_and_keep_cumulative_period():
    client = TestClient(app)
    data = client.get('/api/atlas/china-provinces?day=2023-01-01').json()
    assert data['metadata']['status'] == 'available'
    assert len(data['rows']) == 33
    with (ROOT / 'data/JHU-confirmed-global.csv').open(encoding='utf-8-sig', newline='') as file:
        raw = {r['Province/State']: r['1/1/23'] for r in csv.DictReader(file) if r['Country/Region'] == 'China'}
    for row in data['rows']:
        assert row['value'] == int(raw[row['province']])
        assert row['metric'] == 'cumulative_confirmed'
        assert row['period_end'] == '2023-01-01'
    provenance = json.loads((ROOT / 'data/JHU-SOURCE.json').read_text())
    assert hashlib.sha256((ROOT / 'data/JHU-confirmed-global.csv').read_bytes()).hexdigest() == provenance['sha256']


def test_provincial_missing_dates_or_unavailable_diseases_never_fall_back_to_other_reports():
    client = TestClient(app)
    for query in ['day=2018-01-01', 'day=2026-01-01', 'day=2023-01-01&disease=influenza']:
        data = client.get('/api/atlas/china-provinces?' + query).json()
        assert data['rows'] == [] and data['metadata']['status'] == 'no_data'
    assert client.get('/api/atlas/china-provinces?day=invalid').status_code == 422


def test_settlements_preserve_original_positions_and_province_polygon_join():
    raw = json.loads((ROOT / 'data/populated-places.geojson').read_text(encoding='utf-8'))
    originals = {str(f['properties']['ne_id']): f for f in raw['features']}
    points = json.loads((ROOT / 'frontend/public/settlements.geojson').read_text(encoding='utf-8'))['features']
    boundaries = json.loads((ROOT / 'frontend/public/china-provinces.geojson').read_text(encoding='utf-8'))['features']
    by_name = {f['properties']['jhu_name']: f['geometry'] for f in boundaries}
    spec = importlib.util.spec_from_file_location('build_settlements', ROOT / 'scripts/build_settlements.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert len(points) > 7000
    for point in points:
        original = originals[point['id']]
        assert point['geometry'] == original['geometry']
        assert point['properties']['population_weight'] == original['properties']['pop_max'] > 0
        if point['properties']['province']:
            assert module.contains(by_name[point['properties']['province']], point['geometry']['coordinates'])
    # Geography includes genuine Tibetan towns, rather than masking an entire province.
    assert any(p['properties']['province'] == 'Tibet' for p in points)
    assert not any('cases' in p['properties'] for p in points)
