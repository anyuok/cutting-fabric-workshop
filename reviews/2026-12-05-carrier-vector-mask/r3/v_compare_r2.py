"""Compare round-3 read_piece_paths against a faithful round-2 reimplementation.

Round-2 rule (critic-round2.md / critic.json CVM-002 round2 note):
  rank = 0 (name_ok and index_ok) / 1 (index_ok only) / 2 (name_ok only)
  sort by (rank, slot); return candidates[0]; carrier fallback only when
  candidates is empty.
"""
import io, sys
import numpy as np
from PIL import Image
from psd_tools import PSDImage
from psd_tools.constants import Resource
from psd_tools.psd.image_resources import ImageResource
from psd_tools.psd.vector import (Path as PsdPath, PathFillRule, InitialFillRule,
                                  ClosedPath, ClosedKnotUnlinked)
from pathlib import Path
from tempfile import TemporaryDirectory
sys.path.insert(0, '.')
import app.psd_export as PE
from app.psd_export import (annotate_psd, PATH_SLOTS, _parse_path_resource_name,
                            _path_blob_to_paths, _carrier_name, _ascii_slug)

r3_read = PE.read_piece_paths


def r2_read(psd, piece_name, source_layer_index=None, layer=None):
    wanted_slug = _ascii_slug(piece_name) if piece_name is not None else None
    candidates = []
    for key in psd._record.image_resources.keys():
        value = getattr(key, 'value', key)
        if not isinstance(value, int) or value not in PATH_SLOTS:
            continue
        item = psd._record.image_resources[key]
        mapping = _parse_path_resource_name(item.name)
        if mapping is None:
            continue
        slug, index = mapping
        name_ok = wanted_slug is not None and slug == wanted_slug
        index_ok = source_layer_index is not None and index == source_layer_index
        if not (name_ok or index_ok):
            continue
        paths = _path_blob_to_paths(item.data, psd.size)
        if not paths:
            continue
        rank = 0 if (name_ok and index_ok) else (1 if index_ok else 2)
        candidates.append((rank, value, paths))
    if candidates:
        candidates.sort(key=lambda r: (r[0], r[1]))
        return candidates[0][2]
    if layer is None:
        layer = next((l for l in psd.descendants() if l.name == piece_name), None)
    if layer is None or not layer.has_vector_mask():
        carrier = next((l for l in psd.descendants()
                        if l.name == _carrier_name(piece_name) and l.has_vector_mask()), None)
        if carrier is not None:
            layer = carrier
    if layer is None:
        return []
    from app.reference import layer_paths
    return layer_paths(layer, psd.size)


def src(size=(200, 120), layers=(('panel', (160, 80), 10, 10),), mode='RGB'):
    d = PSDImage.new(mode, size)
    for name, box, left, top in layers:
        d.create_pixel_layer(Image.new('RGBA', box, 'white'), name=name, left=left, top=top)
    r = io.BytesIO(); d.save(r)
    return r.getvalue()


def export(data, pieces, work, allowed):
    with TemporaryDirectory() as td:
        p = Path(td) / 's.psd'; p.write_bytes(data)
        return annotate_psd(p, pieces, work, allowed)


def err(read, expected):
    if not read:
        return 9999.
    a = np.asarray(read[0], float)[:, :2]; b = np.asarray(expected, float)[:, :2]
    return float(np.linalg.norm(a - b, axis=1).max()) if a.shape == b.shape else 9999.


CASES = []


def case(label, psd, name, idx, expected):
    CASES.append((label, psd, name, idx, expected))


# --- A: slot boundary inside a 2-piece group (the residual CVM-008/013 hole)
data = src(layers=(('L0', (60, 60), 10, 10), ('L1', (160, 80), 10, 10)))
pcs = [{'name': 'b%02d' % i, 'sourceLayerIndex': 1,
        'paths': [[[20 + i, 20], [60 + i, 20], [60 + i, 60], [20 + i, 60]]]} for i in range(17)]
