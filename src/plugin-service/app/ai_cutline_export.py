import os
from pathlib import Path
from tempfile import NamedTemporaryFile

import numpy as np
from psd_tools import PSDImage

from app.ai_cutline import match_dh1036
from app.psd_export import annotate_psd
from app.reference import layer_paths


def _front_layer_index(psd_path: Path) -> int:
    psd = PSDImage.open(psd_path)
    matches = [
        index
        for index, layer in enumerate(psd.descendants())
        if layer.kind == "pixel" and layer.name == "前片"
    ]
    if len(matches) != 1:
        raise ValueError(f"expected one pixel layer named 前片, found {len(matches)}")
    return matches[0]


def _verify_export(output_path: Path, expected: dict[str, list]) -> dict[str, dict]:
    psd = PSDImage.open(output_path)
    named = {layer.name: layer for layer in psd.descendants()}
    verification = {}
    for piece_id, expected_points in expected.items():
        layer = named.get(piece_id)
        if layer is None or not layer.has_vector_mask():
            raise ValueError(f"exported vector mask is missing: {piece_id}")
        paths = layer_paths(layer, psd.size)
        if len(paths) != 1:
            raise ValueError(f"expected one exported path for {piece_id}, found {len(paths)}")
        actual = np.asarray(paths[0], dtype=np.float64)[:, :2]
        wanted = np.asarray(expected_points, dtype=np.float64)
        if actual.shape != wanted.shape:
            raise ValueError(
                f"anchor count mismatch for {piece_id}: expected {len(wanted)}, found {len(actual)}"
            )
        maximum = float(np.linalg.norm(actual - wanted, axis=1).max(initial=0.0))
        if maximum > 1.0:
            raise ValueError(f"anchor round-trip error for {piece_id}: {maximum:.6f}px")
        verification[piece_id] = {
            "anchor_count": int(len(actual)),
            "max_error_px": maximum,
        }
    return verification


def export_dh1036(ai_path: Path, source_psd_path: Path, output_psd_path: Path) -> dict:
    ai_path = Path(ai_path)
    source_psd_path = Path(source_psd_path)
    output_psd_path = Path(output_psd_path)
    matched = match_dh1036(ai_path, source_psd_path)
    work_size = tuple(matched["document_size_px"])
    if work_size != (12598, 7049):
        raise ValueError(f"unexpected DH1036 document size: {work_size}")

    layer_index = _front_layer_index(source_psd_path)
    expected = {piece["id"]: piece["cutline_points_px"] for piece in matched["pieces"]}
    if list(expected) != ["body-1", "body-2", "strip-1", "strip-2", "strip-3"]:
        raise ValueError(f"unexpected DH1036 pieces: {list(expected)}")
    pieces = [
        {
            "name": piece_id,
            "sourceLayerIndex": layer_index,
            "paths": [points],
        }
        for piece_id, points in expected.items()
    ]
    payload = annotate_psd(source_psd_path, pieces, work_size, [layer_index])
    output_psd_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = None
    try:
        with NamedTemporaryFile(
            dir=output_psd_path.parent,
            prefix=f".{output_psd_path.stem}-",
            suffix=output_psd_path.suffix,
            delete=False,
        ) as temporary:
            temporary.write(payload)
            temporary_path = Path(temporary.name)
        verification = _verify_export(temporary_path, expected)
        os.replace(temporary_path, output_psd_path)
        temporary_path = None
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)
    return {
        "output_path": str(output_psd_path),
        "document_size_px": list(work_size),
        "layer_index": layer_index,
        "pieces": verification,
    }
