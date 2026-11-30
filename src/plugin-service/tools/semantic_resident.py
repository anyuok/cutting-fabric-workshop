"""Resident CPU Semantic-SAM. Original single-shot CLI stays as the comparison baseline."""
import json
import os
import queue
import sys
import threading
import time
import traceback
from pathlib import Path

PROTOCOL_OUT=sys.stdout
SERVE='--serve' in sys.argv


def emit(message):
    PROTOCOL_OUT.write(json.dumps(message,ensure_ascii=False)+'\n');PROTOCOL_OUT.flush()


if SERVE:
    sys.stdout=sys.stderr  # Third-party imports must not corrupt the JSON pipe.
    emit(dict(event='stage',stage='loading_runtime'))

ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/'training_runtime/semantic_sam'
os.environ['HF_HUB_OFFLINE']='1';os.environ['TRANSFORMERS_OFFLINE']='1'
sys.path[:0]=[str(SOURCE),str(ROOT/'training_runtime/detectron2_semantic'),str(ROOT)]
import numpy as np
import torch
import torch.nn.functional as F
from PIL import Image
from utils.arguments import load_opt_from_config_file
from semantic_sam import build_model
from app.semantic_selection import inference_size,input_key,validate_point


class SemanticSession:
    def __init__(self):
        torch.set_num_threads(4)
        checkpoint=ROOT/'models/semantic-sam/swint_only_sam_many2many.pth'
        if checkpoint.stat().st_size!=212401739:raise ValueError('Incomplete official Semantic-SAM checkpoint')
        config=load_opt_from_config_file(SOURCE/'configs/semantic_sam_only_sa-1b_swinT.yaml')
        config['MODEL']['BACKBONE']['LOAD_PRETRAINED']=False
        self.model=build_model(config).eval().to('cpu')
        weights=torch.load(checkpoint,map_location='cpu',weights_only=True)['model']
        weights={key.removeprefix('model.'):value for key,value in weights.items()}
        weights.pop('criterion.empty_weight',None)  # Old training-only buffer; inference loads strictly.
        self.model.load_state_dict(weights,strict=True)
        self.key=None;self.features=None;self.tensor=None;self.size=None

    def predict(self,image,point,*,use_cache=True,image_key=None,progress=None):
        started=time.perf_counter()
        key=image_key or input_key(np.asarray(image.convert('RGB')))
        hit=use_cache and self.key==key and self.features is not None
        if not hit:
            self.features=None;self.tensor=None;self.key=None
            if image is None:raise ValueError('Cached image unavailable')
            self.size=image.size
            resized=image.resize(inference_size(*self.size),Image.Resampling.BICUBIC)
            self.tensor=torch.from_numpy(np.array(resized).copy()).permute(2,0,1)
        w,h=self.size;validate_point(point,w,h)
        if progress:progress('decoding_cached' if hit else 'encoding_image')
        # evaluate_demo mutates targets; never reuse the old point tensors.
        data={'image':self.tensor,'height':self.tensor.shape[1],'width':self.tensor.shape[2],
              'targets':[{'points':torch.tensor([[point[0]/w,point[1]/h,.005,.005]]),'pb':torch.tensor([0.])}]}
        kwargs={'mask_features':self.features[0],'multi_scale_features':self.features[1]} if hit else {}
        with torch.inference_mode():
            logits,scores,*features=self.model.evaluate_demo([data],return_features=True,**kwargs)
            masks=F.interpolate(logits[None],size=(h,w),mode='bilinear',align_corners=False)[0]>0
        self.key=key;self.features=features if use_cache else None
        return masks.numpy().astype(np.uint8)*255,scores.flatten().numpy(),dict(
            feature_cache_hit=bool(hit),model_inference_ms=(time.perf_counter()-started)*1000)


def serve():
    messages=queue.Queue()
    def read():
        try:
            for line in sys.stdin:messages.put(line)
        finally:messages.put(None)
    threading.Thread(target=read,daemon=True).start()
    session=None
    while True:
        try:line=messages.get(timeout=300)
        except queue.Empty:return
        if line is None:return
        ident=None
        try:
            request=json.loads(line);ident=request['id']
            progress=lambda stage:emit(dict(event='stage',id=ident,stage=stage))
            if session is None:progress('loading_model');session=SemanticSession()
            image=None
            if session.key!=request['key'] or session.features is None:
                array=np.load(request['input'],allow_pickle=False)
                if array.ndim!=3 or array.shape[2]!=3 or array.dtype!=np.uint8 or input_key(array)!=request['key']:
                    raise ValueError('Invalid cached image identity')
                image=Image.fromarray(array)
            masks,scores,timing=session.predict(image,request['point'],image_key=request['key'],progress=progress)
            progress('packing_result')
            np.savez_compressed(request['output'],masks=masks,scores=scores)
            emit(dict(event='result',id=ident,ok=True,pid=os.getpid(),**timing))
        except Exception as error:
            traceback.print_exc(file=sys.stderr)
            if session is not None:session.key=None;session.features=None;session.tensor=None
            emit(dict(event='result',id=ident,ok=False,error=str(error)[-800:]))


if __name__=='__main__':serve()
