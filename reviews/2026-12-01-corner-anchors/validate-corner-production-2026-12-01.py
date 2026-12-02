"""End-to-end corner measurement through the real production entry read_regions.

Compares the pre-fix chain (mask_paths -> snap -> pull -> prune) with the
current production output (which also runs reinforce_corner_anchors), using the
same corner-exposure metric on the same white-alpha crops.

Writes reviews/2026-12-01-corner-anchors/measure.json and prints a summary.
"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(r'E:\Nine_Cats\tailoring-clothes-plugin-v2')
sys.path.insert(0, str(ROOT / 'src' / 'plugin-service'))
from app import curve_fit as cf
from app import psd_import as pi
from app.psd_import import read_regions, open_psd

FILES = [
    ROOT / 'src' / 'plugin-service' / 'local_data' / 'psd-sources' / '9788416154274cecb6efe8d5fdaa70dd.psd',
    Path(r'e:\Nine_Cats_document\11.13 生产文件画路径\11.13 生产文件画路径\未制作\拼版\2XL.psd'),
    ROOT / 'src' / 'plugin-service' / 'local_data' / 'psd-sources' / '0171e421f5b744498283ea8fe9828a7d.psd',
]
OUT = ROOT / 'reviews' / '2026-12-01-corner-anchors' / 'measure.json'
PAD = 8
CORNER_RADIUS = 40.
NEAR_RADIUS = 25.


def corner_metrics(white, paths):
    binary = np.ascontiguousarray(np.asarray(white) > 0, np.uint8) * 255
    pb = np.pad(binary, PAD)
    contours = cv2.findContours(pb, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0]
    if not contours or not paths:
        return None
    main = max(contours, key=cv2.contourArea).reshape(-1, 2)
    corners = [np.asarray(p, float) for _, p in cf._sharp_corners(main)]
    outer = max(paths, key=lambda p: len(p))
    pts = np.rint(np.asarray(outer, float)[:, :2] + PAD).astype(np.int32).reshape(-1, 1, 2)
    fill = np.zeros_like(pb)
    cv2.fillPoly(fill, [pts], 255)
    exposed = (pb > 0) & (fill == 0)
    dt = cv2.distanceTransform(255 - fill, cv2.DIST_L2, cv2.DIST_MASK_PRECISE)
    ey, ex = np.nonzero(exposed)
    anchors = np.asarray([n[:2] for p in paths for n in p], float) + PAD
    peaks = []
    for c in corners:
        within = np.hypot(ex - c[0], ey - c[1]) <= CORNER_RADIUS
        peaks.append(float(dt[ey[within], ex[within]].max()) if np.any(within) else 0.)
    return {
        'anchors': int(len(anchors)),
        'corners': len(peaks),
        'corners_gt_1_5': int(sum(1 for p in peaks if p > 1.5)),
        'corners_gt_3': int(sum(1 for p in peaks if p > 3.)),
        'max_corner_peak': round(max(peaks), 2) if peaks else 0.,
        'mean_corner_peak': round(float(np.mean(peaks)), 2) if peaks else 0.,
    }


def alpha_layers(psd, min_piece):
    for layer in psd.descendants():
        if not layer.is_visible() or layer.is_group() or layer.kind not in ('pixel', 'smartobject'):
            continue
        bw, bh = layer.bbox[2] - layer.bbox[0], layer.bbox[3] - layer.bbox[1]
        if bw * bh < min_piece or min(bw, bh) < 24:
            continue
        raster = layer.topil()
        if raster is None or 'A' not in raster.getbands():
            continue
        pixels = np.asarray(raster.convert('RGBA'))
        alpha = pixels[:, :, 3]
        if layer.mask and not layer.mask.disabled:
            from PIL import Image
            local = Image.new('L', raster.size, layer.mask.background_color)
            local.paste(layer.mask.topil(), (layer.mask.left - layer.left, layer.mask.top - layer.top))
            alpha = (alpha.astype(np.uint16) * np.asarray(local) // 255).astype(np.uint8)
        opaque = alpha > 127
        area = int(np.count_nonzero(opaque))
        light = pi._paper_light(pixels, opaque)
        if not (area >= min_piece and area < psd.size[0] * psd.size[1] * .95
                and pi._is_paper_pattern(layer.name, light)):
            continue
        yield layer, alpha, pixels, opaque


def piece_info(psd, min_piece):
    """Mirror read_regions' crop split so region paths can be mapped back."""
    info = {}
    for layer, alpha, pixels, opaque in alpha_layers(psd, min_piece):
        prepared, _ = cf.prepare_pattern_alpha(alpha, pixels[:, :, :3])
        crops = pi._merged_piece_alphas(prepared, min_piece)
        if len(crops) > 1:
            for index, (crop, x0, y0) in enumerate(crops, 1):
                white = opaque[y0:y0 + crop.shape[0], x0:x0 + crop.shape[1]]
                info[f'{layer.name}-{index}'] = dict(white=white, x0=x0, y0=y0,
                                                     left=layer.left, top=layer.top,
                                                     crop=crop, alpha=alpha, pixels=pixels)
        else:
            binary = (np.asarray(alpha) > 127).astype(np.uint8)
            x, y, bw, bh = cv2.boundingRect(binary)
            if not bw:
                continue
            x0, y0 = max(0, x - pi.FIT_PAD), max(0, y - pi.FIT_PAD)
            x1 = min(alpha.shape[1], x + bw + pi.FIT_PAD)
            y1 = min(alpha.shape[0], y + bh + pi.FIT_PAD)
            crop = np.asarray(alpha)[y0:y1, x0:x1]
            white = opaque[y0:y1, x0:x1]
            info[layer.name] = dict(white=white, x0=x0, y0=y0,
                                    left=layer.left, top=layer.top,
                                    crop=crop, alpha=alpha, pixels=pixels)
    return info


