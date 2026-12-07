"""Real 5XL notch-crossing invariant, including before fold-back cleanup."""
import json
import os
import unittest
from pathlib import Path
from unittest.mock import patch

import cv2
import numpy as np

from app import curve_fit
from app.psd_export import read_piece_paths
from app.psd_import import open_psd, read_regions

ARTIFACTS = Path(__file__).resolve().parents[3] / "output/tests/artifacts"
ARCHIVE = ARTIFACTS / "data/2026-12-06-5XL-after-tangle-fix.psd"
SOURCE = Path(os.environ.get(
    "PSD_NOTCH_SOURCE",
    r"E:\Nine_Cats_document\11.27 生产文件画路径\11.27 生产文件画路径"
    r"\4. 8831\款式1-1792648484524466607\未制作\5XL.psd",
))
EVIDENCE = ARTIFACTS / "data/2026-12-07-notch-crossing-invariant.json"
RENDER = ARTIFACTS / "renders/2026-12-07-rsleeve-fill1-14x.png"
MAX_DEPTH = 2.5


def _samples(paths):
    chord_samples = []
    curve_samples = []
    for path in paths:
        for first, last in zip(path, np.roll(path, -1, axis=0)):
            t = np.linspace(0, 1, 41, endpoint=False)[:, None]
            chord_samples.append(first[:2] + (last[:2] - first[:2]) * t)
            curve_samples.append(curve_fit._seg_samples(first, last)[:-1])
    return tuple(np.concatenate(values) if values else np.empty((0, 2))
                 for values in (chord_samples, curve_samples))


def _measure_piece(layer, paths):
    rgba = np.asarray(layer.topil().convert("RGBA"))
    solid = rgba[:, :, 3] > 127
    binary = np.ascontiguousarray(solid, np.uint8) * 255
    fill = (curve_fit._bridge_small_edge_notches(binary) > 127) & ~solid
    components, labels, stats, _ = cv2.connectedComponentsWithStats(
        fill.astype(np.uint8), connectivity=8)
    row = {"piece": layer.name, "anchor_count": sum(map(len, paths)), "fills": []}
    if components == 1:
        return row, None

    # Distance inside the filled component to a non-fill pixel centre. The
    # zero padding supplies background for components that touch a crop edge.
    depth = cv2.distanceTransform(np.pad(fill.astype(np.uint8), 1),
                                  cv2.DIST_L2, cv2.DIST_MASK_PRECISE)[1:-1, 1:-1]
    anchors = np.concatenate([path[:, :2] for path in paths]) if paths else np.empty((0, 2))
    chord, curve = _samples(paths)
    h, w = fill.shape

    def labels_and_depth(points):
        x, y = np.rint(points).astype(int).T
        inside = (0 <= x) & (x < w) & (0 <= y) & (y < h)
        x, y = x[inside], y[inside]
        return labels[y, x], depth[y, x]

    anchor_components, _ = labels_and_depth(anchors)
    chord_components, chord_depth = labels_and_depth(chord)
    curve_components, curve_depth = labels_and_depth(curve)
    for index in range(1, components):
        in_chord = chord_components == index
        in_curve = curve_components == index
        row["fills"].append({
            "fill": index, "bbox_xywh": [int(v) for v in stats[index, :4]],
            "area_px": int(stats[index, cv2.CC_STAT_AREA]),
            "anchors_inside": int(np.count_nonzero(anchor_components == index)),
            "chord_samples_inside": int(np.count_nonzero(in_chord)),
            "chord_max_depth_px": float(chord_depth[in_chord].max(initial=0)),
            "curve_samples_inside": int(np.count_nonzero(in_curve)),
            "curve_max_depth_px": float(curve_depth[in_curve].max(initial=0)),
        })
    return row, (solid, labels, paths)


def _summarize(rows):
    fills = [f for row in rows for f in row["fills"]]
    return {
        "pieces": rows, "layer_entries": len(rows),
        "outline_pieces": sum(row["anchor_count"] > 0 for row in rows),
        "anchors_inside": sum(f["anchors_inside"] for f in fills),
        "chord_samples_inside": sum(f["chord_samples_inside"] for f in fills),
        "curve_samples_inside": sum(f["curve_samples_inside"] for f in fills),
        "max_depth_px": max(max(f["chord_max_depth_px"], f["curve_max_depth_px"]) for f in fills),
    }


