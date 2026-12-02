"""Before/after regression for corner reinforcement, through read_regions.

Disables the new function by monkeypatching the module-level name in
app.psd_import, so both states are measured by the identical metric in one
process. Metrics reproduce the prior rounds' vocabulary:

  anchor_out>0.5 : anchors more than 0.5px outside the visible white alpha
  pen_out>1      : densely sampled cubic points >1px outside the white alpha
  duplicates     : consecutive anchors <0.5px apart
  near           : consecutive anchors <2.0px apart
  half_steps     : 0.45-0.55px raster stair steps
  stair_edges    : straight-edge stair metric from the 11.27 report

Writes reviews/2026-12-01-corner-anchors/regression.json.
"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(r'E:\Nine_Cats\tailoring-clothes-plugin-v2')
sys.path.insert(0, str(ROOT / 'src' / 'plugin-service'))
import app.psd_import as pi
import app.curve_fit as cf
from app.psd_import import read_regions, open_psd

FILES = [
    ROOT / 'src' / 'plugin-service' / 'local_data' / 'psd-sources' / '9788416154274cecb6efe8d5fdaa70dd.psd',
    Path(r'e:\Nine_Cats_document\11.13 生产文件画路径\11.13 生产文件画路径\未制作\拼版\2XL.psd'),
    ROOT / 'src' / 'plugin-service' / 'local_data' / 'psd-sources' / 'a9a4d8a6ad49465981e2a98c1a24f0db.psd',
]
OUT = ROOT / 'reviews' / '2026-12-01-corner-anchors' / 'regression.json'
PAD = 8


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
    info = {}
    for layer, alpha, pixels, opaque in alpha_layers(psd, min_piece):
        prepared, _ = cf.prepare_pattern_alpha(alpha, pixels[:, :, :3])
        crops = pi._merged_piece_alphas(prepared, min_piece)
        if len(crops) > 1:
            for index, (crop, x0, y0) in enumerate(crops, 1):
                info[f'{layer.name}-{index}'] = dict(
                    white=opaque[y0:y0 + crop.shape[0], x0:x0 + crop.shape[1]],
                    x0=x0, y0=y0, left=layer.left, top=layer.top)
        else:
            x, y, bw, bh = cv2.boundingRect((np.asarray(alpha) > 127).astype(np.uint8))
            if not bw:
                continue
            x0, y0 = max(0, x - pi.FIT_PAD), max(0, y - pi.FIT_PAD)
            x1 = min(alpha.shape[1], x + bw + pi.FIT_PAD)
            y1 = min(alpha.shape[0], y + bh + pi.FIT_PAD)
            info[layer.name] = dict(white=opaque[y0:y1, x0:x1],
                                    x0=x0, y0=y0, left=layer.left, top=layer.top)
    return info


def inverse(nodes, sx, sy, entry):
    return [[n[0] / sx - entry['x0'] - entry['left'],
             n[1] / sy - entry['y0'] - entry['top'],
             n[2] / sx - entry['x0'] - entry['left'],
             n[3] / sy - entry['y0'] - entry['top'],
             n[4] / sx - entry['x0'] - entry['left'],
             n[5] / sy - entry['y0'] - entry['top']] for n in nodes]


def straight_stairs(path):
    anchors = np.asarray([node[:2] for node in path], float)
    count = len(anchors)
    if count < 4:
        return 0
    corners = []
    for index in range(count):
        prev = anchors[index] - anchors[index - 1]
        nxt = anchors[(index + 1) % count] - anchors[index]
        denom = float(np.linalg.norm(prev) * np.linalg.norm(nxt))
        if denom > 1e-6 and float(prev @ nxt) / denom < 0.5:
            corners.append(index)
    if len(corners) < 2:
        return 0
    stairs = 0
    order = corners + [corners[0]]
    for start, end in zip(order, order[1:]):
        indexes = []
        cursor = start
        while True:
            indexes.append(cursor)
            if cursor == end:
                break
            cursor = (cursor + 1) % count
            if len(indexes) > count:
                break
        edge = anchors[indexes]
        if len(edge) < 3:
            continue
        chord = edge[-1] - edge[0]
        length = float(np.linalg.norm(chord))
        if length < 30:
            continue
        bulge = np.abs(chord[0] * (edge[:, 1] - edge[0, 1]) - chord[1] * (edge[:, 0] - edge[0, 0])) / length
        if float(bulge.max()) > 0.85:
            continue
        step = np.abs(np.diff(edge, axis=0))
        if np.any((step >= 0.45) & (step <= 0.55)):
            stairs += 1
    return stairs


def measure(rec, psd):
    w, h = psd.size
    sx, sy = rec['width'] / w, rec['height'] / h
    min_piece = max(256, int(w * h * .0008))
    info = piece_info(psd, min_piece)
    result = dict(anchors=0, duplicates=0, near=0, half_steps=0, stair_edges=0,
                  anchor_out_gt_0_5=0, pen_out_gt_1=0, outside_max=0., pen_out_max=0.,
                  regions=len(rec['regions']))
    for region in rec['regions']:
        name = region['name']
        if region.get('source') != 'alpha' or name not in info:
            continue
        entry = info[name]
        binary = np.ascontiguousarray((np.asarray(entry['white']) > 0).astype(np.uint8) * 255)
        pb = np.pad(binary, PAD)
        outside = cv2.distanceTransform(255 - pb, cv2.DIST_L2, cv2.DIST_MASK_PRECISE)
        for path in [inverse(p, sx, sy, entry) for p in region['paths']]:
            nodes = np.asarray(path, float)
            a = nodes[:, :2]
            result['anchors'] += len(a)
            result['stair_edges'] += straight_stairs(path)
            if len(a) >= 3:
                gaps = np.linalg.norm(np.roll(a, -1, axis=0) - a, axis=1)
                result['duplicates'] += int(np.count_nonzero(gaps < 0.5))
                result['near'] += int(np.count_nonzero(gaps < 2.0))
                steps = np.abs(np.diff(np.r_[a, a[:1]], axis=0))
                result['half_steps'] += int(np.count_nonzero(np.any((steps >= 0.45) & (steps <= 0.55), axis=1)))
            for point in a + PAD:
                d = cf._sample_outside(outside, point)
                if d > 0.5:
                    result['anchor_out_gt_0_5'] += 1
                result['outside_max'] = max(result['outside_max'], min(d, 1e6))
            for index, node in enumerate(nodes):
                nxt = nodes[(index + 1) % len(nodes)]
                p0, p1, p2, p3 = node[:2], node[4:6], nxt[2:4], nxt[:2]
                for t in np.linspace(0, 1, 24, endpoint=False):
                    u = 1 - t
                    point = u ** 3 * p0 + 3 * u * u * t * p1 + 3 * u * t * t * p2 + t ** 3 * p3
                    d = cf._sample_outside(outside, point + PAD)
                    if d > 1.:
                        result['pen_out_gt_1'] += 1
                    result['pen_out_max'] = max(result['pen_out_max'], min(d, 100.))
    result['outside_max'] = round(result['outside_max'], 2)
    result['pen_out_max'] = round(result['pen_out_max'], 2)
    return result


def main():
    original = pi.reinforce_corner_anchors
    out = {}
    for tag, disabled in (('before', True), ('after', False)):
        pi.reinforce_corner_anchors = (lambda paths, white: paths) if disabled else original
        per_file = {}
        for path in FILES:
            if not path.is_file():
                continue
            with path.open('rb') as stream:
                rec = read_regions(stream)
            psd = open_psd(path)
            m = measure(rec, psd)
            per_file[path.name] = m
            print(tag, path.name, json.dumps(m, ensure_ascii=False), flush=True)
        out[tag] = per_file
    pi.reinforce_corner_anchors = original
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding='utf-8')
    print('WROTE', OUT, flush=True)


if __name__ == '__main__':
    main()
