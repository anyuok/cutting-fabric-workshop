"""Critic verification harness, batch 2."""
import io, os, sys, time, tracemalloc, gc
import numpy as np
from PIL import Image
from psd_tools import PSDImage
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'src', 'plugin-service')))
from app.psd_export import annotate_psd, read_piece_paths, PATH_SLOTS

sys.stdout.reconfigure(encoding='utf-8')


def src_bytes(size=(200, 120), box=(160, 80), left=10, top=10, name='panel', mode='RGB'):
    d = PSDImage.new(mode, size)
    d.create_pixel_layer(Image.new('RGBA', box, 'white'), name=name, left=left, top=top)
    raw = io.BytesIO(); d.save(raw)
    return raw.getvalue()


def run(tag, fn):
    try:
        print('[%s] %s' % (tag, fn()))
    except Exception as e:
        print('[%s] EXC %s: %s' % (tag, type(e).__name__, e))


# ---------- V1b: RGB carrier alpha really 0 in the stored file ----------
def v1b():
    data = src_bytes()
    piece = {'name': 'panel', 'sourceLayerIndex': 0,
             'paths': [[[20, 20], [60, 20], [60, 60], [20, 60]]]}
    with TemporaryDirectory() as td:
        p = Path(td) / 's.psd'; p.write_bytes(data)
        ob = annotate_psd(p, [piece], (200, 120), [0])
    out = PSDImage.open(io.BytesIO(ob))
    carrier = next(l for l in out.descendants() if l.name.endswith(' \u00b7 \u8def\u5f84'))
    arr = carrier.numpy()
    # read the raw stored channel bytes for the transparency channel
    from psd_tools.constants import ChannelID
    info = list(carrier._record.channel_info)
    ids = [c.id for c in info]
    alpha_idx = ids.index(ChannelID.TRANSPARENCY_MASK) if ChannelID.TRANSPARENCY_MASK in ids else -1
    raw = carrier._channels[alpha_idx].get_data(carrier._record.header) if alpha_idx >= 0 else b''
    return dict(channel_ids=[int(i) for i in ids], alpha_index=alpha_idx,
                alpha_raw_len=len(raw), alpha_raw_max=max(raw) if raw else None,
                numpy_shape=arr.shape, numpy_max=float(arr.max()),
                opacity=carrier.opacity, visible=carrier.visible,
                blend=str(carrier.blend_mode))


# ---------- V2b: CMYK detail ----------
def v2b():
    data = src_bytes(mode='CMYK')
    piece = {'name': 'panel', 'sourceLayerIndex': 0,
             'paths': [[[20, 20], [60, 20], [60, 60], [20, 60]]]}
    with TemporaryDirectory() as td:
        p = Path(td) / 's.psd'; p.write_bytes(data)
        ob = annotate_psd(p, [piece], (200, 120), [0])
    before = PSDImage.open(io.BytesIO(data))
    out = PSDImage.open(io.BytesIO(ob))
    carrier = next(l for l in out.descendants() if l.name.endswith(' \u00b7 \u8def\u5f84'))
    b = np.array(before.composite(force=True))
    a = np.array(out.composite(force=True))
    diff = (b != a).any(axis=-1)
    ys, xs = np.nonzero(diff)
    return dict(color_mode=int(out.color_mode),
                carrier_channel_ids=[int(c.id) for c in carrier._record.channel_info],
                changed_pixels=int(diff.sum()),
                changed_bbox=(int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())) if diff.any() else None,
                sample_before=b[40][40].tolist(), sample_after=a[40][40].tolist(),
                source_layer_bbox=next(l for l in before.descendants()).bbox)


# ---------- V10: does composite(force=True) paint the carrier's vector mask? ----------
def v10():
    data = src_bytes()
    piece = {'name': 'panel', 'sourceLayerIndex': 0,
             'paths': [[[20, 20], [60, 20], [60, 60], [20, 60]]]}
    with TemporaryDirectory() as td:
        p = Path(td) / 's.psd'; p.write_bytes(data)
        ob = annotate_psd(p, [piece], (200, 120), [0])
    before = PSDImage.open(io.BytesIO(data))
    out = PSDImage.open(io.BytesIO(ob))
    b = np.array(before.composite(force=True))
    a = np.array(out.composite(force=True))
    diff = (b != a).any(axis=-1)
    # also with the layer hidden, i.e. refresh_preview_tiled path
    out2 = PSDImage.open(io.BytesIO(ob))
    for l in out2.descendants():
        if l.name == 'panel':
            l.visible = False
    b2 = np.array(before.composite(force=True, layer_filter=lambda l: l.name != 'panel'))
    a2 = np.array(out2.composite(force=True))
    d2 = (b2 != a2).any(axis=-1)
    return dict(force_composite_changed_px=int(diff.sum()),
                hidden_source_changed_px=int(d2.sum()))


# ---------- V11: >18 pieces ----------
def v11():
    data = src_bytes()
    pieces = [{'name': 'p%02d' % i, 'sourceLayerIndex': 0,
               'paths': [[[20 + i, 20], [60 + i, 20], [60 + i, 60], [20 + i, 60]]]}
              for i in range(19)]
    with TemporaryDirectory() as td:
        p = Path(td) / 's.psd'; p.write_bytes(data)
        ob = annotate_psd(p, pieces, (200, 120), [0])
    return 'exported %d bytes for 19 pieces' % len(ob)


