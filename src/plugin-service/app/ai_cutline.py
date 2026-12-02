"""Offline matching of Corel-exported Illustrator cut lines to PSD pieces.

This module intentionally supports only the closed polyline representation used by
the DH1036 sample.  It does not import Bézier paths or call the PSD mask fitting
pipeline.
"""

from __future__ import annotations

import re
import zlib
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
from psd_tools import PSDImage


@dataclass(frozen=True)
class LinePair:
    inner: np.ndarray
    outer: np.ndarray


def read_closed_polylines(path: Path) -> list[np.ndarray]:
    data = path.read_bytes()
    marker = b"/Filter [/ASCIIHexDecode /FlateDecode ]"
    marker_at = data.find(marker)
    if marker_at < 0:
        raise ValueError("Illustrator private ASCIIHex/Flate stream was not found")
    stream_at = data.find(b"stream", marker_at)
    start = data.find(b"\n", stream_at) + 1
    end = data.find(b"endstream", start)
    if stream_at < 0 or start <= 0 or end < 0:
        raise ValueError("Illustrator private stream is incomplete")
    encoded = re.sub(rb"\s+", b"", data[start:end].strip().rstrip(b">"))
    if len(encoded) % 2:
        encoded = encoded[:-1]
    postscript = zlib.decompress(bytes.fromhex(encoded.decode("ascii"))).decode("latin1")
    if "%%EndSetup" in postscript:
        postscript = postscript.split("%%EndSetup", 1)[1]

    paths: list[np.ndarray] = []
    current: list[tuple[float, float]] = []
    for raw_line in postscript.splitlines():
        fields = raw_line.strip().split()
        if not fields or fields[0].startswith("%"):
            continue
        operator = fields[-1]
        if operator == "m" and len(fields) == 3:
            current = [(float(fields[0]), float(fields[1]))]
        elif operator == "L" and len(fields) == 3 and current:
            current.append((float(fields[0]), float(fields[1])))
        elif operator == "s":
            if len(current) >= 4:
                paths.append(np.asarray(current, dtype=np.float64))
            current = []
    if not paths:
        raise ValueError("Illustrator private stream contains no closed polylines")
    return paths


def _rect_dimensions(points: np.ndarray) -> tuple[float, float]:
    (_, _), (width, height), _ = cv2.minAreaRect(points.astype(np.float32))
    return tuple(sorted((abs(float(width)), abs(float(height)))))


def _area(points: np.ndarray) -> float:
    return abs(float(cv2.contourArea(points.astype(np.float32))))


def classify_ai_paths(paths: list[np.ndarray]) -> tuple[list[LinePair], list[np.ndarray]]:
    bodies = [points for points in paths if len(points) >= 300]
    unused = set(range(len(bodies)))
    pairs: list[LinePair] = []
    centers = [points.mean(axis=0) for points in bodies]
    while unused:
        index = min(unused)
        neighbors = [
            other for other in unused if other != index
            and float(np.linalg.norm(centers[index] - centers[other])) < 30.0
        ]
        if len(neighbors) != 1:
            raise ValueError(f"body line {index} has {len(neighbors)} center-near siblings")
        other = neighbors[0]
        first, second = bodies[index], bodies[other]
        inner, outer = sorted((first, second), key=_area)
        pairs.append(LinePair(inner=inner, outer=outer))
        unused.remove(index)
        unused.remove(other)

    strips = []
    for points in paths:
        short, long = _rect_dimensions(points)
        if long / max(short, 1e-9) > 8.0:
            strips.append(points)
    return pairs, strips


def read_white_pieces(path: Path) -> tuple[list[dict], tuple[int, int]]:
    psd = PSDImage.open(path)
    layers = [layer for layer in psd.descendants() if layer.kind == "pixel" and layer.name == "前片"]
    if len(layers) != 1:
        raise ValueError(f"expected one pixel layer named 前片, found {len(layers)}")
    rgba = np.asarray(layers[0].topil().convert("RGBA"))
    white = ((rgba[:, :, 3] > 127) & (rgba[:, :, :3].min(axis=2) > 220)).astype(np.uint8)
    count, labels, stats, _ = cv2.connectedComponentsWithStats(white, 8)
    pieces: list[dict] = []
    for label in range(1, count):
        x, y, width, height, area = map(int, stats[label])
        fill = area / max(1, width * height)
        if area < 1_000_000 or fill < 0.4:
            continue
        role = "strip" if max(width, height) / min(width, height) > 8.0 else "body"
        pieces.append({
            "role": role,
            "bbox": (x, y, width, height),
            "area": area,
            "fill": fill,
            "mask": labels[y:y + height, x:x + width] == label,
            "layer_offset": (int(layers[0].left), int(layers[0].top)),
        })
    return pieces, (psd.width, psd.height)


