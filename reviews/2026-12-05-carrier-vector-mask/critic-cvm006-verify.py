"""CVM-006 关闭前独立实测：子问题 A（region 翻倍）与子问题 B（路径来源）。"""
import io, os, sys
import numpy as np
from PIL import Image, ImageDraw
from psd_tools import PSDImage
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'src', 'plugin-service')))
from app.psd_export import annotate_psd, parse_carrier_name
from app.psd_import import read_regions, _carrier_shaped_layers

out = open(os.path.join(os.path.dirname(__file__), 'batch-cvm006.txt'), 'w', encoding='utf-8')


def p(*a):
    print(*a, file=out, flush=True)


def src_bytes(size=(200, 120), box=(160, 80), left=10, top=10, name='panel', islands=None):
    d = PSDImage.new('RGB', size)
    img = Image.new('RGBA', box, (0, 0, 0, 0))
    if islands is None:
        img = Image.new('RGBA', box, 'white')
    else:
        dr = ImageDraw.Draw(img)
        for (x0, y0, x1, y1) in islands:
            dr.rectangle((x0, y0, x1, y1), fill=(255, 255, 255, 255))
    d.create_pixel_layer(img, name=name, left=left, top=top)
    raw = io.BytesIO(); d.save(raw)
    return raw.getvalue()


def show(tag, res):
    p('[%s] regions=%d %r' % (tag, len(res['regions']),
                              [(r['name'], r['source'], r['layer_index']) for r in res['regions']]))
    p('[%s] auto_count=%d skipped_layers=%r warnings=%r' % (tag, res['auto_count'], res['skipped_layers'], res['warnings']))


# ---- A1: 单片导出后重新导入 ----
try:
    data = src_bytes()
    with TemporaryDirectory() as td:
        q = Path(td) / 's.psd'; q.write_bytes(data)
        new = annotate_psd(q, [{'name': 'panel', 'sourceLayerIndex': 0,
                                'paths': [[[20, 20], [60, 20], [60, 60], [20, 60]]]}], (200, 120), [0])
    p('[A1] layer_names=%r' % [l.name for l in PSDImage.open(io.BytesIO(new)).descendants()])
    p('[A1] carrier_shaped=%r' % sorted(_carrier_shaped_layers(PSDImage.open(io.BytesIO(new)))))
    show('A1 single-piece', read_regions(io.BytesIO(new)))
except Exception as e:
    import traceback
    p('[A1] EXC %s: %s\n%s' % (type(e).__name__, e, traceback.format_exc()))

# ---- A2: 同一源图层导出 3 片（V28 原始场景）----
try:
    data = src_bytes()
    pieces = [{'name': 'p%d' % i, 'sourceLayerIndex': 0,
               'paths': [[[20 + i * 30, 20], [50 + i * 30, 20], [50 + i * 30, 60], [20 + i * 30, 60]]]}
              for i in range(3)]
    with TemporaryDirectory() as td:
        q = Path(td) / 's.psd'; q.write_bytes(data)
        new = annotate_psd(q, pieces, (200, 120), [0])
    show('A2 three-pieces-one-layer', read_regions(io.BytesIO(new)))
except Exception as e:
    import traceback
    p('[A2] EXC %s: %s\n%s' % (type(e).__name__, e, traceback.format_exc()))

# ---- A3: 真合并布局（一个栅格图层内 3 个连通岛，导出 3 片）----
try:
    islands = [(0, 0, 39, 39), (50, 0, 89, 39), (100, 0, 139, 39)]
    data = src_bytes(size=(200, 120), box=(160, 80), left=10, top=10, islands=islands)
    pieces = [{'name': 'p%d' % i, 'sourceLayerIndex': 0,
               'paths': [[[10 + i * 50, 10], [50 + i * 50, 10], [50 + i * 50, 50], [10 + i * 50, 50]]]}
              for i in range(3)]
    with TemporaryDirectory() as td:
        q = Path(td) / 's.psd'; q.write_bytes(data)
        new = annotate_psd(q, pieces, (200, 120), [0])
    p('[A3] layer_names=%r' % [l.name for l in PSDImage.open(io.BytesIO(new)).descendants()])
    show('A3 merged-3-islands', read_regions(io.BytesIO(new)))
except Exception as e:
    import traceback
    p('[A3] EXC %s: %s\n%s' % (type(e).__name__, e, traceback.format_exc()))

# ---- B: 路径来源确认（重新导入时是否退回 alpha 自动描边）----
try:
    data = src_bytes()
    with TemporaryDirectory() as td:
        q = Path(td) / 's.psd'; q.write_bytes(data)
        new = annotate_psd(q, [{'name': 'panel', 'sourceLayerIndex': 0,
                                'paths': [[[20, 20], [60, 20], [60, 60], [20, 60]]]}], (200, 120), [0])
    res = read_regions(io.BytesIO(new))
    sources = sorted({r['source'] for r in res['regions']})
    p('[B] region sources=%r (alpha 表示自动描边，vector 表示矢量路径)' % sources)
    for r in res['regions']:
        pts = [n for c in r['paths'] for n in c]
        p('[B] region name=%r source=%r anchors=%d bbox=(%.1f,%.1f)-(%.1f,%.1f)' % (
            r['name'], r['source'], len(pts),
            min(n[0] for n in pts), min(n[1] for n in pts),
            max(n[0] for n in pts), max(n[1] for n in pts)))
    p('[B] 导出时用户确认的钢笔路径为 (20,20)-(60,60)；上表 bbox 若不同即证明路径来自 alpha 自动描边而非往返')
except Exception as e:
    import traceback
    p('[B] EXC %s: %s\n%s' % (type(e).__name__, e, traceback.format_exc()))

# ---- B2: 对照组：未导出的原始文档（无承载图层）----
try:
    data = src_bytes()
    show('B2 unexported-baseline', read_regions(io.BytesIO(data)))
except Exception as e:
    import traceback
    p('[B2] EXC %s: %s\n%s' % (type(e).__name__, e, traceback.format_exc()))

out.close()
print('done')
