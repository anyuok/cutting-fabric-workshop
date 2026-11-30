"""Register local SA-1B-style folders for Semantic-SAM dataloader smoke checks."""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "training_runtime/semantic_sam"
sys.path[:0] = [str(SOURCE), str(ROOT / "training_runtime/detectron2_semantic"), str(ROOT)]

import torch
from detectron2.data import DatasetCatalog, MetadataCatalog


def load_list(path: Path):
    rows = torch.load(path, weights_only=False)
    return rows


def register(name: str, image_list: Path):
    if name in DatasetCatalog.list():
        DatasetCatalog.remove(name)
    DatasetCatalog.register(name, lambda p=image_list: load_list(p))
    MetadataCatalog.get(name).set(dirname=str(image_list.parent))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=str(ROOT / "local_data/semantic_ft"))
    parser.add_argument("--train-id", type=int, default=0)
    parser.add_argument("--val-id", type=int, default=1)
    args = parser.parse_args()
    root = Path(args.root)
    os.environ["SAM_JSON"] = str(root)
    train_list = root / "meta_sa" / f"sa_{args.train_id:06d}" / "image_list.da"
    val_list = root / "meta_sa" / f"sa_{args.val_id:06d}" / "image_list.da"
    if not train_list.exists():
        raise SystemExit(f"缺少 {train_list}")
    register("sam_minitrain", train_list)
    info = {"sam_minitrain": len(DatasetCatalog.get("sam_minitrain"))}
    if val_list.exists():
        register("sam_minival", val_list)
        info["sam_minival"] = len(DatasetCatalog.get("sam_minival"))
    # Peek first annotation shape
    first = DatasetCatalog.get("sam_minitrain")[0]
    ann = json.loads(Path(first["ann_name"]).read_text(encoding="utf-8"))
    info["first_image"] = first["img_name"]
    info["first_ann_count"] = len(ann.get("annotations", []))
    info["first_has_point"] = bool(ann["annotations"] and ann["annotations"][0].get("point_coords"))
    print(json.dumps(info, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
