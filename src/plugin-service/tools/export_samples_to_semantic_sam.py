"""Convert confirmed SampleStore rows into Semantic-SAM SA-1B JSON layout.

Produces:
  <out>/meta_sa/sa_XXXXXX/<id>.jpg
  <out>/meta_sa/sa_XXXXXX/<id>.json
  <out>/meta_sa/sa_XXXXXX/image_list.da

Register with SAM_JSON=<out> and datasets/registration/register_sam_json.py.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np
import torch
from PIL import Image
from pycocotools import mask as mask_util

from app.learning import SampleStore


def _rle(mask: np.ndarray) -> dict:
    encoded = mask_util.encode(np.asfortranarray((mask > 127).astype(np.uint8)))
    return {"size": [int(encoded["size"][0]), int(encoded["size"][1])], "counts": encoded["counts"].decode("ascii")}


def _point(mask: np.ndarray) -> list:
    ys, xs = np.where(mask > 127)
    if len(xs) == 0:
        raise ValueError("empty mask")
    return [[float(xs.mean()), float(ys.mean())]]


def _bbox(mask: np.ndarray) -> list:
    ys, xs = np.where(mask > 127)
    x0, y0, x1, y1 = int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())
    return [x0, y0, x1 - x0 + 1, y1 - y0 + 1]


def export_split(rows, store: SampleStore, folder: Path) -> int:
    folder.mkdir(parents=True, exist_ok=True)
    # One SA-1B style file per source image: all piece masks as annotations.
    by_source = defaultdict(list)
    for row in rows:
        by_source[row["source_hash"]].append(row)

    listing = []
    image_id = 0
    for source_hash, group in by_source.items():
        first = group[0]
        image = Image.open(store.root / first["id"] / "image.png").convert("RGB")
        width, height = image.size
        image_id += 1
        stem = f"{image_id:06d}_{source_hash[:12]}"
        jpg_name = f"{stem}.jpg"
        json_name = f"{stem}.json"
        image.save(folder / jpg_name, quality=95)

        annotations = []
        for ann_id, row in enumerate(group, start=1):
            mask = np.array(Image.open(store.root / row["id"] / "mask.png").convert("L"))
            if mask.shape != (height, width):
                raise ValueError(f"mask size mismatch for {row['id']}")
            if not np.any(mask > 127):
                continue
            annotations.append(
                {
                    "id": ann_id,
                    "image_id": image_id,
                    "category_id": 0,
                    "bbox": _bbox(mask),
                    "area": int((mask > 127).sum()),
                    "segmentation": _rle(mask),
                    "iscrowd": 0,
                    "point_coords": _point(mask),
                    "crop_box": [0, 0, width, height],
                    "predicted_iou": 1.0,
                    "stability_score": 1.0,
                    "part": row.get("part", ""),
                    "sample_id": row["id"],
                }
            )
        if not annotations:
            (folder / jpg_name).unlink(missing_ok=True)
            continue

        payload = {
            "image": {
                "image_id": image_id,
                "width": width,
                "height": height,
                "file_name": jpg_name,
                "source_hash": source_hash,
            },
            "annotations": annotations,
        }
        (folder / json_name).write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        listing.append(
            {
                "img_name": str((folder / jpg_name).resolve()),
                "ann_name": str((folder / json_name).resolve()),
            }
        )

    torch.save(listing, open(folder / "image_list.da", "wb"))
    return len(listing)


def main():
    parser = argparse.ArgumentParser(description="已确认样本 → Semantic-SAM SA-1B 数据")
    parser.add_argument("--samples", default=str(ROOT / "local_data/samples"))
    parser.add_argument("--out", default=str(ROOT / "local_data/semantic_ft"))
    parser.add_argument("--train-id", type=int, default=0, help="sa_%06d folder id for train")
    parser.add_argument("--val-id", type=int, default=1, help="sa_%06d folder id for validation")
    parser.add_argument("--include-pending", action="store_true", help="试跑：把 pending 也导出（正式勿用）")
    args = parser.parse_args()

    store = SampleStore(Path(args.samples))
    rows = store.list() if args.include_pending else store.confirmed()
    rows = [r for r in rows if r.get("status") != "deleted"]
    if not rows:
        raise SystemExit("没有可导出样本。请先确认样本，或试跑加 --include-pending")

    train_rows = [r for r in rows if r["split"] == "train"]
    val_rows = [r for r in rows if r["split"] == "validation"]
    out = Path(args.out)
    meta = out / "meta_sa"
    train_n = export_split(train_rows, store, meta / f"sa_{args.train_id:06d}")
    val_n = export_split(val_rows, store, meta / f"sa_{args.val_id:06d}")

    # Helper registration snippet for local minitrain/minival overrides.
    register = {
        "SAM_JSON": str(out.resolve()),
        "suggested_splits": {
            "sam_minitrain": ["meta_sa", [args.train_id, args.train_id + 1]],
            "sam_minival": ["meta_sa", [args.val_id, args.val_id + 1]],
        },
        "train_images": train_n,
        "val_images": val_n,
        "train_masks": len(train_rows),
        "val_masks": len(val_rows),
        "note": "set SAM_JSON to this folder; patch register_sam_json id ranges to suggested_splits",
    }
    (out / "export_manifest.json").write_text(json.dumps(register, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(register, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
