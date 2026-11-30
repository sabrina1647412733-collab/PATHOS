import hashlib
import json
import struct
import xml.etree.ElementTree as ET
from pathlib import Path
from PIL import Image

ROOT=Path(__file__).resolve().parents[2]


def test_five_distinct_pathogen_images_match_verified_files_and_credits():
    sources=json.loads((ROOT/'data/PATHOGEN-IMAGES.json').read_text(encoding='utf-8'))
    assert set(sources)=={'COVID-19','流感','登革热','埃博拉病毒病','麻疹'}
    assert len({s['sha256'] for s in sources.values()})==5
    for entry in sources.values():
        file=ROOT/'frontend/public'/entry['src'].lstrip('/')
        assert hashlib.sha256(file.read_bytes()).hexdigest()==entry['sha256']
        with Image.open(file) as image:
            assert image.size==(entry['width'],entry['height'])
        assert entry['source_url'].startswith('https://wwwn.cdc.gov/phil/Details.aspx?pid=')
        assert 'CDC' in entry['credit'] and 'Public domain' in entry['license']


def test_anatomical_models_are_original_self_contained_glb_and_cell_target_exists():
    manifest=json.loads((ROOT/'data/HUMAN-ASSETS.json').read_text(encoding='utf-8'))
    assert manifest['license']=='CC BY 4.0'
    nodes=[]
    for asset in manifest['assets']:
        raw=(ROOT/'frontend/public/anatomy'/asset['file']).read_bytes()
        assert hashlib.sha256(raw).hexdigest()==asset['sha256']
        magic,version,length=struct.unpack_from('<4sII',raw)
        assert magic==b'glTF' and version==2 and length==len(raw)
        size=struct.unpack_from('<I',raw,12)[0];model=json.loads(raw[20:20+size])
        assert all('uri' not in buffer for buffer in model['buffers'])
        nodes.extend(n['name'] for n in model['nodes'])
    assert 'VH_M_skin' in nodes and 'VH_M_lungs' in nodes
    file=ROOT/'frontend/public/anatomy/alveolus.svg'
    assert hashlib.sha256(file.read_bytes()).hexdigest()==manifest['tissue']['sha256']
    root=ET.fromstring(file.read_bytes())
    assert any(n.get('id')=='Type_II_Pneumocyte_1' for n in root.iter())
    assert not any(n.tag.endswith('script') for n in root.iter())
