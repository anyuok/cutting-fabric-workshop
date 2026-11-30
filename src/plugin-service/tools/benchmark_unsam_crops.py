"""Test context cropping, with boxes from model predictions rather than labels."""
import json,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'training_runtime/unsamv2/sam2'))
import cv2,numpy as np,torch
from PIL import Image
from app.evaluation import mask_metrics
from sam2.build_sam import build_sam2
from sam2.sam2_image_predictor import SAM2ImagePredictor

torch.set_num_threads(4)
model=build_sam2('configs/unsamv2_small.yaml',str(ROOT/'models/unsamv2/unsamv2_plus_verified.pt'),device='cpu')
predictor=SAM2ImagePredictor(model)
folder=ROOT/'reference/independent-psd-check';image=np.array(Image.open(folder/'image.png').convert('RGB'));h,w=image.shape[:2]
parent=np.array(Image.open(ROOT/'reference/model-comparison/fashion-parts/proposal-000.png'))
x,y,bw,bh=cv2.boundingRect((parent>127).astype(np.uint8));box=[max(0,x-30),max(0,y-30),min(w,x+bw+30),min(h,y+bh+30)]
out=ROOT/'reference/model-comparison/context-crops';out.mkdir(parents=True,exist_ok=True);rows=[]
for r in json.loads((folder/'manifest.json').read_text(encoding='utf-8'))['validation']:
 if r['part'] not in ('右门襟','左门襟','领右','领左'):continue
 target=np.array(Image.open(r['mask']));py,px=np.unravel_index(cv2.distanceTransform((target>127).astype(np.uint8),cv2.DIST_L2,5).argmax(),target.shape)
 crops=[('model-part',box)]+[(str(size),[max(0,px-size//2),max(0,py-size//2),min(w,px+size//2),min(h,py+size//2)]) for size in (384,512)]
 for name,(x1,y1,x2,y2) in crops:
  predictor.set_image(image[y1:y2,x1:x2]);point=np.array([[px-x1,py-y1]],np.float32)
  for level in (.1,.2,.3):
   masks,scores,logits=predictor.predict(point_coords=point,point_labels=np.array([1]),multimask_output=True,gra=level)
   best=int(np.argmax(scores));refined,quality,_=predictor.predict(point_coords=point,point_labels=np.array([1]),multimask_output=False,gra=level,mask_input=logits[best:best+1])
   mask=np.zeros((h,w),np.uint8);mask[y1:y2,x1:x2]=refined[0].astype(np.uint8)*255
   file=f'{len(rows):02d}.png';Image.fromarray(mask).save(out/file)
   row={'part':r['part'],'crop':name,'granularity':level,'quality':float(quality[0]),**mask_metrics(mask,target),'mask':file};rows.append(row);print(json.dumps(row,ensure_ascii=True),flush=True)
(out/'report.json').write_text(json.dumps({'model_bbox':box,'note':'模型部位框或点击周围固定大小裁剪；未读取目标边界参与推理。','cases':rows},ensure_ascii=False,indent=2),encoding='utf-8')
