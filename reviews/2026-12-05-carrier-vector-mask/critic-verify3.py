"""Critic verification harness, batch 3."""
import io, os, sys, time, tracemalloc, gc, struct
import numpy as np
from PIL import Image
from psd_tools import PSDImage
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'src', 'plugin-service')))
from app.psd_export import annotate_psd, read_piece_paths, PATH_SLOTS

out = open(os.path.join(os.path.dirname(__file__), 'batch3.txt'), 'w', encoding='utf-8')


def p(*a):
    print(*a, file=out, flush=True)


def src_bytes(size=(200, 120), box=(160, 80), left=10, top=10, name='panel', mode='RGB'):
    d = PSDImage.new(mode, size)
    d.create_pixel_layer(Image.new('RGBA', box, 'white'), name=name, left=left, top=top)
    raw = io.BytesIO(); d.save(raw)
    return raw.getvalue()


def run(tag, fn):
    try:
        p('[%s] %s' % (tag, fn()))
    except Exception as e:
        p('[%s] EXC %s: %s' % (tag, type(e).__name__, e))


# ---------- V1c: raw stored alpha bytes of the RGB carrier ----------
def v1c():
    from psd_tools.constants import ChannelID
    data = src_bytes()
    with TemporaryDirectory() as td:
        q = Path(td) / 's.psd'; q.write_bytes(data)
        ob = annotate_psd(q, [{'name': 'panel', 'sourceLayerIndex': 0,
                               'paths': [[[20, 20], [60, 20], [60, 60], [20, 60]]]}], (200, 120), [0])
    o = PSDImage.open(io.BytesIO(ob))
    carrier = next(l for l in o.descendants() if l.name.endswith(' \u00b7 \u8def\u5f84'))
    ids = [int(c.id) for c in carrier._record.channel_info]
    ai = ids.index(-1)
    raw = carrier._channels[ai].get_data(o._record.header)
    return dict(channel_ids=ids, alpha_bytes=len(raw), alpha_max=max(raw),
                alpha_all_zero=set(raw) == {0},
                opacity=carrier.opacity, visible=carrier.visible, blend=str(carrier.blend_mode),
                fill_opacity=carrier._record.flags.__dict__ if hasattr(carrier._record.flags, '__dict__') else None)


# ---------- V17: duplicate source-layer names, index supplied ----------
def v17():
    d = PSDImage.new('RGB', (200, 120))
    d.create_pixel_layer(Image.new('RGBA', (60, 60), 'white'), name='panel', left=10, top=10)
    d.create_pixel_layer(Image.new('RGBA', (60, 60), 'white'), name='panel', left=100, top=10)
    raw = io.BytesIO(); d.save(raw); data = raw.getvalue()
    pieces = [
        {'name': 'panel', 'sourceLayerIndex': 0, 'paths': [[[10, 10], [40, 10], [40, 40], [10, 40]]]},
        {'name': 'panel', 'sourceLayerIndex': 1, 'paths': [[[100, 10], [130, 10], [130, 40], [100, 40]]]},
    ]
    with TemporaryDirectory() as td:
        q = Path(td) / 's.psd'; q.write_bytes(data)
        ob = annotate_psd(q, pieces, (200, 120), [0, 1])
    o = PSDImage.open(io.BytesIO(ob))
    r0 = read_piece_paths(o, 'panel', source_layer_index=0)
    r1 = read_piece_paths(o, 'panel', source_layer_index=1)
    return dict(layer0_first_anchor=r0[0][0][:2], layer0_expected=[10, 10],
                layer1_first_anchor=r1[0][0][:2], layer1_expected=[100, 10],
                layer1_correct=abs(r1[0][0][0] - 100) < 1.5)


# ---------- V18: memory baseline isolation ----------
def v18():
    W, H = 12598, 7049
    from app.psd_import import open_psd
    with TemporaryDirectory() as td:
        d = PSDImage.new('RGB', (W, H))
        d.create_pixel_layer(Image.new('RGBA', (2000, 2000), 'white'), name='panel', left=10, top=10)
        raw = io.BytesIO(); d.save(raw); data = raw.getvalue()
        q = Path(td) / 's.psd'; q.write_bytes(data)
        # baseline: open + save, no carriers
        gc.collect(); tracemalloc.start()
        psd = open_psd(q)
        b = io.BytesIO(); psd._updated = False; psd.save(b)
        cur, peak = tracemalloc.get_traced_memory(); tracemalloc.stop()
        base = dict(baseline_peak_mb=round(peak / 1e6), baseline_out_mb=round(len(b.getvalue()) / 1e6, 1))
        del psd, b; gc.collect()
        # carrier only
        from app.psd_export import _add_path_carrier, _paths_to_curves
        gc.collect(); tracemalloc.start()
        psd = open_psd(q)
        curves = _paths_to_curves([[[20, 20], [600, 20], [600, 600], [20, 600]]], W, H)
        _add_path_carrier(psd, curves, 'c', W, H)
        cur2, peak2 = tracemalloc.get_traced_memory(); tracemalloc.stop()
        base['one_carrier_peak_mb'] = round(peak2 / 1e6)
        base['one_carrier_retained_mb'] = round(cur2 / 1e6)
        # raw numpy cost of the blank array alone
        gc.collect(); tracemalloc.start()
        z = np.zeros((H, W, 4), np.uint8)
        f = z.astype(np.float32) / 255.0
        c3, pk3 = tracemalloc.get_traced_memory(); tracemalloc.stop()
        base['zeros_plus_float32_peak_mb'] = round(pk3 / 1e6)
        return base


