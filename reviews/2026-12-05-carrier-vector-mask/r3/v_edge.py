"""Round-3 edge scenarios: new read-rule defects + regressions."""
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
from app.psd_export import (annotate_psd, read_piece_paths, PATH_SLOTS,
                            _set_vector_mask, _ascii_slug)
from app.reference import layer_paths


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


def slots(psd):
    out = []
    for k in psd._record.image_resources.keys():
        v = getattr(k, 'value', k)
        if isinstance(v, int) and v in PATH_SLOTS:
            out.append((v, psd._record.image_resources[k].name))
    return sorted(out)


def err(read, expected):
    if not read:
        return 9999.
    a = np.asarray(read[0], float)[:, :2]; b = np.asarray(expected, float)[:, :2]
    return float(np.linalg.norm(a - b, axis=1).max()) if a.shape == b.shape else 9999.


def hdr(t):
    print('\n=== %s ===' % t)


# ---- A: exhaustion landing mid-group -> unique index hit -> carrier bypassed
hdr('A: slot boundary inside a 2-piece group (unique index hit, carrier bypassed)')
data = src(layers=(('L0', (60, 60), 10, 10), ('L1', (160, 80), 10, 10)))
pcs = [{'name': 'b%02d' % i, 'sourceLayerIndex': 1,
        'paths': [[[20 + i, 20], [60 + i, 20], [60 + i, 60], [20 + i, 60]]]} for i in range(17)]
pcs += [{'name': 'a0', 'sourceLayerIndex': 0, 'paths': [[[10, 10], [40, 10], [40, 40], [10, 40]]]},
        {'name': 'a1', 'sourceLayerIndex': 0, 'paths': [[[50, 10], [80, 10], [80, 40], [50, 40]]]}]
o = PSDImage.open(io.BytesIO(export(data, pcs, (200, 120), [0, 1])))
print('  slots=%d pieces=%d' % (len(slots(o)), len(pcs)))
print('  layer-0 resources: %r' % [n for v, n in slots(o) if '| layer 0' in n])
print('  carrier a1 · 路径 exists: %s' % any(l.name == 'a1 · 路径' for l in o.descendants()))
for pc in pcs:
    r = read_piece_paths(o, pc['name'], source_layer_index=pc['sourceLayerIndex'])
    e = err(r, pc['paths'][0])
    if e > 1.0:
        print('  FAIL %-4s len=%d maxerr=%.4f first=%s expect=%s'
              % (pc['name'], len(r), e, [round(v, 3) for v in r[0][0][:2]], pc['paths'][0][0]))
print('  a1 idx=None maxerr=%.4f' % err(read_piece_paths(o, 'a1'), pcs[-1]['paths'][0]))
print('  a1 idx=0    maxerr=%.4f' % err(read_piece_paths(o, 'a1', source_layer_index=0), pcs[-1]['paths'][0]))

# ---- B: CVM-008 unique index hit still returns another piece (no exhaustion)
hdr('B: CVM-008 residual, unique index hit')
o = PSDImage.open(io.BytesIO(export(src(), [
    {'name': 'body-1', 'sourceLayerIndex': 0, 'paths': [[[20, 20], [60, 20], [60, 60], [20, 60]]]}],
    (200, 120), [0])))
r = read_piece_paths(o, 'NO-SUCH-PIECE', source_layer_index=0)
print('  NO-SUCH-PIECE idx=0 -> len=%d first=%s (body-1 is [20,20])'
      % (len(r), [round(v, 3) for v in r[0][0][:2]] if r else None))

# ---- C: piece_name=None
hdr('C: piece_name=None')
o = PSDImage.open(io.BytesIO(export(src(), [
    {'name': 'x0', 'sourceLayerIndex': 0, 'paths': [[[20, 20], [60, 20], [60, 60], [20, 60]]]},
    {'name': 'x1', 'sourceLayerIndex': 0, 'paths': [[[70, 20], [110, 20], [110, 60], [70, 60]]]}],
    (200, 120), [0])))
for idx in (0, None):
    r = read_piece_paths(o, None, source_layer_index=idx)
    print('  None idx=%s -> len=%d %s' % (idx, len(r),
          [round(v, 3) for v in r[0][0][:2]] if r else ''))
print('  layers named: %r' % [l.name for l in o.descendants()])

# ---- D: only carriers, zero document-level resources (all slots pre-occupied)
hdr('D: all 18 slots pre-occupied by foreign resources -> carriers only')
data = src()
w, h = 200, 120
knots = [ClosedKnotUnlinked(preceding=(y / h, x / w), anchor=(y / h, x / w), leaving=(y / h, x / w))
         for x, y in [(1, 1), (2, 1), (2, 2)]]
blob = PsdPath(items=[PathFillRule(), InitialFillRule(0),
                      ClosedPath(items=knots, operation=0, index=0)]).tobytes(padding=1)
pcs = [{'name': 'q%02d' % i, 'sourceLayerIndex': 0,
        'paths': [[[20 + i, 20], [60 + i, 20], [60 + i, 60], [20 + i, 60]]]} for i in range(5)]
