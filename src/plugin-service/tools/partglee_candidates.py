"""Offline PartGLEE RGB proposals filtered by one click; never loads PSD annotations."""
import argparse
import os
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
CALLER_CWD=Path.cwd()
SOURCE=ROOT/'training_runtime/partglee'
os.environ['HF_HUB_OFFLINE']='1'
os.environ['TRANSFORMERS_OFFLINE']='1'
os.environ['HF_HOME']=str(ROOT/'training_runtime/hf-trial-cache')
os.environ['MPLCONFIGDIR']=str(ROOT/'training_runtime/matplotlib-cache')
os.chdir(SOURCE)
sys.path[:0]=[str(ROOT),str(ROOT/'training_runtime/detectron2_semantic'),str(SOURCE/'projects/PartGLEE')]
import numpy as np
import torch
import torch.nn.functional as F
from PIL import Image
from detectron2.config import get_cfg
from partglee import PartGLEE, add_partglee_config
from app.semantic_selection import inference_size, validate_point

OBJECTS=['hoodie','jacket','pants','person']
PARTS=['hoodie:body','hoodie:hood','hoodie:sleeve','hoodie:cuff','hoodie:hem',
       'jacket:body','jacket:lapel','jacket:collar','jacket:sleeve','jacket:pocket',
       'pants:leg','pants:waistband']


def main():
    parser=argparse.ArgumentParser();parser.add_argument('image');parser.add_argument('output')
    parser.add_argument('x',type=float);parser.add_argument('y',type=float);args=parser.parse_args()
    torch.set_num_threads(4)
    source=Path(args.image);output=Path(args.output)
    if not source.is_absolute():source=CALLER_CWD/source
    if not output.is_absolute():output=CALLER_CWD/output
    image=Image.open(source).convert('RGB');w,h=image.size
    validate_point([args.x,args.y],w,h)
    checkpoint=ROOT/'models/partglee/PartGLEE_RN50.pth'
    if checkpoint.stat().st_size!=831794672:raise ValueError('Incomplete official PartGLEE checkpoint')
    config=get_cfg();add_partglee_config(config)
    config.merge_from_file(str(SOURCE/'projects/PartGLEE/configs/Inference/RN50/paco.yaml'))
    config.MODEL.DEVICE='cpu';model=PartGLEE(config).eval()
    weights=torch.load(checkpoint,map_location='cpu',weights_only=True)
    weights={k:v for k,v in weights.items() if not k.startswith('partglee.text_encoder_teacher.')}
    model.load_state_dict(weights,strict=True);del weights  # All inference/CLIP weights required.
    core=model.partglee
    for table in (core.test_topk_per_image,core.test_object_inst_num,core.test_part_inst_num):table['custom']=table['paco']
    image=image.resize(inference_size(w,h),Image.Resampling.BICUBIC)
    tensor=torch.from_numpy(np.array(image).copy()).permute(2,0,1).float()
    images=model.preprocess_image([{'image':tensor}],'custom')
    masks=[];scores=[];small_masks=[]
    with torch.inference_mode():
        result=core(images,{},'custom',batch_name_list=OBJECTS+PARTS,is_train=False,
                    custom_object_categories_idx=list(range(len(OBJECTS))),
                    custom_part_categories_idx=list(range(len(OBJECTS),len(OBJECTS)+len(PARTS))))
        confidence,classes=result['pred_logits'][0].sigmoid().max(-1)
        for index in torch.argsort(confidence,descending=True).tolist():
            if int(classes[index])<len(OBJECTS):continue
            logits=result['pred_masks'][0,index];small=(logits>0).numpy()
            sh,sw=small.shape
            px=min(sw-1,int(args.x/w*tensor.shape[2]/images.tensor.shape[3]*sw))
            py=min(sh-1,int(args.y/h*tensor.shape[1]/images.tensor.shape[2]*sh))
            # Conservative native-resolution prefilter; final point check uses original size.
            if not small[max(0,py-1):py+2,max(0,px-1):px+2].any():continue
            if any(np.count_nonzero(small&other)/max(1,np.count_nonzero(small|other))>.92 for other in small_masks):continue
            full=F.interpolate(logits[None,None],size=images.tensor.shape[-2:],mode='bilinear',align_corners=False)
            full=full[:,:,:tensor.shape[1],:tensor.shape[2]]
            full=F.interpolate(full,size=(h,w),mode='bilinear',align_corners=False)[0,0]
            binary=(full>0).numpy()
            if not binary[int(args.y),int(args.x)]:continue
            small_masks.append(small);masks.append(binary.astype(np.uint8)*255);scores.append(float(confidence[index]))
            if len(masks)==6:break
    np.savez_compressed(output,masks=np.stack(masks) if masks else np.empty((0,h,w),np.uint8),
                        scores=np.array(scores,dtype=np.float32))


if __name__=='__main__':main()