# ---------- V19: document-level path blob structure vs Adobe spec ----------
def v19():
    from psd_tools.constants import Resource
    from psd_tools.psd.image_resources import ImageResource
    from psd_tools.psd.vector import (Path as PsdPath, PathFillRule, InitialFillRule,
                                      ClosedPath, ClosedKnotUnlinked)
    w, h = 200, 120
    knots = [ClosedKnotUnlinked(preceding=(y / h, x / w), anchor=(y / h, x / w), leaving=(y / h, x / w))
             for x, y in [(20, 20), (60, 20), (60, 60), (20, 60)]]
    blob = PsdPath(items=[PathFillRule(), InitialFillRule(0),
                          ClosedPath(items=knots, operation=0, index=0)]).tobytes(padding=1)
    recs = []
    for i in range(0, len(blob), 26):
        sel = struct.unpack('>H', blob[i:i + 2])[0]
        recs.append(sel)
    return dict(blob_len=len(blob), multiple_of_26=len(blob) % 26 == 0,
                record_selectors=recs,
                spec='selectors: 0=closed len,1=closed knot linked,2=closed knot unlinked,'
                     '3=open len,4/5=open knots,6=fill rule,7=clipboard,8=initial fill')


# ---------- V20: does Path.frombytes expose is_closed on all subpaths ----------
def v20():
    from psd_tools.psd.vector import (Path as PsdPath, PathFillRule, InitialFillRule,
                                      ClosedPath, ClosedKnotUnlinked)
    w, h = 200, 120
    knots = [ClosedKnotUnlinked(preceding=(y / h, x / w), anchor=(y / h, x / w), leaving=(y / h, x / w))
             for x, y in [(20, 20), (60, 20), (60, 60), (20, 60)]]
    blob = PsdPath(items=[PathFillRule(), InitialFillRule(0),
                          ClosedPath(items=knots, operation=0, index=0)]).tobytes(padding=1)
    parsed = PsdPath.frombytes(blob)
    return dict(types=[type(x).__name__ for x in parsed],
                has_is_closed=[hasattr(x, 'is_closed') for x in parsed])


# ---------- V21: carrier name collision ----------
def v21():
    nm = 'panel \u00b7 \u8def\u5f84'
    data = src_bytes(name=nm)
    with TemporaryDirectory() as td:
        q = Path(td) / 's.psd'; q.write_bytes(data)
        ob = annotate_psd(q, [{'name': nm, 'sourceLayerIndex': 0,
                               'paths': [[[20, 20], [60, 20], [60, 60], [20, 60]]]}], (200, 120), [0])
    o = PSDImage.open(io.BytesIO(ob))
    names = [l.name for l in o.descendants()]
    return dict(names=names,
                suffix_matches=sum(1 for n in names if n.endswith(' \u00b7 \u8def\u5f84')),
                carriers=[l.name for l in o.descendants() if l.has_vector_mask()])


# ---------- V22: how many carriers/layers does the merged branch add to a group ----------
def v22():
    data = src_bytes()
    pieces = [{'name': 'p%d' % i, 'sourceLayerIndex': 0,
               'paths': [[[20 + i, 20], [60 + i, 20], [60 + i, 60], [20 + i, 60]]]} for i in range(3)]
    with TemporaryDirectory() as td:
        q = Path(td) / 's.psd'; q.write_bytes(data)
        ob = annotate_psd(q, pieces, (200, 120), [0])
    o = PSDImage.open(io.BytesIO(ob))
    return dict(tree=[(l.name, type(l).__name__, l.parent.name if l.parent else None) for l in o.descendants()],
                top_level=[l.name for l in o])


# ---------- V23: two source layers each with multiple pieces ----------
def v23():
    d = PSDImage.new('RGB', (200, 120))
    d.create_pixel_layer(Image.new('RGBA', (60, 60), 'white'), name='a', left=10, top=10)
    d.create_pixel_layer(Image.new('RGBA', (60, 60), 'white'), name='b', left=100, top=10)
    raw = io.BytesIO(); d.save(raw); data = raw.getvalue()
    pieces = [
        {'name': 'a1', 'sourceLayerIndex': 0, 'paths': [[[10, 10], [40, 10], [40, 40], [10, 40]]]},
        {'name': 'a2', 'sourceLayerIndex': 0, 'paths': [[[15, 15], [45, 15], [45, 45], [15, 45]]]},
        {'name': 'b1', 'sourceLayerIndex': 1, 'paths': [[[100, 10], [130, 10], [130, 40], [100, 40]]]},
        {'name': 'b2', 'sourceLayerIndex': 1, 'paths': [[[105, 15], [135, 15], [135, 45], [105, 45]]]},
    ]
    with TemporaryDirectory() as td:
        q = Path(td) / 's.psd'; q.write_bytes(data)
        ob = annotate_psd(q, pieces, (200, 120), [0, 1])
    o = PSDImage.open(io.BytesIO(ob))
    groups = [l.name for l in o.descendants() if type(l).__name__ == 'Group']
    return dict(groups=groups, group_count=len(groups),
                readback={n: len(read_piece_paths(o, n, source_layer_index=i))
                          for n, i in [('a1', 0), ('a2', 0), ('b1', 1), ('b2', 1)]})


for tag, fn in [('V1c-alpha', v1c), ('V17-dupnames', v17), ('V18-mem', v18),
                ('V19-blob', v19), ('V20-isclosed', v20), ('V21-collide', v21),
                ('V22-tree', v22), ('V23-twogroups', v23)]:
    run(tag, fn)
out.close()
