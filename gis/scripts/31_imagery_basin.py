"""Coarse aerial imagery of the whole quadtree root (16 m), used only for distant ground."""
import io
from concurrent.futures import ThreadPoolExecutor
from common import *
import numpy as np
from PIL import Image
SVC = 'https://basemap.nationalmap.gov/arcgis/rest/services/USGSImageryOnly/MapServer'
R = AREA['root']; n, px = 4, 1024; s = R['size'] / n
def t(c, r):
    b = (R['west'] + c * s, R['north'] - (r + 1) * s, R['west'] + (c + 1) * s, R['north'] - r * s)
    return c, r, Image.open(io.BytesIO(get(SVC + '/export', dict(bbox=','.join(map(str, b)), bboxSR=26916, imageSR=26916, size=f'{px},{px}', format='png24', f='image')).content)).convert('RGB')
out = Image.new('RGB', (n * px, n * px))
with ThreadPoolExecutor(4) as ex:
    for c, r, i in ex.map(lambda q: t(*q), [(c, r) for c in range(n) for r in range(n)]): out.paste(i, (c * px, r * px))
out.save(RAW / 'imagery_root.png'); print(out.size)
