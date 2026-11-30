"""Local RGB + single click inference in the isolated Semantic-SAM environment."""
import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT/'training_runtime/semantic_sam'
os.environ['HF_HUB_OFFLINE'] = '1'
os.environ['TRANSFORMERS_OFFLINE'] = '1'
sys.path[:0] = [str(SOURCE), str(ROOT/'training_runtime/detectron2_semantic'), str(ROOT)]
import numpy as np
import torch
import torch.nn.functional as F
from PIL import Image
from utils.arguments import load_opt_from_config_file
from semantic_sam import build_model
from app.semantic_selection import inference_size


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('image');parser.add_argument('output')
    parser.add_argument('x', type=float);parser.add_argument('y', type=float)
    args = parser.parse_args()
    torch.set_num_threads(4)
    image = Image.open(args.image).convert('RGB');w, h = image.size
    if not np.isfinite([args.x,args.y]).all() or not 0<=args.x<w or not 0<=args.y<h:
        raise ValueError('Point outside image')
    checkpoint = ROOT/'models/semantic-sam/swint_only_sam_many2many.pth'
    if checkpoint.stat().st_size != 212401739:
        raise ValueError('Incomplete official Semantic-SAM checkpoint')
    config = load_opt_from_config_file(SOURCE/'configs/semantic_sam_only_sa-1b_swinT.yaml')
    config['MODEL']['BACKBONE']['LOAD_PRETRAINED'] = False
    model = build_model(config).eval().to('cpu')
    weights = torch.load(checkpoint, map_location='cpu', weights_only=True)['model']
    weights = {key.removeprefix('model.'):value for key,value in weights.items()}
    weights.pop('criterion.empty_weight', None)  # Old training-only buffer; all inference weights load strictly.
    model.load_state_dict(weights, strict=True)
    image = image.resize(inference_size(w,h),Image.Resampling.BICUBIC)
    tensor = torch.from_numpy(np.array(image).copy()).permute(2,0,1)
    data = {'image':tensor,'height':tensor.shape[1],'width':tensor.shape[2],
            'targets':[{'points':torch.tensor([[args.x/w,args.y/h,.005,.005]]), 'pb':torch.tensor([0.])}]}
    with torch.inference_mode():
        logits, scores = model.evaluate_demo([data])
        masks = F.interpolate(logits[None],size=(h,w),mode='bilinear',align_corners=False)[0]>0
    np.savez_compressed(args.output,masks=masks.numpy().astype(np.uint8)*255,
                        scores=scores.flatten().numpy())


if __name__=='__main__':main()