pcs += [{'name': 'a0', 'sourceLayerIndex': 0, 'paths': [[[10, 10], [40, 10], [40, 40], [10, 40]]]},
        {'name': 'a1', 'sourceLayerIndex': 0, 'paths': [[[50, 10], [80, 10], [80, 40], [50, 40]]]}]
oA = PSDImage.open(io.BytesIO(export(data, pcs, (200, 120), [0, 1])))
case('A exhaust+unique-idx a1', oA, 'a1', 0, pcs[-1]['paths'][0])
case('A exhaust+unique-idx a1', oA, 'a1', None, pcs[-1]['paths'][0])
case('A exhaust+unique-idx a0', oA, 'a0', 0, pcs[-2]['paths'][0])

# --- 19 pieces same layer (CVM-003/013)
pcs19 = [{'name': 'p%02d' % i, 'sourceLayerIndex': 0,
          'paths': [[[20 + i, 20], [60 + i, 20], [60 + i, 60], [20 + i, 60]]]} for i in range(19)]
o19 = PSDImage.open(io.BytesIO(export(src(), pcs19, (200, 120), [0])))
for pc in pcs19:
    case('19pieces', o19, pc['name'], 0, pc['paths'][0])

# --- name right / index wrong (CVM-014)
data = src(layers=(('L0', (60, 60), 10, 10), ('L1', (60, 60), 100, 10)))
o14 = PSDImage.open(io.BytesIO(export(data, [
    {'name': 'p0', 'sourceLayerIndex': 0, 'paths': [[[10, 10], [40, 10], [40, 40], [10, 40]]]},
    {'name': 'p1', 'sourceLayerIndex': 1, 'paths': [[[100, 10], [130, 10], [130, 40], [100, 40]]]}],
    (200, 120), [0, 1])))
case('CVM-014', o14, 'p0', 1, [[10, 10], [40, 10], [40, 40], [10, 40]])
case('CVM-014', o14, 'p1', 0, [[100, 10], [130, 10], [130, 40], [100, 40]])

# --- same name, two layers (CVM-002)
data = src(layers=(('panel', (60, 60), 10, 10), ('panel', (60, 60), 100, 10)))
o02 = PSDImage.open(io.BytesIO(export(data, [
    {'name': 'panel', 'sourceLayerIndex': 0, 'paths': [[[10, 10], [40, 10], [40, 40], [10, 40]]]},
    {'name': 'panel', 'sourceLayerIndex': 1, 'paths': [[[100, 10], [130, 10], [130, 40], [100, 40]]]}],
    (200, 120), [0, 1])))
case('CVM-002', o02, 'panel', 1, [[100, 10], [130, 10], [130, 40], [100, 40]])
case('CVM-002', o02, 'panel', 0, [[10, 10], [40, 10], [40, 40], [10, 40]])
case('CVM-002 idx-miss', o02, 'panel', 5, None)

# --- bogus name
oB = PSDImage.open(io.BytesIO(export(src(), [
    {'name': 'body-1', 'sourceLayerIndex': 0, 'paths': [[[20, 20], [60, 20], [60, 60], [20, 60]]]}],
    (200, 120), [0])))
case('CVM-008 unique-idx', oB, 'NO-SUCH-PIECE', 0, None)
oB2 = PSDImage.open(io.BytesIO(export(src(), [
    {'name': 'body-1', 'sourceLayerIndex': 0, 'paths': [[[20, 20], [60, 20], [60, 60], [20, 60]]]},
    {'name': 'body-2', 'sourceLayerIndex': 0, 'paths': [[[50, 20], [90, 20], [90, 60], [50, 60]]]}],
    (200, 120), [0])))
case('CVM-008 two-idx', oB2, 'NO-SUCH-PIECE', 0, None)
case('name-missing idx=9', oB2, 'missing', 9, None)