with TemporaryDirectory() as td:
    p = Path(td) / 's.psd'; p.write_bytes(data)
    occ = PSDImage.open(p)
    for s in PATH_SLOTS:
        occ._record.image_resources[s] = ImageResource(key=Resource(s), name='Existing', data=blob)
    fp = Path(td) / 'full.psd'; occ.save(fp)
    out = annotate_psd(fp, pcs, (w, h), [0])
o = PSDImage.open(io.BytesIO(out))
print('  slots=%d carriers=%d' % (len(slots(o)), len([l for l in o.descendants() if l.name.endswith(' · 路径')])))
for pc in pcs:
    r = read_piece_paths(o, pc['name'], source_layer_index=0)
    print('  %s len=%d maxerr=%.4f' % (pc['name'], len(r), err(r, pc['paths'][0])))

# ---- E: carrier name collides with a source layer name
hdr('E: source layer literally named "<piece> · 路径"')
data = src(layers=(('p · 路径', (160, 80), 10, 10),))
pcs = [{'name': 'p', 'sourceLayerIndex': 0, 'paths': [[[20, 20], [60, 20], [60, 60], [20, 60]]]},
       {'name': 'q', 'sourceLayerIndex': 0, 'paths': [[[70, 20], [110, 20], [110, 60], [70, 60]]]}]
o = PSDImage.open(io.BytesIO(export(data, pcs, (200, 120), [0])))
print('  layer names=%r' % [l.name for l in o.descendants()])
for pc in pcs:
    r = read_piece_paths(o, pc['name'], source_layer_index=0)
    print('  %s len=%d maxerr=%.4f' % (pc['name'], len(r), err(r, pc['paths'][0])))

# ---- F: name exists but index differs AND no name-matched resource at all
hdr('F: name matches nothing, index hits many -> fallback')
o = PSDImage.open(io.BytesIO(export(src(), [
    {'name': 'y%d' % i, 'sourceLayerIndex': 0,
     'paths': [[[20 + i * 3, 20], [60 + i * 3, 20], [60 + i * 3, 60], [20 + i * 3, 60]]]} for i in range(4)],
    (200, 120), [0])))
print('  bogus idx=0 -> %r' % read_piece_paths(o, 'bogus', source_layer_index=0))
print('  bogus idx=1 -> %r' % read_piece_paths(o, 'bogus', source_layer_index=1))
print('  bogus idx=None -> %r' % read_piece_paths(o, 'bogus'))

# ---- G: multiple same-named pieces across DIFFERENT layers, index misses both
hdr('G: same name on 2 layers, index matches neither')
data = src(layers=(('L0', (60, 60), 10, 10), ('L1', (60, 60), 100, 10)))
o = PSDImage.open(io.BytesIO(export(data, [
    {'name': 'dup', 'sourceLayerIndex': 0, 'paths': [[[10, 10], [40, 10], [40, 40], [10, 40]]]},
    {'name': 'dup', 'sourceLayerIndex': 1, 'paths': [[[100, 10], [130, 10], [130, 40], [100, 40]]]}],
    (200, 120), [0, 1])))
for idx in (0, 1, 5, None):
    r = read_piece_paths(o, 'dup', source_layer_index=idx)
    print('  dup idx=%-4s -> %s' % (idx, [round(v, 3) for v in r[0][0][:2]] if r else None))

# ---- H: duplicate names on the SAME layer (CVM-009)
hdr('H: CVM-009 duplicate names, same layer')
o = PSDImage.open(io.BytesIO(export(src(), [
    {'name': 'same', 'sourceLayerIndex': 0, 'paths': [[[20, 20], [50, 20], [50, 60], [20, 60]]]},
    {'name': 'same', 'sourceLayerIndex': 0, 'paths': [[[50, 20], [80, 20], [80, 60], [50, 60]]]}],
    (200, 120), [0])))
r = read_piece_paths(o, 'same', source_layer_index=0)
print('  carriers=%r' % [l.name for l in o.descendants() if l.has_vector_mask()])
print('  readback len=%d first=%s (2nd piece expects [50,20])'
      % (len(r), [round(v, 3) for v in r[0][0][:2]] if r else None))

# ---- I: non-parseable resource names ignored
hdr('I: foreign resource naming ignored')
with TemporaryDirectory() as td:
    p = Path(td) / 's.psd'; p.write_bytes(src())
    occ = PSDImage.open(p)
    occ._record.image_resources[2000] = ImageResource(
        key=Resource(2000), name='Existing', data=blob)
    fp = Path(td) / 'f.psd'; occ.save(fp)
    o = PSDImage.open(io.BytesIO(annotate_psd(fp, [
        {'name': 'z', 'sourceLayerIndex': 0, 'paths': [[[20, 20], [60, 20], [60, 60], [20, 60]]]}],
        (200, 120), [0])))
r = read_piece_paths(o, 'z', source_layer_index=0)
print('  z readback len=%d maxerr=%.4f' % (len(r), err(r, [[20, 20], [60, 20], [60, 60], [20, 60]])))
print('  slots=%r' % [(v, n) for v, n in slots(o)])
