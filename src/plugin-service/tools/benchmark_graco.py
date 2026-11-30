"""Granularity-only GraCo CPU benchmark with a single click on a fresh image."""
import json,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'training_runtime/graco'))
import cv2,numpy as np,torch
from torch import nn
from PIL import Image
from app.evaluation import mask_metrics
from isegm.model.modeling.transformer_helper.cross_entropy_loss import CrossEntropyLoss,cross_entropy
from isegm.utils.serialization import load_model
import isegm.model.is_plainvit_graco_two_signal_model_lora as architecture

class UnusedTextBranch(nn.Module):
    """Do not download CLIP for a benchmark that never supplies a phrase."""
    def __init__(self,embedding_dim=512,out_dim=768,**kwargs):
        super().__init__();self.phrase2gra_proj=nn.Linear(embedding_dim,out_dim)
    def forward(self,*args):raise RuntimeError('This benchmark must not use text conditioning')

def main():
    torch.set_num_threads(4);architecture.ClipTextEncoder=UnusedTextBranch
    with torch.serialization.safe_globals([CrossEntropyLoss,cross_entropy]):
        base=torch.load(ROOT/'models/graco/sbd_vit_base.pth',map_location='cpu',weights_only=True)
        adapter=torch.load(ROOT/'training_runtime/graco/weights/graco/GraCo_base_lora.pth',map_location='cpu',weights_only=True)
    assert adapter['config']['class']=='isegm.model.is_plainvit_graco_two_signal_model_lora.PhraseCLIPGraCoModel_lora'
    model=load_model(adapter['config'],False,cpu_dist_maps=False)
    base_result=model.load_state_dict(base['state_dict'],strict=False);adapter_result=model.load_state_dict(adapter['state_dict'],strict=False)
    if base_result.unexpected_keys or adapter_result.unexpected_keys:raise ValueError('Checkpoint parameter names mismatch')
    model.eval()
    folder=ROOT/'reference/independent-psd-check';out=ROOT/'reference/model-comparison/graco';out.mkdir(parents=True,exist_ok=True)
    image=np.array(Image.open(folder/'image.png').convert('RGB'));h,w=image.shape[:2];resized=cv2.resize(image,(448,448))
    rgb=torch.from_numpy(resized.transpose(2,0,1).copy()).float()[None]/255
    inputs=torch.cat((rgb,torch.zeros((1,1,448,448))),dim=1);rows=[]
    for r in json.loads((folder/'manifest.json').read_text(encoding='utf-8'))['validation']:
        if r['part'] not in ('右门襟','左门襟','领右','领左'):continue
        target=np.array(Image.open(r['mask']));y,x=np.unravel_index(cv2.distanceTransform((target>127).astype(np.uint8),cv2.DIST_L2,5).argmax(),target.shape)
        points=torch.tensor([[[y*448/h,x*448/w,0],[-1,-1,-1]]],dtype=torch.float32)
        for level in (0.,.25,.5,.75,1.):
            start=time.perf_counter()
            with torch.inference_mode():logits=model(inputs,points,torch.tensor([[level]]),None)['instances']
            probability=torch.nn.functional.interpolate(logits,size=(h,w),mode='bilinear',align_corners=True).sigmoid()[0,0].numpy();mask=(probability>.5).astype(np.uint8)*255
            file=f'{len(rows):02d}.png';Image.fromarray(mask).save(out/file)
            row={'part':r['part'],'granularity':level,'seconds':time.perf_counter()-start,**mask_metrics(mask,target),'mask':file};rows.append(row);print(json.dumps(row,ensure_ascii=True),flush=True)
    (out/'report.json').write_text(json.dumps({'model':'GraCo base dual-signal LoRA, granularity-only','note':'未使用文字编码分支，未提供目标边界、框、负点或历史蒙版；每个粒度独立报告，不按答案选择默认粒度。','cases':rows},ensure_ascii=False,indent=2),encoding='utf-8')

if __name__=='__main__':main()