# --- piece_name=None
oN = PSDImage.open(io.BytesIO(export(src(), [
    {'name': 'x0', 'sourceLayerIndex': 0, 'paths': [[[20, 20], [60, 20], [60, 60], [20, 60]]]},
    {'name': 'x1', 'sourceLayerIndex': 0, 'paths': [[[70, 20], [110, 20], [110, 60], [70, 60]]]}],
    (200, 120), [0])))
case('piece_name=None idx=0', oN, None, 0, None)
case('piece_name=None idx=None', oN, None, None, None)

# --- legacy vector mask only
with TemporaryDirectory() as td:
    p = Path(td) / 's.psd'; p.write_bytes(src())
    psd = PSDImage.open(p)
    layer = list(psd.descendants())[0]
    PE._set_vector_mask(layer, [ClosedPath(items=[
        ClosedKnotUnlinked(preceding=(y / 120, x / 200), anchor=(y / 120, x / 200),
                           leaving=(y / 120, x / 200))
        for x, y in [(20, 20), (60, 20), (60, 60), (20, 60)]], operation=0, index=0)])
    lp = Path(td) / 'legacy.psd'; psd.save(lp)
    oL = PSDImage.open(lp)
case('legacy mask', oL, 'panel', 0, [[20, 20], [60, 20], [60, 60], [20, 60]])
case('legacy mask', oL, 'panel', None, [[20, 20], [60, 20], [60, 60], [20, 60]])

# --- carriers only (all slots foreign)
w, h = 200, 120
knots = [ClosedKnotUnlinked(preceding=(y / h, x / w), anchor=(y / h, x / w), leaving=(y / h, x / w))
         for x, y in [(1, 1), (2, 1), (2, 2)]]
blob = PsdPath(items=[PathFillRule(), InitialFillRule(0),
                      ClosedPath(items=knots, operation=0, index=0)]).tobytes(padding=1)
pcsD = [{'name': 'q%02d' % i, 'sourceLayerIndex': 0,
         'paths': [[[20 + i, 20], [60 + i, 20], [60 + i, 60], [20 + i, 60]]]} for i in range(5)]
with TemporaryDirectory() as td:
    p = Path(td) / 's.psd'; p.write_bytes(src())
    occ = PSDImage.open(p)
    for s in PATH_SLOTS:
        occ._record.image_resources[s] = ImageResource(key=Resource(s), name='Existing', data=blob)
    fp = Path(td) / 'full.psd'; occ.save(fp)
    oD = PSDImage.open(io.BytesIO(annotate_psd(fp, pcsD, (w, h), [0])))
for pc in pcsD:
    case('carriers-only', oD, pc['name'], 0, pc['paths'][0])

print('%-26s %-6s %-9s %-9s %s' % ('case', 'idx', 'r2_err', 'r3_err', 'verdict'))
print('-' * 78)
worse = []
for label, psd, name, idx, expected in CASES:
    r2 = r2_read(psd, name, source_layer_index=idx)
    r3 = r3_read(psd, name, source_layer_index=idx)
    if expected is None:
        e2 = -1. if r2 else 0.
        e3 = -1. if r3 else 0.
        v2 = 'nonempty' if r2 else 'empty'
        v3 = 'nonempty' if r3 else 'empty'
        verdict = 'same' if v2 == v3 else ('R3-SAFER' if v3 == 'empty' else 'R3-WORSE')
    else:
        e2 = err(r2, expected); e3 = err(r3, expected)
        v2 = '%.3f' % e2; v3 = '%.3f' % e3
        ok2 = e2 <= 1.0; ok3 = e3 <= 1.0
        verdict = 'same' if ok2 == ok3 else ('R3-BETTER' if ok3 else 'R3-WORSE')
    if 'WORSE' in verdict:
        worse.append((label, idx, v2, v3))
    print('%-26s %-6s %-9s %-9s %s' % (label, idx, v2, v3, verdict))
print('\nR3 WORSE THAN R2: %r' % worse)
