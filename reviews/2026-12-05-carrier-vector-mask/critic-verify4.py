"""Critic verification harness, batch 4 (targeted)."""
import io, os, sys
import numpy as np
from PIL import Image
from psd_tools import PSDImage
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'src', 'plugin-service')))
from app.psd_export import annotate_psd

out = open(os.path.join(os.path.dirname(__file__), 'batch4.txt'), 'w', encoding='utf-8')


def p(*a):
    print(*a, file=out, flush=True)


def src_bytes(size=(200, 120), box=(160, 80), left=10, top=10, name='panel', mode='RGB'):
    d = PSDImage.new(mode, size)
    d.create_pixel_layer(Image.new('RGBA', box, 'white'), name=name, left=left, top=top)
    raw = io.BytesIO(); d.save(raw)
    return raw.getvalue()


# ---- V1d: stored alpha bytes of the RGB carrier ----
try:
    data = src_bytes()
    with TemporaryDirectory() as td:
        q = Path(td) / 's.psd'; q.write_bytes(data)
        ob = annotate_psd(q, [{'name': 'panel', 'sourceLayerIndex': 0,
                               'paths': [[[20, 20], [60, 20], [60, 60], [20, 60]]]}], (200, 120), [0])
    o = PSDImage.open(io.BytesIO(ob))
    carrier = next(l for l in o.descendants() if l.name.endswith(' \u00b7 \u8def\u5f84'))
    ids = [int(c.id) for c in carrier._record.channel_info]
    ai = ids.index(-1)
    h, w = carrier.height, carrier.width
    raw = carrier._channels[ai].get_data(h, 8, 1)
    arr = carrier.numpy()
    p('[V1d] channel_ids=%s alpha_bytes=%d alpha_max=%s all_zero=%s numpy_shape=%s numpy_max=%s '
      'opacity=%s visible=%s blend=%s fill=%s' % (
          ids, len(raw), max(raw), set(raw) == {0}, arr.shape, float(arr.max()),
          carrier.opacity, carrier.visible, carrier.blend_mode,
          getattr(carrier._record.flags, 'transparency_protected', None)))
    # locate the raw alpha bytes inside the saved file to prove they are on disk
    p('[V1d] carrier record channel compression=%s' % [c.compression for c in carrier._record.channel_info])
except Exception as e:
    p('[V1d] EXC %s: %s' % (type(e).__name__, e))

# ---- V21: carrier name collision ----
try:
    nm = 'panel \u00b7 \u8def\u5f84'
    data = src_bytes(name=nm)
    with TemporaryDirectory() as td:
        q = Path(td) / 's.psd'; q.write_bytes(data)
        ob = annotate_psd(q, [{'name': nm, 'sourceLayerIndex': 0,
                               'paths': [[[20, 20], [60, 20], [60, 60], [20, 60]]]}], (200, 120), [0])
    o = PSDImage.open(io.BytesIO(ob))
    names = [l.name for l in o.descendants()]
    p('[V21] names=%r suffix_matches=%d carriers=%r' % (
        names, sum(1 for n in names if n.endswith(' \u00b7 \u8def\u5f84')),
        [l.name for l in o.descendants() if l.has_vector_mask()]))
except Exception as e:
    p('[V21] EXC %s: %s' % (type(e).__name__, e))

# ---- V24: source layer name vs carrier name when piece has no name ----
try:
    data = src_bytes(name='panel')
    with TemporaryDirectory() as td:
        q = Path(td) / 's.psd'; q.write_bytes(data)
        ob = annotate_psd(q, [{'sourceLayerIndex': 0,
                               'paths': [[[20, 20], [60, 20], [60, 60], [20, 60]]]}], (200, 120), [0])
    o = PSDImage.open(io.BytesIO(ob))
    p('[V24] names=%r' % [l.name for l in o.descendants()])
except Exception as e:
    p('[V24] EXC %s: %s' % (type(e).__name__, e))

# ---- V25: does the source document's own preview survive (no visibility change)? ----
try:
    data = src_bytes()
    before = PSDImage.open(io.BytesIO(data))
    with TemporaryDirectory() as td:
        q = Path(td) / 's.psd'; q.write_bytes(data)
        ob = annotate_psd(q, [{'name': 'panel', 'sourceLayerIndex': 0,
                               'paths': [[[20, 20], [60, 20], [60, 60], [20, 60]]]}], (200, 120), [0])
    o = PSDImage.open(io.BytesIO(ob))
    pb = np.array(before.topil()); pa = np.array(o.topil())
    p('[V25] stored_preview_identical=%s updated_flag=%s' % (
        np.array_equal(pb, pa), o.is_updated()))
except Exception as e:
    p('[V25] EXC %s: %s' % (type(e).__name__, e))

# ---- V26: source layer pixel identity at the record level ----
try:
    data = src_bytes()
    before = PSDImage.open(io.BytesIO(data))
    with TemporaryDirectory() as td:
        q = Path(td) / 's.psd'; q.write_bytes(data)
        ob = annotate_psd(q, [{'name': 'panel', 'sourceLayerIndex': 0,
                               'paths': [[[20, 20], [60, 20], [60, 60], [20, 60]]]}], (200, 120), [0])
    o = PSDImage.open(io.BytesIO(ob))
    sb = list(before.descendants())[0]; sa = next(l for l in o.descendants() if l.name == 'panel')
    p('[V26] source_bbox_before=%s after=%s numpy_equal=%s has_vector_mask=%s has_mask=%s' % (
        sb.bbox, sa.bbox, np.array_equal(sb.numpy(), sa.numpy()),
        sa.has_vector_mask(), sa.has_mask()))
except Exception as e:
    p('[V26] EXC %s: %s' % (type(e).__name__, e))

out.close()