def before_chain(entry):
    crop = entry['crop']
    paths, _ = cf.snap_outlying_anchors(cf.mask_paths(crop, 1.), crop)
    paths = pi._pull_anchors_to_white_alpha(paths, entry['white'])
    paths = pi._prune_redundant_anchors(paths, entry['white'])
    return paths


def inverse(nodes, sx, sy, entry):
    out = []
    for n in nodes:
        out.append([
            n[0] / sx - entry['x0'] - entry['left'],
            n[1] / sy - entry['y0'] - entry['top'],
            n[2] / sx - entry['x0'] - entry['left'],
            n[3] / sy - entry['y0'] - entry['top'],
            n[4] / sx - entry['x0'] - entry['left'],
            n[5] / sy - entry['y0'] - entry['top'],
        ])
    return out


def summarize(rows):
    return {
        'pieces': len(rows),
        'corners': sum(r['corners'] for r in rows.values()),
        'corners_gt_1_5': sum(r['corners_gt_1_5'] for r in rows.values()),
        'corners_gt_3': sum(r['corners_gt_3'] for r in rows.values()),
        'max_corner_peak': max((r['max_corner_peak'] for r in rows.values()), default=0.),
        'mean_corner_peak': round(float(np.mean([r['mean_corner_peak'] for r in rows.values()])), 2) if rows else 0.,
        'anchors': sum(r['anchors'] for r in rows.values()),
    }


def main():
    result = {}
    for psd_path in FILES:
        if not psd_path.is_file():
            print('SKIP', psd_path, flush=True)
            continue
        with psd_path.open('rb') as stream:
            rec = read_regions(stream)
        psd = open_psd(psd_path)
        w, h = psd.size
        sx, sy = rec['width'] / w, rec['height'] / h
        min_piece = max(256, int(w * h * .0008))
        info = piece_info(psd, min_piece)
        before, after = {}, {}
        for name, entry in info.items():
            m = corner_metrics(entry['white'], before_chain(entry))
            if m:
                before[name] = m
        for region in rec['regions']:
            name = region['name']
            if region.get('source') != 'alpha' or name not in info:
                continue
            paths = [inverse(p, sx, sy, info[name]) for p in region['paths']]
            m = corner_metrics(info[name]['white'], paths)
            if m:
                after[name] = m
        bs, as_ = summarize(before), summarize(after)
        result[psd_path.name] = {'before': bs, 'after': as_, 'pieces': {
            name: {'before': before.get(name), 'after': after.get(name)} for name in before}}
        print('FILE', psd_path.name, flush=True)
        print('  BEFORE', json.dumps(bs, ensure_ascii=False), flush=True)
        print('  AFTER ', json.dumps(as_, ensure_ascii=False), flush=True)
        for name in before:
            b, a = before[name], after.get(name)
            if a and (b['corners_gt_3'] or b['max_corner_peak'] > 2.5):
                print('   ', name, 'gt3', b['corners_gt_3'], '->', a['corners_gt_3'],
                      'max', b['max_corner_peak'], '->', a['max_corner_peak'],
                      'anchors', b['anchors'], '->', a['anchors'], flush=True)
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    print('WROTE', OUT, flush=True)


if __name__ == '__main__':
    main()
