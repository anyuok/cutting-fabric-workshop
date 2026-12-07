"""Critic verification harness (read-only against business code)."""
import io, os, sys, time, tracemalloc
import numpy as np
from PIL import Image
from psd_tools import PSDImage
from psd_tools.constants import ColorMode

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'src', 'plugin-service')))
from app.psd_export import annotate_psd, read_piece_paths, PATH_SLOTS


def src_bytes(size=(200, 120), box=(160, 80), left=10, top=10, name='panel', mode='RGB'):
    d = PSDImage.new(mode, size)
    img = Image.new('RGBA', box, 'white')
    d.create_pixel_layer(img, name=name, left=left, top=top)
    raw = io.BytesIO(); d.save(raw)
    return raw.getvalue()


def report(tag, fn):
    try:
        print('[%s] %s' % (tag, fn()))
    except Exception as e:
        print('[%s] EXC %s: %s' % (tag, type(e).__name__, e))


# ---------- V1: RGB carrier alpha really 0 in the file, composite unchanged ----------
def v1():
    data = src_bytes()
    piece = {'name': 'panel', 'sourceLayerIndex': 0,
             'paths': [[[20, 20], [60, 20], [60, 60], [20, 60]]]}
    from pathlib import Path
    from tempfile import TemporaryDirectory
    with TemporaryDirectory() as td:
        p = Path(td) / 's.psd'; p.write_bytes(data)
        out_bytes = annotate_psd(p, [piece], (200, 120), [0])
    before = PSDImage.open(io.BytesIO(data))
    out = PSDImage.open(io.BytesIO(out_bytes))
    carrier = next(l for l in out.descendants() if l.name.endswith(' \u00b7 \u8def\u5f84'))
    # raw channel data straight from the record
    chans = carrier._record.channel_info
    arr = carrier.numpy()
    raw_alpha = carrier._channels[-1].get_data(carrier._record.header)
    return dict(
        carrier_bbox=carrier.bbox,
        n_channel_info=len(chans),
        numpy_shape=arr.shape,
        numpy_max=int(arr.max()),
        raw_alpha_len=len(raw_alpha),
        raw_alpha_max=max(raw_alpha) if raw_alpha else None,
        carrier_opacity=carrier.opacity,
        carrier_visible=carrier.visible,
        carrier_blend=str(carrier.blend_mode),
        src_composite_before=np.array(before.composite(force=True)).tolist()[60][100],
        src_composite_after=np.array(out.composite(force=True)).tolist()[60][100],
    )


# ---------- V2: CMYK source ----------
def v2():
    data = src_bytes(mode='CMYK')
    piece = {'name': 'panel', 'sourceLayerIndex': 0,
             'paths': [[[20, 20], [60, 20], [60, 60], [20, 60]]]}
    from pathlib import Path
    from tempfile import TemporaryDirectory
    with TemporaryDirectory() as td:
        p = Path(td) / 's.psd'; p.write_bytes(data)
        out_bytes = annotate_psd(p, [piece], (200, 120), [0])
    before = PSDImage.open(io.BytesIO(data))
    out = PSDImage.open(io.BytesIO(out_bytes))
    carrier = next(l for l in out.descendants() if l.name.endswith(' \u00b7 \u8def\u5f84'))
    b = np.array(before.composite(force=True))
    a = np.array(out.composite(force=True))
    return dict(
        color_mode=str(out.color_mode),
        carrier_channels=len(carrier._record.channel_info),
        carrier_has_alpha=carrier.has_pixels() and (len(carrier._record.channel_info) > 4),
        before_px=b[60][100].tolist(),
        after_px=a[60][100].tolist(),
        identical=bool(np.array_equal(b, a)),
        changed_pixels=int((b != a).any(axis=-1).sum()),
    )


# ---------- V3: Grayscale source ----------
def v3():
    data = src_bytes(mode='GRAYSCALE')
    piece = {'name': 'panel', 'sourceLayerIndex': 0,
             'paths': [[[20, 20], [60, 20], [60, 60], [20, 60]]]}
    from pathlib import Path
    from tempfile import TemporaryDirectory
    with TemporaryDirectory() as td:
        p = Path(td) / 's.psd'; p.write_bytes(data)
        out_bytes = annotate_psd(p, [piece], (200, 120), [0])
    return 'exported %d bytes' % len(out_bytes)


# ---------- V4: read_piece_paths index ambiguity ----------
def v4():
    data = src_bytes()
    names = ['body-1', 'body-2', 'strip-1', 'strip-2', 'strip-3']
    pieces = [{'name': n, 'sourceLayerIndex': 0,
               'paths': [[[20 + i * 5, 20], [60 + i * 5, 20], [60 + i * 5, 60], [20 + i * 5, 60]]]}
              for i, n in enumerate(names)]
    from pathlib import Path
    from tempfile import TemporaryDirectory
    with TemporaryDirectory() as td:
        p = Path(td) / 's.psd'; p.write_bytes(data)
        out_bytes = annotate_psd(p, pieces, (200, 120), [0])
    out = PSDImage.open(io.BytesIO(out_bytes))
    got = read_piece_paths(out, 'body-2', source_layer_index=0)
    wrong = read_piece_paths(out, 'NO-SUCH-PIECE', source_layer_index=0)
    return dict(
        correct_first_anchor=got[0][0][:2] if got else None,
        bogus_name_returns=len(wrong),
        bogus_first_anchor=wrong[0][0][:2] if wrong else None,
        expected_body1=[20, 20],
    )


