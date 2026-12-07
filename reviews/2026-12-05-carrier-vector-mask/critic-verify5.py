"""Critic verification harness, batch 5: round-trip re-import."""
import io, os, sys
import numpy as np
from PIL import Image
from psd_tools import PSDImage
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'src', 'plugin-service')))
from app.psd_export import annotate_psd, _set_vector_mask
from app.psd_import import read_regions
from psd_tools.psd.vector import ClosedPath, ClosedKnotUnlinked

out = open(os.path.join(os.path.dirname(__file__), 'batch5.txt'), 'w', encoding='utf-8')


def p(*a):
    print(*a, file=out, flush=True)


def src_bytes(size=(200, 120), box=(160, 80), left=10, top=10, name='panel'):
    d = PSDImage.new('RGB', size)
    d.create_pixel_layer(Image.new('RGBA', box, 'white'), name=name, left=left, top=top)
    raw = io.BytesIO(); d.save(raw)
    return raw.getvalue()


# ---- V27: re-import (read_regions) of a NEW export vs a LEGACY export ----
try:
    data = src_bytes()
    with TemporaryDirectory() as td:
        q = Path(td) / 's.psd'; q.write_bytes(data)
        new = annotate_psd(q, [{'name': 'panel', 'sourceLayerIndex': 0,
                                'paths': [[[20, 20], [60, 20], [60, 60], [20, 60]]]}], (200, 120), [0])
        # legacy: vector mask written onto the source layer, no carrier, no resource
        psd = PSDImage.open(q)
        layer = list(psd.descendants())[0]
        _set_vector_mask(layer, [ClosedPath(items=[
            ClosedKnotUnlinked(preceding=(y / 120, x / 200), anchor=(y / 120, x / 200),
                               leaving=(y / 120, x / 200))
            for x, y in [(20, 20), (60, 20), (60, 60), (20, 60)]], operation=0, index=0)])
        legacy = io.BytesIO(); psd.save(legacy)
    rn = read_regions(io.BytesIO(new))
    rl = read_regions(io.BytesIO(legacy.getvalue()))
    p('[V27] NEW export regions=%d %r' % (len(rn['regions']),
                                         [(r['name'], r['source'], r['layer_index']) for r in rn['regions']]))
    p('[V27] LEGACY export regions=%d %r' % (len(rl['regions']),
                                            [(r['name'], r['source'], r['layer_index']) for r in rl['regions']]))
    p('[V27] NEW warnings=%r' % rn['warnings'])
except Exception as e:
    import traceback
    p('[V27] EXC %s: %s\n%s' % (type(e).__name__, e, traceback.format_exc()))

# ---- V28: re-import of a merged-layout NEW export ----
try:
    data = src_bytes()
    pieces = [{'name': 'p%d' % i, 'sourceLayerIndex': 0,
               'paths': [[[20 + i * 30, 20], [50 + i * 30, 20], [50 + i * 30, 60], [20 + i * 30, 60]]]}
              for i in range(3)]
    with TemporaryDirectory() as td:
        q = Path(td) / 's.psd'; q.write_bytes(data)
        new = annotate_psd(q, pieces, (200, 120), [0])
    r = read_regions(io.BytesIO(new))
    p('[V28] merged NEW regions=%d %r' % (len(r['regions']),
                                         [(x['name'], x['source']) for x in r['regions']]))
except Exception as e:
    p('[V28] EXC %s: %s' % (type(e).__name__, e))

# ---- V21b: carrier name collision, source saved as utf-8 ----
try:
    nm = 'panel \u00b7 \u8def\u5f84'
    d = PSDImage.new('RGB', (200, 120))
    d.create_pixel_layer(Image.new('RGBA', (160, 80), 'white'), name=nm, left=10, top=10)
    raw = io.BytesIO(); d.save(raw, encoding='utf-8'); data = raw.getvalue()
    with TemporaryDirectory() as td:
        q = Path(td) / 's.psd'; q.write_bytes(data)
        ob = annotate_psd(q, [{'name': nm, 'sourceLayerIndex': 0,
                               'paths': [[[20, 20], [60, 20], [60, 60], [20, 60]]]}], (200, 120), [0])
    o = PSDImage.open(io.BytesIO(ob))
    names = [l.name for l in o.descendants()]
    p('[V21b] names=%r suffix_matches=%d carriers=%r' % (
        names, sum(1 for n in names if n.endswith(' \u00b7 \u8def\u5f84')),
        [l.name for l in o.descendants() if l.has_vector_mask()]))
except Exception as e:
    p('[V21b] EXC %s: %s' % (type(e).__name__, e))

out.close()
