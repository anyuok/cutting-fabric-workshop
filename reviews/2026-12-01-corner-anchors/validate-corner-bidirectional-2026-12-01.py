"""Same-process, same-pipeline bidirectional measurement for corner reinforcement.

Both BEFORE and AFTER are produced by the *real* read_regions entry, with the
reinforcement function monkeypatched to a no-op for BEFORE. Both states are
mapped back to the layer alpha crop with the same scale/offset inverse, so the
comparison has no round-trip asymmetry.

This replaces validate-corner-production-2026-12-01.py as the authoritative
evidence: that script compares a simulated pre-chain (crop coordinates, no
scale) against the real exported paths (document coordinates, sx/sy ~= 0.65
then inverted), which systematically shifts anchors and corner peaks.

Writes reviews/2026-12-01-corner-anchors/bidirectional.json.
"""
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(r'E:\Nine_Cats\tailoring-clothes-plugin-v2')
sys.path.insert(0, str(ROOT / 'src' / 'plugin-service'))
DIR = ROOT / 'reviews' / '2026-12-01-corner-anchors'


def load(name, alias):
    spec = importlib.util.spec_from_file_location(alias, DIR / name)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


vp = load('validate-corner-production-2026-12-01.py', 'vp_prod')  # corner_metrics, piece_info, inverse, summarize
vr = load('validate-corner-regression-2026-12-01.py', 'vr_regr')   # measure (smoothness / outward)

import app.psd_import as pi
from app.psd_import import read_regions, open_psd

FILES = [
    ROOT / 'src' / 'plugin-service' / 'local_data' / 'psd-sources' / '9788416154274cecb6efe8d5fdaa70dd.psd',
    Path(r'e:\Nine_Cats_document\11.13 生产文件画路径\11.13 生产文件画路径\未制作\拼版\2XL.psd'),
    ROOT / 'src' / 'plugin-service' / 'local_data' / 'psd-sources' / 'a9a4d8a6ad49465981e2a98c1a24f0db.psd',
]
OUT = DIR / 'bidirectional.json'


def corner_rows(rec, psd):
    """Corner exposure on paths mapped back from the SAME exported regions."""
    w, h = psd.size
    sx, sy = rec['width'] / w, rec['height'] / h
    info = vp.piece_info(psd, max(256, int(w * h * .0008)))
    rows = {}
    for region in rec['regions']:
        name = region['name']
        if region.get('source') != 'alpha' or name not in info:
            continue
        paths = [vp.inverse(p, sx, sy, info[name]) for p in region['paths']]
        m = vp.corner_metrics(info[name]['white'], paths)
        if m:
            rows[name] = m
    return rows


def main():
    original = pi.reinforce_corner_anchors
    out = {}
    for tag, disabled in (('before', True), ('after', False)):
        pi.reinforce_corner_anchors = (lambda paths, white: paths) if disabled else original
        per_file = {}
        for path in FILES:
            if not path.is_file():
                print('SKIP', path, flush=True)
                continue
            with path.open('rb') as stream:
                rec = read_regions(stream)
            psd = open_psd(path)
            smooth = vr.measure(rec, psd)
            rows = corner_rows(rec, psd)
            summary = vp.summarize(rows)
            per_file[path.name] = {
                'corners': summary,
                'smooth': smooth,
                'pieces': rows,
            }
            print(tag, path.name, 'CORNERS', json.dumps(summary, ensure_ascii=False), flush=True)
            print(tag, path.name, 'OUTWARD ', json.dumps({
                k: smooth[k] for k in ('anchors', 'pen_out_gt_1', 'pen_out_max',
                                       'anchor_out_gt_0_5', 'duplicates', 'stair_edges')
            }, ensure_ascii=False), flush=True)
        out[tag] = per_file
    pi.reinforce_corner_anchors = original
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding='utf-8')
    print('WROTE', OUT, flush=True)


if __name__ == '__main__':
    main()
