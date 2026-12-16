"""Headless single-file PSD cut for Electron local batch (no preview / base64)."""
from __future__ import annotations

import hashlib
import json
import os
import sys
import tempfile
import time
from pathlib import Path


OUTPUT_DIR_NAME = "工具制作"
STAGES = ("reading", "extracting", "writing", "verifying")


def _emit(event: dict) -> None:
    sys.stdout.write(json.dumps(event, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def region_fingerprint(result: dict) -> dict:
    regions = []
    for region in result["regions"]:
        regions.append(
            {
                "name": region["name"],
                "layer_index": region["layer_index"],
                "origin": region.get("origin"),
                "path_count": len(region["paths"]),
                "node_counts": [len(curve) for curve in region["paths"]],
                "anchors": [
                    [[round(float(v), 4) for v in node] for node in curve]
                    for curve in region["paths"]
                ],
            }
        )
    return {
        "width": result["width"],
        "height": result["height"],
        "original_size": list(result["original_size"]),
        "resized": bool(result["resized"]),
        "region_count": len(result["regions"]),
        "regions": regions,
        "notch_count": result.get("notch_count", 0),
    }


def extract_for_export(source_path: Path, *, include_preview: bool = False) -> dict:
    """Reuse read_regions geometry; optionally skip preview encode for batch."""
    from app.psd_import import read_regions

    with source_path.open("rb") as stream:
        return read_regions(stream, include_preview=include_preview)


def pieces_from_regions(result: dict) -> list:
    return [
        {
            "name": region["name"],
            "sourceLayerIndex": region["layer_index"],
            "paths": region["paths"],
        }
        for region in result["regions"]
    ]


def file_sha256(path: Path, chunk: int = 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while True:
            data = stream.read(chunk)
            if not data:
                break
            digest.update(data)
    return digest.hexdigest()


def unique_destination(directory: Path, relative: Path) -> Path:
    """Prefer original name; append ' (n)' before extension when the target exists."""
    directory.mkdir(parents=True, exist_ok=True)
    candidate = directory / relative
    candidate.parent.mkdir(parents=True, exist_ok=True)
    if not candidate.exists():
        return candidate
    stem = relative.stem
    suffix = relative.suffix
    parent = relative.parent
    n = 1
    while True:
        name = f"{stem} ({n}){suffix}"
        candidate = directory / parent / name
        if not candidate.exists():
            return candidate
        n += 1


def publish_exclusive(temp_path: Path, final_path: Path) -> Path:
    """Publish temp → final without overwriting an existing file (O_CREAT|O_EXCL)."""
    final_path.parent.mkdir(parents=True, exist_ok=True)
    flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY
    if hasattr(os, "O_BINARY"):
        flags |= os.O_BINARY
    fd = os.open(str(final_path), flags, 0o644)
    try:
        with os.fdopen(fd, "wb") as dest, temp_path.open("rb") as src:
            while True:
                chunk = src.read(1024 * 1024)
                if not chunk:
                    break
                dest.write(chunk)
            dest.flush()
            os.fsync(dest.fileno())
    except Exception:
        try:
            final_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise
    return final_path


def publish_with_rename_guard(temp_path: Path, preferred: Path) -> Path:
    """Pick a non-existing name under preferred's parent, then exclusive-publish."""
    base_dir = preferred.parent
    n = 0
    while True:
        target = preferred if n == 0 else base_dir / f"{preferred.stem} ({n}){preferred.suffix}"
        if target.exists():
            n += 1
            continue
        try:
            return publish_exclusive(temp_path, target)
        except FileExistsError:
            n += 1


def _source_layers(doc, layers):
    """Include parent identity: a move out of a group can preserve flat order."""
    from psd_tools.constants import Tag

    indexes = {id(doc): -1}
    result = []
    for index, layer in enumerate(layers):
        indexes[id(layer)] = index
        masks = tuple(
            hashlib.sha256(layer.tagged_blocks[tag].tobytes()).digest()
            for tag in (Tag.VECTOR_MASK_SETTING1, Tag.VECTOR_MASK_SETTING2)
            if tag in layer.tagged_blocks
        )
        result.append((layer.name, layer.kind, indexes[id(layer.parent)], layer.visible, masks))
    return result


def _path_resources(doc):
    from psd_tools.constants import Resource

    return {
        key: item for key, item in doc.image_resources.items()
        if 2000 <= key <= 3000 or key == Resource.WORKING_PATH
    }


def _expected_vectors(source: Path, imported: dict):
    """Freeze the unrounded input before the writer can mutate its pieces."""
    from app.psd_export import CARRIER_SUFFIX, PATH_SLOTS, _ascii_slug, parse_path_resource
    from app.psd_import import open_psd

    doc = open_psd(source)
    layers = _source_layers(doc, doc.descendants())
    preserved = {
        key: hashlib.sha256(item.tobytes()).digest()
        for key, item in _path_resources(doc).items()
        if key not in PATH_SLOTS or not parse_path_resource(item.name)
    }
    slots = iter(slot for slot in PATH_SLOTS if slot not in preserved)
    groups = {}
    for region in imported["regions"]:
        groups.setdefault(region["layer_index"], []).append(region)

    # PSD stores normalized Y,X in signed 8.24, truncating towards zero.
    # Work and original dimensions cancel independently on each axis.
    w, h = imported["width"], imported["height"]

    def fixed(node):
        x, y = node[:2]
        ix, iy, ox, oy = node[2:] if len(node) == 6 else (x, y, x, y)
        return tuple(int(v * (1 << 24)) for v in (iy/h, ix/w, y/h, x/w, oy/h, ox/w))

    additions = []
    resources = {}
    ordinal = 0
    for index, regions in groups.items():
        parent = -1
        if len(regions) > 1:
            parent = len(layers) + len(additions)
            additions.append(("裁片路径", -1, None, None))
        for region in regions:
            name = region["name"] or (layers[index][0] if parent == -1 else "裁片")
            if parent == -1 and name != layers[index][0]:
                layers[index] = (name[:255], *layers[index][1:])
            paths = tuple(tuple(fixed(node) for node in ring) for ring in region["paths"])
            # Keep raw identity independent of both writer naming functions.
            suffix = f" · L{index}{CARRIER_SUFFIX}"
            base = (name or "裁片")[:255 - len(suffix)]
            additions.append((base + suffix, parent, (base, index), paths))
            ordinal += 1
            slot = next(slots, None)
            if slot is not None:
                slug = _ascii_slug(name)
                label = f"Cut {ordinal:03d} | {slug} | layer {index}"
                resources[slot] = (label, (ordinal, slug, index), paths)
    return layers, additions, preserved, resources


def _verify_path(path, expected, label):
    from psd_tools.psd.vector import ClosedKnotUnlinked, ClosedPath, InitialFillRule, PathFillRule

    if (not path or len(path) != len(expected) + 2 or not isinstance(path[0], PathFillRule)
            or not isinstance(path[1], InitialFillRule) or path[1].value != 0):
        raise ValueError(f"{label} 路径记录不一致")
    for i, ring in enumerate(expected):
        curve = path[i + 2]
        if (not isinstance(curve, ClosedPath) or curve.operation != 0 or curve.index != i
                or len(curve) != len(ring) or len(ring) < 3):
            raise ValueError(f"{label} 第 {i + 1} 环闭合、操作或节点数不一致")
        for j, (knot, wanted) in enumerate(zip(curve, ring)):
            if not isinstance(knot, ClosedKnotUnlinked):
                raise ValueError(f"{label} 闭合节点类型不一致")
            coords = knot.preceding + knot.anchor + knot.leaving
            if tuple(v * (1 << 24) for v in coords) != wanted:
                raise ValueError(f"{label} 第 {i + 1} 环节点 {j + 1} 锚点或控制柄不一致")


def _verify_vectors(output_path: Path, vectors):
    from psd_tools.constants import Tag
    from psd_tools.psd.vector import Path as VectorPath
    from app.psd_export import parse_carrier_name, parse_path_resource
    from app.psd_import import open_psd

    original, additions, preserved, resources = vectors
    doc = open_psd(output_path)
    layers = list(doc.descendants())
    if (len(layers) != len(original) + len(additions)
            or _source_layers(doc, layers[:len(original)]) != original):
        raise ValueError("输出原图层结构、既有蒙版或新增图层数量不一致")
    for layer, (name, parent, identity, paths) in zip(layers[len(original):], additions):
        container = doc if parent == -1 else layers[parent]
        if (not layer.is_group() or layer.name != name or layer.parent is not container
                or parse_carrier_name(layer.name) != identity):
            raise ValueError(f"输出载体与源层映射不一致，预期 {name}")
        if paths is None:
            if layer.has_vector_mask():
                raise ValueError("裁片路径父组存在额外蒙版")
            continue
        mask = layer.tagged_blocks.get_data(Tag.VECTOR_MASK_SETTING1)
        if len(layer) or not mask or mask.flags or Tag.VECTOR_MASK_SETTING2 in layer.tagged_blocks:
            raise ValueError(f"{name} 载体或矢量蒙版无效")
        _verify_path(mask.path, paths, name)

    actual = _path_resources(doc)
    if actual.keys() != preserved.keys() | resources.keys():
        raise ValueError("输出路径资源槽位不一致")
    for key, digest in preserved.items():
        if hashlib.sha256(actual[key].tobytes()).digest() != digest:
            raise ValueError(f"原路径资源 {key} 被改动")
    for slot, (name, identity, paths) in resources.items():
        item = actual[slot]
        # Path.read ignores incomplete trailing records. Export uses padding=1.
        length = 26 * (2 + len(paths) + sum(map(len, paths)))
        if item.name != name or parse_path_resource(item.name) != identity or len(item.data) != length:
            raise ValueError(f"路径资源 {slot} 身份或长度不一致")
        _verify_path(VectorPath.frombytes(item.data), paths, name)


def verify_output(output_path: Path, expected: dict, vectors) -> None:
    from app.psd_import import read_regions

    _verify_vectors(output_path, vectors)
    with output_path.open("rb") as stream:
        # Carriers are skipped on re-import; piece count should match sources again.
        again = read_regions(stream, include_preview=False)
    actual = region_fingerprint(again)
    if actual["original_size"] != expected["original_size"]:
        raise ValueError("输出 PSD 原尺寸与预期不一致")
    if actual["region_count"] != expected["region_count"]:
        raise ValueError(
            f"输出回读裁片数不一致：期望 {expected['region_count']}，实际 {actual['region_count']}"
        )
    expected_names = [r["name"] for r in expected["regions"]]
    actual_names = [r["name"] for r in actual["regions"]]
    if expected_names != actual_names:
        raise ValueError(f"输出裁片名称不一致：{actual_names!r} vs {expected_names!r}")
    for exp, got in zip(expected["regions"], actual["regions"]):
        if exp["layer_index"] != got["layer_index"]:
            raise ValueError(f"裁片 {exp['name']} 源层索引不一致")
        if exp.get("node_counts") != got.get("node_counts"):
            raise ValueError(f"裁片 {exp['name']} 锚点数量不一致")
        if exp.get("anchors") != got.get("anchors"):
            raise ValueError(f"裁片 {exp['name']} 路径锚点不一致")


def process_one(
    source_path: Path,
    output_root: Path,
    relative: Path,
    *,
    include_preview: bool = False,
) -> dict:
    """Process one PSD into sibling 工具制作, read-only on source."""
    source_path = source_path.resolve()
    output_root = output_root.resolve()
    relative = Path(str(relative).replace("\\", "/"))
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError("拒绝：非法相对路径")
    if not source_path.is_file():
        raise FileNotFoundError(str(source_path))
    source_digest = file_sha256(source_path)
    started = time.perf_counter()
    _emit({"type": "stage", "stage": "reading", "path": str(relative)})
    # Open briefly to prove readability before heavier extract.
    with source_path.open("rb") as stream:
        header = stream.read(4)
    if header[:4] != b"8BPS":
        raise ValueError("不是有效的 PSD 文件")

    _emit({"type": "stage", "stage": "extracting", "path": str(relative)})
    imported = extract_for_export(source_path, include_preview=include_preview)
    fingerprint = region_fingerprint(imported)
    pieces = pieces_from_regions(imported)
    if not pieces:
        raise ValueError("未发现可用裁片")

    preferred = (output_root / relative).resolve()
    try:
        preferred.relative_to(output_root)
    except ValueError as exc:
        raise ValueError("拒绝：输出路径越出工具制作目录") from exc
    if preferred == source_path:
        raise ValueError("拒绝：输出路径不能等于源文件")
    preferred.parent.mkdir(parents=True, exist_ok=True)
    # Same-volume temp beside the destination directory.
    tmp_dir = preferred.parent
    fd, tmp_name = tempfile.mkstemp(prefix=".batch-cut-", suffix=".psd.tmp", dir=str(tmp_dir))
    os.close(fd)
    temp_path = Path(tmp_name)
    published = None
    try:
        _emit({"type": "stage", "stage": "writing", "path": str(relative)})
        from app.psd_export import annotate_psd

        vectors = _expected_vectors(source_path, imported)
        payload = annotate_psd(
            source_path,
            pieces,
            (imported["width"], imported["height"]),
            [r["layer_index"] for r in imported["regions"]],
        )
        temp_path.write_bytes(payload)
        del payload

        _emit({"type": "stage", "stage": "verifying", "path": str(relative)})
        verify_output(temp_path, fingerprint, vectors)
        after_digest = file_sha256(source_path)
        if after_digest != source_digest:
            raise RuntimeError("源文件摘要在处理后发生变化")
        published = publish_with_rename_guard(temp_path, preferred)
    finally:
        if temp_path.exists():
            try:
                temp_path.unlink()
            except OSError:
                pass

    return {
        "ok": True,
        "source": str(source_path),
        "relative": str(relative).replace("\\", "/"),
        "output": str(published),
        "source_sha256": source_digest,
        "region_count": fingerprint["region_count"],
        "fingerprint": fingerprint,
        "elapsed_s": round(time.perf_counter() - started, 4),
        "include_preview": include_preview,
    }


def compare_preview_skip(source_path: Path) -> dict:
    """Prove batch skip-preview path matches full single-piece region geometry."""
    full = extract_for_export(source_path, include_preview=True)
    lean = extract_for_export(source_path, include_preview=False)
    full_fp = region_fingerprint(full)
    lean_fp = region_fingerprint(lean)
    match = full_fp == lean_fp
    return {
        "match": match,
        "full_has_image": bool(full.get("image")),
        "lean_has_image": bool(lean.get("image")),
        "full": full_fp,
        "lean": lean_fp,
    }


def main(argv: list[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(description="本机单件 PSD 批量裁片内核")
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output-root", type=Path, required=True, help="工具制作目录")
    parser.add_argument("--relative", type=Path, required=True, help="相对路径，含文件名")
    parser.add_argument("--include-preview", action="store_true")
    parser.add_argument("--compare-preview-skip", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.compare_preview_skip:
            result = compare_preview_skip(args.source)
            _emit({"type": "result", **result})
            return 0 if result["match"] else 2
        result = process_one(
            args.source,
            args.output_root,
            args.relative,
            include_preview=args.include_preview,
        )
        _emit({"type": "result", **result})
        return 0
    except Exception as exc:
        _emit({"type": "error", "error": str(exc), "error_class": type(exc).__name__})
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
