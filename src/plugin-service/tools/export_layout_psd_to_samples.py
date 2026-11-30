"""Export flat-layout PSD raster layers into local SampleStore (pending by default).

Unlike app/psd_samples.py (requires 原图 + vector masks), this path accepts
拼版 PSD: white/composite board + per-piece raster alpha masks.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np
from PIL import Image, ImageDraw
from psd_tools import PSDImage

from app.learning import SampleStore

SKIP_NAME = re.compile(
    r"(二维码|定位点|^定位$|LM\d+|贴码|尺码表|色号|辅助线|参考线|网格)",
    re.I,
)
TINY_NAME = re.compile(r"^(外|里)([-_]|$)")


def _should_skip(name: str) -> bool:
    text = (name or "").strip()
    if not text:
        return True
    if SKIP_NAME.search(text):
        return True
    if TINY_NAME.search(text):
        return True
    return False


def _resize_pair(image: np.ndarray, mask: np.ndarray, max_long_side: int):
    h, w = image.shape[:2]
    long_side = max(h, w)
    if long_side <= max_long_side:
        return image, mask
    scale = max_long_side / long_side
    nw, nh = max(1, int(round(w * scale))), max(1, int(round(h * scale)))
    rgb = Image.fromarray(image).resize((nw, nh), Image.Resampling.BICUBIC)
    m = Image.fromarray(mask).resize((nw, nh), Image.Resampling.NEAREST)
    return np.array(rgb), np.array(m)


def _layer_mask(layer, width: int, height: int) -> np.ndarray | None:
    if layer.is_group() or not layer.is_visible():
        return None
    img = layer.topil()
    if img is None:
        return None
    canvas = Image.new("L", (width, height), 0)
    alpha = img.convert("RGBA").split()[-1]
    canvas.paste(alpha, (int(layer.left), int(layer.top)))
    mask = np.array(canvas)
    return mask


def _board_image(psd: PSDImage) -> np.ndarray:
    composite = psd.composite()
    if composite is not None:
        return np.array(composite.convert("RGB"))
    board = Image.new("RGB", psd.size, (255, 255, 255))
    for layer in psd.descendants():
        if layer.is_group() or not layer.is_visible():
            continue
        img = layer.topil()
        if img is None:
            continue
        board.paste(img.convert("RGBA"), (int(layer.left), int(layer.top)), img.convert("RGBA"))
    return np.array(board.convert("RGB"))


def export_psd(
    psd_path: Path,
    store: SampleStore,
    *,
    max_long_side: int,
    min_area: int,
    confirm: bool,
    preview_dir: Path | None,
) -> dict:
    psd = PSDImage.open(psd_path)
    width, height = psd.size
    if width * height > 80_000_000:
        raise ValueError(f"PSD 过大 ({width}x{height})，请先缩小")

    image = _board_image(psd)
    pieces = []
    for layer in psd.descendants():
        name = (getattr(layer, "name", "") or "").strip()
        if _should_skip(name):
            continue
        mask = _layer_mask(layer, width, height)
        if mask is None:
            continue
        area = int((mask > 127).sum())
        if area < min_area:
            continue
        if area > width * height * 0.95:
            continue
        pieces.append((name, mask))

    if not pieces:
        raise ValueError("未导出到可用裁片图层（检查命名过滤或透明度）")

    image_r, _ = _resize_pair(image, pieces[0][1], max_long_side)
    source_hash = hashlib.sha256(image_r.tobytes()).hexdigest()

    known = set()
    for row in store.list():
        if row["source_hash"] == source_hash and row["status"] != "deleted":
            prior = np.array(Image.open(store.root / row["id"] / "mask.png").convert("L"))
            known.add(hashlib.sha256((prior > 127).tobytes()).digest())

    added = skipped = 0
    rows = []
    for name, mask in pieces:
        image_i, mask_i = _resize_pair(image, mask, max_long_side)
        mask_i = ((mask_i > 127) * 255).astype(np.uint8)
        key = hashlib.sha256((mask_i > 127).tobytes()).digest()
        if key in known:
            skipped += 1
            continue
        record = store.save(
            image_i,
            mask_i,
            {"name": name, "part": name, "prompts": {}, "paths": [], "events": [], "correction_pixels": 0},
            confirmed=confirm,
        )
        known.add(key)
        added += 1
        rows.append(record)

    preview = None
    if preview_dir is not None and rows:
        preview_dir.mkdir(parents=True, exist_ok=True)
        cols = 4
        cell = 240
        sheet = Image.new("RGB", (cols * cell, ((len(rows) + cols - 1) // cols) * (cell + 28)), "white")
        draw = ImageDraw.Draw(sheet)
        for i, record in enumerate(rows):
            folder = store.root / record["id"]
            rgb = np.array(Image.open(folder / "image.png").convert("RGB"))
            mask = np.array(Image.open(folder / "mask.png").convert("L")) > 127
            view = rgb.copy()
            view[mask] = (view[mask] * 0.5 + np.array([120, 110, 255]) * 0.5).astype(np.uint8)
            thumb = Image.fromarray(view).resize((cell, cell))
            x, y = (i % cols) * cell, (i // cols) * (cell + 28)
            sheet.paste(thumb, (x, y))
            draw.text((x + 4, y + cell + 4), f"{i+1}:{record['part'][:18]}", fill="black")
        preview = preview_dir / f"preview-{psd_path.stem[:12]}.jpg"
        sheet.save(preview, quality=90)

    return {
        "file": str(psd_path.resolve()),
        "size": [width, height],
        "source_hash": source_hash,
        "pieces_found": len(pieces),
        "added": added,
        "skipped": skipped,
        "confirmed": confirm,
        "preview": str(preview) if preview else None,
        "sample_ids": [r["id"] for r in rows],
    }


def main():
    parser = argparse.ArgumentParser(description="拼版 PSD → 本地样本库")
    parser.add_argument("source", nargs="?", default=str(ROOT / "local_data/psd-sources"))
    parser.add_argument("--samples", default=str(ROOT / "local_data/samples"))
    parser.add_argument("--preview-dir", default=str(ROOT / "local_data/semantic_ft/previews"))
    parser.add_argument("--max-long-side", type=int, default=1536)
    parser.add_argument("--min-area", type=int, default=800, help="缩放前像素面积下限")
    parser.add_argument("--limit", type=int, default=0, help="最多处理几个 PSD，0=全部")
    parser.add_argument("--confirm", action="store_true", help="直接标记 confirmed（试跑用；正式请人工确认）")
    parser.add_argument("--file", default="", help="只处理指定文件名（可含子串）")
    args = parser.parse_args()

    source = Path(args.source)
    files = sorted(source.rglob("*.psd")) if source.is_dir() else [source]
    if args.file:
        files = [p for p in files if args.file in p.name]
    if args.limit > 0:
        files = files[: args.limit]
    if not files:
        raise SystemExit("未找到 PSD")

    store = SampleStore(Path(args.samples))
    report = []
    for path in files:
        try:
            entry = export_psd(
                path,
                store,
                max_long_side=args.max_long_side,
                min_area=args.min_area,
                confirm=args.confirm,
                preview_dir=Path(args.preview_dir),
            )
        except Exception as exc:  # keep batch going
            entry = {"file": str(path), "error": str(exc)}
        report.append(entry)
        print(json.dumps(entry, ensure_ascii=False), flush=True)

    out = Path(args.preview_dir).parent / "layout_psd_export_report.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"report": str(out), "files": len(report)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
