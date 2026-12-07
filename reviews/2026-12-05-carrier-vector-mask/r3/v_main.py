"""Round-3 independent verification. Nothing here trusts proposer claims."""
import io, sys
import numpy as np
from PIL import Image
from psd_tools import PSDImage
from psd_tools.constants import Resource
from psd_tools.psd.image_resources import ImageResource
from psd_tools.psd.vector import Path as PsdPath, PathFillRule, InitialFillRule
from pathlib import Path
from tempfile import TemporaryDirectory
sys.path.insert(0, '.')
from app.psd_export import annotate_psd, read_piece_paths, PATH_SLOTS, _set_vector_mask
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
    a = np.asarray(read[0], float)[:, :2]
    b = np.asarray(expected, float)[:, :2]
    if a.shape != b.shape:
        return 9999.
    return float(np.linalg.norm(a - b, axis=1).max())


def hdr(t):
    print('\n=== %s ===' % t)


# ---------------------------------------------------------------- CVM-003/013
hdr('CVM-003 / CVM-013 : 19 pieces, one source layer, full geometry')
pieces = [{'name': 'p%02d' % i, 'sourceLayerIndex': 0,
           'paths': [[[20 + i, 20], [60 + i, 20], [60 + i, 60], [20 + i, 60]]]} for i in range(19)]
o = PSDImage.open(io.BytesIO(export(src(), pieces, (200, 120), [0])))
print('export OK slots_used=%d' % len(slots(o)))
print('carriers=%d' % len([l for l in o.descendants() if l.name.endswith(' · 路径')]))
bad = []
for pc in pieces:
    r = read_piece_paths(o, pc['name'], source_layer_index=0)
    e = err(r, pc['paths'][0]) if r else 9999.
    if len(r) != 1 or e > 1.0:
        bad.append((pc['name'], len(r), e, r[0][0][:2] if r else None))
    print('  %s len=%d maxerr=%.4f first=%s' % (pc['name'], len(r), e, [round(v, 3) for v in r[0][0][:2]] if r else None))
print('ALL_19_GEOMETRICALLY_CORRECT = %s' % (not bad))
if bad:
    print('MISMATCHES:', bad)
# also index=None
bad2 = [pc['name'] for pc in pieces
        if err(read_piece_paths(o, pc['name']), pc['paths'][0]) > 1.0]
print('index=None all correct = %s %s' % (not bad2, bad2))

# ------------------------------------------------------------------- CVM-014
hdr('CVM-014 : name right / index wrong')
data = src(layers=(('L0', (60, 60), 10, 10), ('L1', (60, 60), 100, 10)))
o = PSDImage.open(io.BytesIO(export(data, [
    {'name': 'p0', 'sourceLayerIndex': 0, 'paths': [[[10, 10], [40, 10], [40, 40], [10, 40]]]},
    {'name': 'p1', 'sourceLayerIndex': 1, 'paths': [[[100, 10], [130, 10], [130, 40], [100, 40]]]}],
    (200, 120), [0, 1])))
for name, idx, exp in [('p0', 0, [10, 10]), ('p1', 1, [100, 10]),
                       ('p0', 1, [10, 10]), ('p1', 0, [100, 10]),
                       ('p0', None, [10, 10]), ('p1', None, [100, 10]),
                       ('p0', 9, [10, 10]), ('p1', 9, [100, 10])]:
    r = read_piece_paths(o, name, source_layer_index=idx)
    got = [round(v, 3) for v in r[0][0][:2]] if r else None
    print('  %s idx=%-4s -> %-22s expect %-10s %s' % (name, idx, got, exp,
          'OK' if r and abs(got[0] - exp[0]) <= 1 and abs(got[1] - exp[1]) <= 1 else 'FAIL'))

# ------------------------------------------------------------------- CVM-002
hdr('CVM-002 regression : two same-named source layers, read back by index')
data = src(layers=(('panel', (60, 60), 10, 10), ('panel', (60, 60), 100, 10)))
o = PSDImage.open(io.BytesIO(export(data, [
    {'name': 'panel', 'sourceLayerIndex': 0, 'paths': [[[10, 10], [40, 10], [40, 40], [10, 40]]]},
    {'name': 'panel', 'sourceLayerIndex': 1, 'paths': [[[100, 10], [130, 10], [130, 40], [100, 40]]]}],
    (200, 120), [0, 1])))
for idx, exp in [(0, [10, 10]), (1, [100, 10]), (None, None)]:
    r = read_piece_paths(o, 'panel', source_layer_index=idx)
    print('  panel idx=%s -> %s expect %s' % (idx, [round(v, 3) for v in r[0][0][:2]] if r else None, exp))

