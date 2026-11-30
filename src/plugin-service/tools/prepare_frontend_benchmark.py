"""Keep RGB benchmark inputs and PSD scoring labels outside runtime/sample data."""
import hashlib
import json
from pathlib import Path

import cv2
import numpy as np
from psd_tools import PSDImage
from psd_tools.composite.vector import draw_vector_mask

ROOT = Path(__file__).resolve().parents[1]
output = ROOT/'reference/frontend-heldout'
inventory = json.loads((ROOT/'reference/model-comparison/annotation-inventory.json').read_text(encoding='utf-8'))
cases = []
for entry in inventory:
    if entry['style'] not in ('款式3', '款式4', '款式5'):
        continue
    psd = PSDImage.open(entry['path'])
    w, h = psd.size
    original = next(layer for layer in psd.descendants() if layer.name.lower() == 'bg' and not layer.is_group() and layer.bbox == (0, 0, w, h))
    folder = output/entry['style']
    folder.mkdir(parents=True, exist_ok=True)
    original.topil().convert('RGB').save(folder/'image.png')
    seen = set()
    for layer in psd.descendants():
        if not layer.vector_mask or layer.vector_mask.disabled:
            continue
        mask = (np.squeeze(draw_vector_mask(layer, viewport=(0, 0, w, h))) > .5).astype(np.uint8)
        key = hashlib.sha256(mask.tobytes()).digest()
        if key in seen or np.count_nonzero(mask) < 100:
            continue
        seen.add(key)
        distance = cv2.distanceTransform(mask, cv2.DIST_L2, 5)
        y, x = np.unravel_index(distance.argmax(), distance.shape)
        filename = folder/f'mask-{len(seen):03d}.png'
        from PIL import Image
        Image.fromarray(mask*255).save(filename)
        cases.append({'id': len(cases), 'style': entry['style'], 'part': layer.name, 'image': str((folder/'image.png').resolve()), 'point': [int(x), int(y)], 'target': str(filename.resolve())})
(output/'cases.json').write_text(json.dumps({'note': 'PSD annotations generate plausible interior clicks and score outputs only. Browser segmentation receives RGB and click only. Style3 is development data; styles4/5 are additional un-tuned checks. PSD layer semantics are not individually confirmed.', 'cases': cases}, ensure_ascii=False, indent=2), encoding='utf-8')
print(f'Prepared {len(cases)} scoring cases; no runtime/user sample data modified.')