def _live(psd, imported):
    scale = np.asarray([imported["width"], imported["height"]]) / imported["original_size"]
    layers = list(psd.descendants())
    rows = []
    for region in imported["regions"]:
        if region["source"] != "alpha" or "5XL" not in region["name"]:
            continue
        layer = layers[region["layer_index"]]
        origin = np.tile([layer.left, layer.top], 3)
        paths = [np.asarray(path) / np.tile(scale, 3) - origin for path in region["paths"]]
        row, _ = _measure_piece(layer, paths)
        rows.append(row)
    return _summarize(rows)


def _archived():
    psd = open_psd(ARCHIVE)
    rows = []
    names = set()
    for layer in psd.descendants():
        name = layer.name
        if layer.is_group() or "5XL" not in name or "路径" in name or name in names:
            continue
        names.add(name)
        origin = np.tile([layer.left, layer.top], 3)
        paths = [np.asarray(path) - origin for path in read_piece_paths(psd, name)]
        row, geometry = _measure_piece(layer, paths)
        rows.append(row)
        if name == "右袖-5XL":
            _render_first_fill(row["fills"][0], *geometry)
    return _summarize(rows)


def _render_first_fill(fill, solid, labels, paths):
    zoom = 14
    x, y, w, h = fill["bbox_xywh"]
    x0, y0 = max(0, x - 12), max(0, y - 10)
    x1, y1 = min(solid.shape[1], x + w + 12), min(solid.shape[0], y + h + 10)
    cropped = solid[y0:y1, x0:x1]
    image = np.full((*cropped.shape, 3), (38, 35, 32), np.uint8)
    image[cropped] = (230, 238, 241)
    image[labels[y0:y1, x0:x1] == fill["fill"]] = (37, 156, 239)
    image = cv2.resize(image, None, fx=zoom, fy=zoom, interpolation=cv2.INTER_NEAREST)
    origin = np.asarray([x0, y0])
    for path in paths:
        for first, last in zip(path, np.roll(path, -1, axis=0)):
            points = np.rint((curve_fit._seg_samples(first, last) - origin + 0.5) * zoom)
            cv2.polylines(image, [points.astype(np.int32)], False, (201, 88, 14), 3, cv2.LINE_AA)
    RENDER.parent.mkdir(parents=True, exist_ok=True)
    if not cv2.imwrite(str(RENDER), image):
        raise OSError(f"Could not write {RENDER}")


@unittest.skipUnless(SOURCE.is_file() and ARCHIVE.is_file(), "5XL source or archived export unavailable")
class NotchCrossingInvariantTest(unittest.TestCase):
    def test_notch_crossing_with_and_without_stage_c(self):
        psd = open_psd(SOURCE)
        with SOURCE.open("rb") as stream:
            final = _live(psd, read_regions(stream))
        with patch.object(curve_fit, "_untangle_foldbacks", side_effect=lambda nodes, *_: nodes) as disabled:
            with SOURCE.open("rb") as stream:
                without_cleanup = _live(psd, read_regions(stream))
        archived = _archived()
        evidence = {
            "depth_limit_px": MAX_DEPTH,
            "depth_metric": "Distance from sampled fill pixel centre to nearest non-fill pixel centre",
            "final": final, "without_stage_c": without_cleanup,
            "stage_c_disabled_calls": disabled.call_count, "archived_export": archived,
            "zoom": {"scale": 14, "piece": "右袖-5XL", "fill": 1, "image": str(RENDER)},
        }
        EVIDENCE.parent.mkdir(parents=True, exist_ok=True)
        EVIDENCE.write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        self.assertGreater(disabled.call_count, 0)
        for label, result in (("final", final), ("without Stage C", without_cleanup),
                              ("archived export", archived)):
            with self.subTest(version=label):
                self.assertEqual(result["outline_pieces"], 10)
                self.assertEqual(result["anchors_inside"], 0)
                self.assertLessEqual(result["max_depth_px"], MAX_DEPTH)
                self.assertGreater(result["chord_samples_inside"], 0)
        right = next(row for row in archived["pieces"] if row["piece"] == "右袖-5XL")
        self.assertEqual(right["fills"][0]["bbox_xywh"][2:], [4, 24])
        self.assertEqual(right["fills"][0]["area_px"], 56)


if __name__ == "__main__":
    unittest.main()