def v11b():
    data = src_bytes()
    pieces = [{'name': 'p%02d' % i, 'sourceLayerIndex': 0,
               'paths': [[[20 + i, 20], [60 + i, 20], [60 + i, 60], [20 + i, 60]]]}
              for i in range(18)]
    with TemporaryDirectory() as td:
        p = Path(td) / 's.psd'; p.write_bytes(data)
        ob = annotate_psd(p, pieces, (200, 120), [0])
    out = PSDImage.open(io.BytesIO(ob))
    carriers = [l for l in out.descendants() if l.has_vector_mask()]
    return dict(exported=len(ob), carriers=len(carriers))


# ---------- V12: duplicate piece names ----------
def v12():
    data = src_bytes()
    pieces = [{'name': 'same', 'sourceLayerIndex': 0,
               'paths': [[[20 + i * 30, 20], [50 + i * 30, 20], [50 + i * 30, 60], [20 + i * 30, 60]]]}
              for i in range(2)]
    with TemporaryDirectory() as td:
        p = Path(td) / 's.psd'; p.write_bytes(data)
        ob = annotate_psd(p, pieces, (200, 120), [0])
    out = PSDImage.open(io.BytesIO(ob))
    r = read_piece_paths(out, 'same', source_layer_index=0)
    return dict(paths_returned=len(r), first_anchor=r[0][0][:2] if r else None,
                second_piece_expected=[50, 20],
                carrier_names=[l.name for l in out.descendants() if l.has_vector_mask()])


# ---------- V13: carrier memory scaling on a large document ----------
def v13():
    W, H = 12598, 7049
    with TemporaryDirectory() as td:
        d = PSDImage.new('RGB', (W, H))
        d.create_pixel_layer(Image.new('RGBA', (2000, 2000), 'white'), name='panel', left=10, top=10)
        raw = io.BytesIO(); d.save(raw); data = raw.getvalue()
        p = Path(td) / 's.psd'; p.write_bytes(data)
        res = {}
        for n in (1, 5, 10):
            pieces = [{'name': 'b%d' % i, 'sourceLayerIndex': 0,
                       'paths': [[[20 + i, 20], [600 + i, 20], [600 + i, 600], [20 + i, 600]]]}
                      for i in range(n)]
            gc.collect()
            tracemalloc.start()
            t0 = time.time()
            ob = annotate_psd(p, pieces, (W, H), [0])
            dt = time.time() - t0
            cur, peak = tracemalloc.get_traced_memory()
            tracemalloc.stop()
            res[n] = dict(out_mb=round(len(ob) / 1e6, 1), sec=round(dt, 1),
                          peak_mb=round(peak / 1e6, 0), retained_mb=round(cur / 1e6, 0))
            del ob
            gc.collect()
        return dict(src_mb=round(len(data) / 1e6, 1), per_piece_count=res)


# ---------- V14: work_size smaller than document (production /api/psd path) ----------
def v14():
    d = PSDImage.new('RGB', (600, 800))
    d.create_pixel_layer(Image.new('RGBA', (100, 150), 'white'), name='left', left=20, top=30)
    raw = io.BytesIO(); d.save(raw); data = raw.getvalue()
    with TemporaryDirectory() as td:
        p = Path(td) / 's.psd'; p.write_bytes(data)
        ob = annotate_psd(p, [{'name': 'left', 'sourceLayerIndex': 0,
                               'paths': [[[10, 15], [60, 15], [60, 90], [10, 90]]]}],
                          (300, 400), [0])
    out = PSDImage.open(io.BytesIO(ob))
    carrier = next(l for l in out.descendants() if l.name.endswith(' \u00b7 \u8def\u5f84'))
    return dict(doc=out.size, work=(300, 400), carrier_bbox=carrier.bbox,
                carrier_area_fraction=round((carrier.bbox[2] * carrier.bbox[3]) / (600 * 800), 3))


# ---------- V15: carrier name collision ----------
def v15():
    nm = 'panel \u00b7 \u8def\u5f84'
    data = src_bytes(name=nm)
    with TemporaryDirectory() as td:
        p = Path(td) / 's.psd'; p.write_bytes(data)
        ob = annotate_psd(p, [{'name': nm, 'sourceLayerIndex': 0,
                               'paths': [[[20, 20], [60, 20], [60, 60], [20, 60]]]}],
                          (200, 120), [0])
    out = PSDImage.open(io.BytesIO(ob))
    names = [l.name for l in out.descendants()]
    return dict(names=names, suffix_matches=sum(1 for n in names if n.endswith(' \u00b7 \u8def\u5f84')),
                carriers=[l.name for l in out.descendants() if l.has_vector_mask()])


# ---------- V16: resource slot exhaustion with 19 pieces, per-call state ----------
def v16():
    # two sequential exports from the same source must not reuse slots wrongly
    data = src_bytes()
    with TemporaryDirectory() as td:
        p = Path(td) / 's.psd'; p.write_bytes(data)
        a = annotate_psd(p, [{'name': 'x', 'sourceLayerIndex': 0,
                              'paths': [[[20, 20], [60, 20], [60, 60], [20, 60]]]}], (200, 120), [0])
        b = annotate_psd(p, [{'name': 'x', 'sourceLayerIndex': 0,
                              'paths': [[[20, 20], [60, 20], [60, 60], [20, 60]]]}], (200, 120), [0])
    return dict(same_output=a == b, a_len=len(a), b_len=len(b))


for tag, fn in [('V1b-rgbalpha', v1b), ('V2b-cmyk', v2b), ('V10-composite', v10),
                ('V11-19pieces', v11), ('V11b-18pieces', v11b), ('V12-dupnames', v12),
                ('V13-memscale', v13), ('V14-worksize', v14), ('V15-collide', v15),
                ('V16-idempotent', v16)]:
    run(tag, fn)