def _edge_distance(mask: np.ndarray) -> np.ndarray:
    edge = cv2.dilate(mask.astype(np.uint8), np.ones((3, 3), np.uint8), 1) ^ mask.astype(np.uint8)
    return cv2.distanceTransform(np.where(edge > 0, 0, 255).astype(np.uint8), cv2.DIST_L2, 3)


def _fit_inner(points: np.ndarray, mask: np.ndarray) -> dict | None:
    contours, _ = cv2.findContours(mask.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    target = max(contours, key=cv2.contourArea)[:, 0, :].astype(np.float32)
    target_box = cv2.boxPoints(cv2.minAreaRect(target))
    distance = _edge_distance(mask)
    height, width = mask.shape
    best = None
    for mirror in (False, True):
        source = points.copy()
        if mirror:
            source[:, 0] *= -1
        source_box = cv2.boxPoints(cv2.minAreaRect(source.astype(np.float32)))
        for turn in range(4):
            matrix, _ = cv2.estimateAffinePartial2D(np.roll(source_box, turn, axis=0), target_box)
            if matrix is None:
                continue
            placed = cv2.transform(source.astype(np.float32)[:, None, :], matrix)[:, 0, :]
            ix, iy = np.rint(placed[:, 0]).astype(int), np.rint(placed[:, 1]).astype(int)
            covered = (ix >= 1) & (ix < width - 1) & (iy >= 1) & (iy < height - 1)
            if covered.mean() < 0.99:
                continue
            values = distance[iy[covered], ix[covered]]
            trial = {
                "matrix": matrix,
                "mirror": mirror,
                "median": float(np.median(values)),
                "maximum": float(values.max()),
                "covered": float(covered.mean()),
            }
            if best is None or (trial["median"], trial["maximum"]) < (best["median"], best["maximum"]):
                best = trial
    return best


def _transform(points: np.ndarray, fit: dict) -> np.ndarray:
    source = points.copy()
    if fit["mirror"]:
        source[:, 0] *= -1
    return cv2.transform(source.astype(np.float32)[:, None, :], fit["matrix"])[:, 0, :]


def _measure(points: np.ndarray, mask: np.ndarray) -> dict:
    distance = _edge_distance(mask)
    height, width = mask.shape
    ix, iy = np.rint(points[:, 0]).astype(int), np.rint(points[:, 1]).astype(int)
    covered = (ix >= 0) & (ix < width) & (iy >= 0) & (iy < height)
    values = distance[iy[covered], ix[covered]]
    outside = ~mask[iy[covered], ix[covered]]
    return {
        "median": float(np.median(values)),
        "p95": float(np.quantile(values, 0.95)),
        "maximum": float(values.max()),
        "outside_fraction": float(outside.mean()),
        "covered": float(covered.mean()),
    }


def match_dh1036(ai_path: Path, psd_path: Path) -> dict:
    paths = read_closed_polylines(ai_path)
    body_pairs, strip_paths = classify_ai_paths(paths)
    pieces, document_size = read_white_pieces(psd_path)
    body_pieces = [piece for piece in pieces if piece["role"] == "body"]
    strip_pieces = [piece for piece in pieces if piece["role"] == "strip"]
    if len(body_pieces) != 2 or len(strip_pieces) != 3:
        raise ValueError(f"production pieces: {len(body_pieces)} body, {len(strip_pieces)} strip")
    if len(body_pairs) != 14:
        raise ValueError(f"expected 14 body line pairs (2 pieces x 7 sizes), found {len(body_pairs)}")

    results: list[dict] = []
    used_pairs: set[int] = set()
    scales: list[float] = []
    for piece_number, piece in enumerate(body_pieces, 1):
        pad = 160
        mask = np.pad(piece["mask"], pad)
        candidates = []
        for pair_number, pair in enumerate(body_pairs):
            fit = _fit_inner(pair.inner, mask)
            if fit is not None:
                candidates.append((fit["median"], fit["maximum"], pair_number, pair, fit))
        candidates.sort(key=lambda item: item[:2])
        if not candidates or candidates[0][0] > 2.0:
            best = None if not candidates else candidates[0][:2]
            raise ValueError(f"body {piece_number} has no acceptable inner-line match; best={best}")
        _, _, pair_number, pair, fit = candidates[0]
        if pair_number in used_pairs:
            raise ValueError(f"body pair {pair_number} matched more than one PSD body")
        used_pairs.add(pair_number)
        inner = _transform(pair.inner, fit)
        outer = _transform(pair.outer, fit)
        inner_metrics = _measure(inner, mask)
        outer_metrics = _measure(outer, mask)
        x, y, _, _ = piece["bbox"]
        layer_x, layer_y = piece["layer_offset"]
        document_outer = outer + np.asarray((x + layer_x - pad, y + layer_y - pad))
        scale = float(np.hypot(fit["matrix"][0, 0], fit["matrix"][1, 0]))
        scales.append(scale)
        results.append({
            "id": f"body-{piece_number}",
            "role": "body",
            "pair_index": pair_number,
            "inner_median_px": round(inner_metrics["median"], 3),
            "inner_max_px": round(inner_metrics["maximum"], 3),
            "outer_median_px": round(outer_metrics["median"], 3),
            "outer_p95_px": round(outer_metrics["p95"], 3),
            "outer_max_px": round(outer_metrics["maximum"], 3),
            "outside_fraction": round(outer_metrics["outside_fraction"], 6),
            "covered": round(outer_metrics["covered"], 6),
            "scale_px_per_pt": round(scale, 6),
            "inner_points": int(len(pair.inner)),
            "outer_points": int(len(pair.outer)),
            "cutline_points_px": np.round(document_outer, 3).tolist(),
        })

    scale = float(np.median(scales))
    long_strip = max(strip_paths, key=lambda points: _rect_dimensions(points)[1])
    short_pt, long_pt = _rect_dimensions(long_strip)
    all_lengths = sorted({_rect_dimensions(points)[1] for points in strip_paths})
    shorter_lengths = [length for length in all_lengths if length < long_pt - 1.0]
    if not shorter_lengths:
        raise ValueError("could not find the shorter positioning strip")
    positioning_length_pt = max(shorter_lengths)
    extension_mm = (long_pt - positioning_length_pt) / 2.0 * 25.4 / 72.0
    for piece_number, piece in enumerate(strip_pieces, 1):
        source_rect = cv2.minAreaRect(long_strip.astype(np.float32))
        source_center = np.asarray(source_rect[0])
        source_box = cv2.boxPoints(source_rect)
        source_edges = np.roll(source_box, -1, axis=0) - source_box
        source_vector = source_edges[int(np.argmax(np.linalg.norm(source_edges, axis=1)))]
        source_angle = float(np.arctan2(source_vector[1], source_vector[0]))
        pad = 160
        target_mask = np.pad(piece["mask"], pad)
        target_contours, _ = cv2.findContours(target_mask.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        target_box = cv2.boxPoints(cv2.minAreaRect(max(target_contours, key=cv2.contourArea)))
        target_edges = np.roll(target_box, -1, axis=0) - target_box
        target_vector = target_edges[int(np.argmax(np.linalg.norm(target_edges, axis=1)))]
        target_angle = float(np.arctan2(target_vector[1], target_vector[0]))
        angle = target_angle - source_angle
        rotation = np.asarray(((np.cos(angle), -np.sin(angle)), (np.sin(angle), np.cos(angle))))
        target_center = target_box.mean(axis=0)
        placed = (long_strip - source_center) @ rotation.T * scale + target_center
        strip_metrics = _measure(placed, target_mask)
        placed_box = (source_box - source_center) @ rotation.T * scale + target_center
        edge_vectors = np.roll(placed_box, -1, axis=0) - placed_box
        long_edge_indexes = np.argsort(np.linalg.norm(edge_vectors, axis=1))[-2:]
        long_edge_samples = np.concatenate([
            placed_box[index] + np.linspace(0.0, 1.0, 401)[:, None] * edge_vectors[index]
            for index in long_edge_indexes
        ])
        long_edge_metrics = _measure(long_edge_samples, target_mask)
        x, y, _, _ = piece["bbox"]
        layer_x, layer_y = piece["layer_offset"]
        document_strip = placed + np.asarray((x + layer_x - pad, y + layer_y - pad))
        results.append({
            "id": f"strip-{piece_number}",
            "role": "strip",
            "inner_median_px": None,
            "outer_median_px": round(strip_metrics["median"], 3),
            "outer_p95_px": round(strip_metrics["p95"], 3),
            "outer_max_px": round(strip_metrics["maximum"], 3),
            "outside_fraction": round(strip_metrics["outside_fraction"], 6),
            "covered": round(strip_metrics["covered"], 6),
            "ai_length_pt": round(long_pt, 3),
            "ai_width_pt": round(short_pt, 3),
            "end_extension_mm": [round(extension_mm, 3), round(extension_mm, 3)],
            "long_edge_median_px": round(long_edge_metrics["median"], 3),
            "long_edge_p95_px": round(long_edge_metrics["p95"], 3),
            "scale_px_per_pt": round(scale, 6),
            "cutline_points_px": np.round(document_strip, 3).tolist(),
        })

    return {
        "sample": "DH1036",
        "document_size_px": list(document_size),
        "ai": {"closed_paths": len(paths), "body_pairs": len(body_pairs), "strip_candidates": len(strip_paths)},
        "psd": {"body_count": len(body_pieces), "strip_count": len(strip_pieces)},
        "pieces": results,
    }
