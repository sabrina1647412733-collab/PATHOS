"""Build a reproducible cartographic proxy from real Natural Earth settlement points.

No random positions, inferred patients, or synthetic observations are generated.
"""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
URL = 'https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_10m_populated_places_simple.geojson'


def in_ring(x, y, ring):
    inside = False
    for a, b in zip(ring, ring[1:]):
        if (a[1] > y) != (b[1] > y):
            cross = (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]) + a[0]
            if x < cross:
                inside = not inside
    return inside


def contains(geometry, coordinates):
    polygons = [geometry['coordinates']] if geometry['type'] == 'Polygon' else geometry['coordinates']
    x, y = coordinates
    return any(in_ring(x, y, polygon[0]) and not any(in_ring(x, y, hole) for hole in polygon[1:]) for polygon in polygons)


def build():
    raw = ROOT / 'data/populated-places.geojson'
    boundary = ROOT / 'frontend/public/china-provinces.geojson'
    provinces = json.loads(boundary.read_text(encoding='utf-8'))['features']
    features = []
    for feature in json.loads(raw.read_text(encoding='utf-8'))['features']:
        p = feature['properties']
        xy = feature['geometry']['coordinates']
        population = p.get('pop_max')
        iso = p.get('iso_a2')
        if not population or population <= 0 or not iso or len(iso) != 2:
            continue
        province = None
        if iso in ('CN', 'HK', 'MO', 'TW'):
            matches = [f['properties']['jhu_name'] for f in provinces if contains(f['geometry'], xy)]
            if len(matches) == 1:
                province = matches[0]
        features.append({'type': 'Feature', 'id': str(p['ne_id']), 'geometry': feature['geometry'], 'properties': {
            'name': p['name'], 'iso2': iso, 'province': province, 'population_weight': population,
        }})
    result = {'type': 'FeatureCollection', 'features': features}
    out = ROOT / 'frontend/public/settlements.geojson'
    out.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    provenance = {
        'source_url': URL, 'description_url': 'https://www.naturalearthdata.com/downloads/10m-cultural-vectors/10m-populated-places/',
        'source': 'Natural Earth populated places', 'license': 'Public domain',
        'raw_sha256': hashlib.sha256(raw.read_bytes()).hexdigest(),
        'derived_sha256': hashlib.sha256(out.read_bytes()).hexdigest(),
        'province_boundary_sha256': hashlib.sha256(boundary.read_bytes()).hexdigest(),
        'count': len(features), 'province_join': 'Point in polygon; ambiguous or unmatched points excluded from provincial proxy',
        'limitations': 'Selected towns, not a complete population census or population raster. POP_MAX metro estimates have mixed reference years. Only a cartographic weighting proxy; not case locations, measured spread, or risk.',
    }
    (ROOT / 'data/SETTLEMENTS-SOURCE.json').write_text(json.dumps(provenance, indent=2), encoding='utf-8')
    print(f'{len(features)} true settlement positions; {sum(bool(f["properties"]["province"]) for f in features)} provincial joins')


if __name__ == '__main__':
    build()