# --------------------------------------------------- DH1036 five pieces
hdr('DH1036 : five pieces from one layer')
names = ['body-1', 'body-2', 'strip-1', 'strip-2', 'strip-3']
pcs = [{'name': n, 'sourceLayerIndex': 0,
        'paths': [[[20 + i * 5, 20], [60 + i * 5, 20], [60 + i * 5, 60], [20 + i * 5, 60]]]}
       for i, n in enumerate(names)]
o = PSDImage.open(io.BytesIO(export(src(), pcs, (200, 120), [0])))
for pc in pcs:
    r = read_piece_paths(o, pc['name'], source_layer_index=0)
    print('  %-8s len=%d maxerr=%.4f' % (pc['name'], len(r), err(r, pc['paths'][0]) if r else 9999.))

# --------------------------------------------------------------- legacy mask
hdr('legacy : vector mask only, no document-level resource')
data = src()
with TemporaryDirectory() as td:
    p = Path(td) / 's.psd'; p.write_bytes(data)
    psd = PSDImage.open(p)
    layer = list(psd.descendants())[0]
    from psd_tools.psd.vector import ClosedPath, ClosedKnotUnlinked
    _set_vector_mask(layer, [ClosedPath(items=[
        ClosedKnotUnlinked(preceding=(y / 120, x / 200), anchor=(y / 120, x / 200),
                           leaving=(y / 120, x / 200))
        for x, y in [(20, 20), (60, 20), (60, 60), (20, 60)]], operation=0, index=0)])
    lp = Path(td) / 'legacy.psd'; psd.save(lp)
    o = PSDImage.open(lp)
print('  slots=%d' % len(slots(o)))
for idx in (0, None):
    r = read_piece_paths(o, 'panel', source_layer_index=idx)
    print('  legacy idx=%s len=%d n=%d' % (idx, len(r), len(r[0]) if r else 0))

# ---------------------------------------------------------- name not present
hdr('name does not exist')
o = PSDImage.open(io.BytesIO(export(src(), [
    {'name': 'body-1', 'sourceLayerIndex': 0, 'paths': [[[20, 20], [60, 20], [60, 60], [20, 60]]]},
    {'name': 'body-2', 'sourceLayerIndex': 0, 'paths': [[[50, 20], [90, 20], [90, 60], [50, 60]]]}],
    (200, 120), [0])))
print('  missing idx=9  -> %r' % read_piece_paths(o, 'missing', source_layer_index=9))
print('  missing idx=0  -> %r  (CVM-008, 2 index hits)' %
      ([round(v, 3) for v in read_piece_paths(o, 'missing', source_layer_index=0)[0][0][:2]]
       if read_piece_paths(o, 'missing', source_layer_index=0) else []))
print('  missing idx=None -> %r' % read_piece_paths(o, 'missing'))

# ------------------------------------------- slot exhaustion, UNIQUE index hit
hdr('NEW? slot exhausted + name miss + UNIQUE index hit (carrier bypassed)')
# 2 source layers: layer0 -> a0,a1 ; layer1 -> b00..b16 (17 pieces)
# total 19 pieces -> 18 slots; the 19th written (a1) gets no slot.
data = src(layers=(('L0', (60, 60), 10, 10), ('L1', (160, 80), 10, 10)))
pcs = [{'name': 'a0', 'sourceLayerIndex': 0, 'paths': [[[10, 10], [40, 10], [40, 40], [10, 40]]]},
       {'name': 'a1', 'sourceLayerIndex': 0, 'paths': [[[50, 10], [80, 10], [80, 40], [50, 40]]]}]
pcs += [{'name': 'b%02d' % i, 'sourceLayerIndex': 1,
         'paths': [[[20 + i, 20], [60 + i, 20], [60 + i, 60], [20 + i, 60]]]} for i in range(17)]
o = PSDImage.open(io.BytesIO(export(data, pcs, (200, 120), [0, 1])))
print('  slots=%d pieces=%d' % (len(slots(o)), len(pcs)))
for pc in pcs:
    r = read_piece_paths(o, pc['name'], source_layer_index=pc['sourceLayerIndex'])
    e = err(r, pc['paths'][0]) if r else 9999.
    flag = 'OK' if e <= 1.0 else 'FAIL'
    print('  %-5s len=%d maxerr=%.4f %s' % (pc['name'], len(r), e, flag))
print('  carrier a1 exists: %s' % any(l.name == 'a1 · 路径' for l in o.descendants()))
r = read_piece_paths(o, 'a1', source_layer_index=None)
print('  a1 idx=None maxerr=%.4f (carrier path)' % (err(r, pcs[1]['paths'][0]) if r else 9999.))
