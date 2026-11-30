"""Load only locally trained candidates; keep the original ONNX model for rollback."""
import hashlib,json,re,sys,threading
from pathlib import Path
import numpy as np
from app.learning import mask_prompt,apply_corrections

from app.runtime import ASSET_ROOT,data_root
ROOT=data_root()
_lock=threading.Lock();_job=None;_predictor=None;_key=None

def active_job():
    p=ROOT/'models/active.json'
    job=json.loads(p.read_text(encoding='utf-8')).get('job') if p.exists() else None
    if job and not re.fullmatch('[0-9a-f]{32}',job):raise ValueError('本地模型编号错误')
    return job

def predict(job,image,positive,negative,box,previous,correction,allowed):
    global _job,_predictor,_key
    with _lock:
        if job!=_job:
            sys.path.insert(0,str(ASSET_ROOT/'training_runtime/sam2'))
            import torch
            from sam2.build_sam import build_sam2
            from sam2.sam2_image_predictor import SAM2ImagePredictor
            torch.set_num_threads(4)
            model=build_sam2('configs/sam2/sam2_hiera_t.yaml',str(ROOT/'local_data/training'/job/'candidate.pt'),device='cpu',apply_postprocessing=False)
            _predictor=SAM2ImagePredictor(model);_job=job;_key=None
        key=hashlib.sha256(image.tobytes()).digest()
        if key!=_key:_predictor.set_image(image);_key=key
        prompt,flag=mask_prompt(previous)
        masks,scores,_=_predictor.predict(point_coords=np.asarray(positive+negative,np.float32),point_labels=np.asarray([1]*len(positive)+[0]*len(negative)),box=np.asarray(box) if box else None,mask_input=prompt[0] if flag[0] else None,multimask_output=False)
        results=[]
        for mask in masks:
            m=mask.astype(np.uint8)*255
            if allowed is not None:m[allowed==0]=0
            results.append(apply_corrections(m,correction))
        return results,scores.tolist(),0
