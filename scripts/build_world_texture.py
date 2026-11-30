"""Generate a dark editorial world-map texture used as a decorative background/fallback."""
from pathlib import Path
import json
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'data' / 'countries.geojson'
TARGET = ROOT / 'frontend' / 'public' / 'textures' / 'world-map-dark.png'
W, H = 1800, 1000
SCALE = 2


def project(lon, lat):
    return ((lon + 180.0) / 360.0 * W * SCALE, (90.0 - lat) / 180.0 * H * SCALE)


def each_polygon(geometry):
    if geometry['type'] == 'Polygon':
        yield geometry['coordinates']
    elif geometry['type'] == 'MultiPolygon':
        yield from geometry['coordinates']


def main():
    data = json.loads(SOURCE.read_text(encoding='utf-8'))
    image = Image.new('RGB', (W * SCALE, H * SCALE), '#071016')
    draw = ImageDraw.Draw(image, 'RGBA')

    # graticule
    for lon in range(-180, 181, 30):
        x = (lon + 180.0) / 360.0 * W * SCALE
        draw.line([(x, 0), (x, H * SCALE)], fill=(38, 62, 75, 55), width=1)
    for lat in range(-60, 61, 30):
        y = (90.0 - lat) / 180.0 * H * SCALE
        draw.line([(0, y), (W * SCALE, y)], fill=(38, 62, 75, 55), width=1)

    for feature in data['features']:
        geometry = feature.get('geometry')
        if not geometry:
            continue
        for polygon in each_polygon(geometry):
            if not polygon:
                continue
            outer = polygon[0]
            points = [project(*p[:2]) for p in outer]
            if len(points) >= 3:
                draw.polygon(points, fill=(16, 27, 35, 255))
                draw.line(points + [points[0]], fill=(52, 83, 97, 190), width=2)

    # vignette
    mask = Image.new('L', (W * SCALE, H * SCALE), 0)
    mdraw = ImageDraw.Draw(mask)
    mdraw.ellipse((-300, -260, W * SCALE + 300, H * SCALE + 260), fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(220))
    dark = Image.new('RGB', image.size, '#03070a')
    image = Image.composite(image, dark, mask)

    image = image.resize((W, H), Image.Resampling.LANCZOS)
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    image.save(TARGET, optimize=True)
    print('wrote', TARGET, image.size, TARGET.stat().st_size, 'bytes')


if __name__ == '__main__':
    main()