# ---------- V5: legacy document-resource-only export (previous version) ----------
def v5():
    from psd_tools.constants import Resource
    from psd_tools.psd.image_resources import ImageResource
    from psd_tools.psd.vector import (Path as PsdPath, PathFillRule,
                                      InitialFillRule, ClosedPath, ClosedKnotUnlinked)
    data = src_bytes()
    from pathlib import Path
    from tempfile import TemporaryDirectory
    with TemporaryDirectory() as td:
        p = Path(td) / 's.psd'; p.write_bytes(data)
        psd = PSDImage.open(p)
        w, h = 200, 120
        knots = [ClosedKnotUnlinked(preceding=(y / h, x / w), anchor=(y / h, x / w),
                                    leaving=(y / h, x / w))
                 for x, y in [(20, 20), (60, 20), (60, 60), (20, 60)]]
        blob = PsdPath(items=[PathFillRule(), InitialFillRule(0),
                              ClosedPath(items=knots, operation=0, index=0)]).tobytes(padding=1)
        # previous shipped version named the resource after the piece, not "Cut NNN | ..."
        psd._record.image_resources[2000] = ImageResource(key=Resource(2000), name='panel', data=blob)
        legacy = Path(td) / 'legacy.psd'; psd.save(legacy)
        out = PSDImage.open(legacy)
        read = read_piece_paths(out, 'panel', source_layer_index=0)
    return dict(legacy_doc_resource_readback=len(read), note='prev version named resource = piece name')


# ---------- V6: large document cost ----------
def v6():
    W, H = 12598, 7049
    from pathlib import Path
    from tempfile import TemporaryDirectory
    with TemporaryDirectory() as td:
        d = PSDImage.new('RGB', (W, H))
        d.create_pixel_layer(Image.new('RGBA', (2000, 2000), 'white'), name='panel', left=10, top=10)
        raw = io.BytesIO(); d.save(raw); data = raw.getvalue()
        p = Path(td) / 's.psd'; p.write_bytes(data)
        pieces = [{'name': 'body-%d' % i, 'sourceLayerIndex': 0,
                   'paths': [[[20 + i * 5, 20], [600 + i * 5, 20], [600 + i * 5, 600], [20 + i * 5, 600]]]}
                  for i in range(5)]
        tracemalloc.start()
        t0 = time.time()
        out_bytes = annotate_psd(p, pieces, (W, H), [0])
        dt = time.time() - t0
        cur, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        out = PSDImage.open(io.BytesIO(out_bytes))
        return dict(source_bytes=len(data), out_bytes=len(out_bytes),
                    seconds=round(dt, 2), peak_traced_mb=round(peak / 1e6, 1),
                    layer_count=len(list(out.descendants())))


# ---------- V7: carrier bounds when work_size != document size ----------
def v7():
    d = PSDImage.new('RGB', (600, 800))
    d.create_pixel_layer(Image.new('RGBA', (100, 150), 'white'), name='left', left=20, top=30)
    raw = io.BytesIO(); d.save(raw); data = raw.getvalue()
    from pathlib import Path
    from tempfile import TemporaryDirectory
    with TemporaryDirectory() as td:
        p = Path(td) / 's.psd'; p.write_bytes(data)
        out_bytes = annotate_psd(p, [{'name': 'left', 'sourceLayerIndex': 0,
                                      'paths': [[[20, 30], [120, 30], [120, 180], [20, 180]]]}],
                                 (300, 400), [0])
    out = PSDImage.open(io.BytesIO(out_bytes))
    carrier = next(l for l in out.descendants() if l.name.endswith(' \u00b7 \u8def\u5f84'))
    return dict(doc_size=out.size, work_size=(300, 400), carrier_bbox=carrier.bbox,
                carrier_covers_doc=carrier.bbox == (0, 0, 600, 800))


# ---------- V8: name collision ----------
def v8():
    data = src_bytes(name='panel \u00b7 \u8def\u5f84')
    from pathlib import Path
    from tempfile import TemporaryDirectory
    with TemporaryDirectory() as td:
        p = Path(td) / 's.psd'; p.write_bytes(data)
        out_bytes = annotate_psd(p, [{'name': 'panel \u00b7 \u8def\u5f84', 'sourceLayerIndex': 0,
                                      'paths': [[[20, 20], [60, 20], [60, 60], [20, 60]]]}],
                                 (200, 120), [0])
    out = PSDImage.open(io.BytesIO(out_bytes))
    names = [l.name for l in out.descendants()]
    return dict(names=names, suffix_count=sum(1 for n in names if n.endswith(' \u00b7 \u8def\u5f84')))


# ---------- V9: duplicate path in Photoshop terms ----------
def v9():
    data = src_bytes()
    from pathlib import Path
    from tempfile import TemporaryDirectory
    with TemporaryDirectory() as td:
        p = Path(td) / 's.psd'; p.write_bytes(data)
        out_bytes = annotate_psd(p, [{'name': 'panel', 'sourceLayerIndex': 0,
                                      'paths': [[[20, 20], [60, 20], [60, 60], [20, 60]]]}],
                                 (200, 120), [0])
    out = PSDImage.open(io.BytesIO(out_bytes))
    doc_paths = []
    for k in out._record.image_resources.keys():
        v = getattr(k, 'value', k)
        if isinstance(v, int) and v in PATH_SLOTS:
            doc_paths.append((v, out._record.image_resources[k].name))
    carriers = [l for l in out.descendants() if l.has_vector_mask()]
    return dict(doc_level_paths=doc_paths,
                carrier_vector_masks=[(l.name, len(l.vector_mask.paths)) for l in carriers])


for tag, fn in [('V1-rgb', v1), ('V2-cmyk', v2), ('V3-gray', v3), ('V4-ambig', v4),
                ('V5-legacy', v5), ('V6-large', v6), ('V7-bounds', v7),
                ('V8-collide', v8), ('V9-dup', v9)]:
    report(tag, fn)
