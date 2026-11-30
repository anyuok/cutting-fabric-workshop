"""Offline PartGLEE proposal trial with fixed garment vocabulary and click ranking."""
import hashlib
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT/'training_runtime/partglee'
os.environ['HF_HUB_OFFLINE'] = '1'
os.environ['TRANSFORMERS_OFFLINE'] = '1'
os.environ['HF_HOME'] = str(ROOT/'training_runtime/hf-trial-cache')
os.environ['MPLCONFIGDIR'] = str(ROOT/'training_runtime/matplotlib-cache')
os.chdir(SOURCE)
sys.path[:0] = [str(ROOT), str(ROOT/'training_runtime/detectron2_semantic'), str(SOURCE/'projects/PartGLEE')]
import cv2
import numpy as np
import torch
import torch.nn.functional as F
from PIL import Image, ImageDraw
from detectron2.config import get_cfg
from partglee import PartGLEE, add_partglee_config
from app.evaluation import mask_metrics

OBJECTS = ['hoodie', 'jacket', 'pants', 'person']
PARTS = ['hoodie:body', 'hoodie:hood', 'hoodie:sleeve', 'hoodie:cuff', 'hoodie:hem',
         'jacket:body', 'jacket:lapel', 'jacket:collar', 'jacket:sleeve', 'jacket:pocket',
         'pants:leg', 'pants:waistband']


def main():
    torch.set_num_threads(4)
    output = ROOT/'reference/model-comparison/partglee'
    output.mkdir(parents=True, exist_ok=True)
    checkpoint = ROOT/'models/partglee/PartGLEE_RN50.pth'
    assert checkpoint.stat().st_size == 831794672
    config = get_cfg()
    add_partglee_config(config)
    config.merge_from_file(str(SOURCE/'projects/PartGLEE/configs/Inference/RN50/paco.yaml'))
    config.MODEL.DEVICE = 'cpu'
    model = PartGLEE(config).eval()
    weights = torch.load(checkpoint, map_location='cpu', weights_only=True)
    # Official inference config uses clip_frozen, without the training-only teacher.
    weights = {k:v for k,v in weights.items() if not k.startswith('partglee.text_encoder_teacher.')}
    # Official checkpoint includes CLIP; never evaluate an uninitialised text encoder.
    model.load_state_dict(weights, strict=True)
    del weights
    core = model.partglee
    # Published custom path omits top-k dictionary entries. Use unchanged PACO limits.
    for table in (core.test_topk_per_image, core.test_object_inst_num, core.test_part_inst_num):
        table['custom'] = table['paco']
    print('PartGLEE official RN50 + CLIP weights loaded strictly on CPU', flush=True)
    rows = json.loads((ROOT/'reference/panel-materials/dataset/review.json').read_text(encoding='utf-8'))
    cases = [('back','款式2',[500,470]), ('front','款式1',[485,210]), ('lapel','款式3',[438,249]),
             ('hood-left','款式2',[380,200]), ('hood-right','款式2',[540,200]),
             ('cuff-left','款式2',[220,680]), ('cuff-right','款式2',[780,755]),
             ('sleeve-left','款式2',[100,500])]
    report_rows = []
    sheet = Image.new('RGB',(1200,len(cases)*330),'white')
    draw = ImageDraw.Draw(sheet)
    for case_index,(name,style,point) in enumerate(cases):
        matches = [r for r in rows if r['style']==style and not r['excluded_reason']
                   and np.array(Image.open(r['mask']).convert('L'))[point[1],point[0]]>127]
        assert len(matches)==1
        row = matches[0]
        rgb = np.array(Image.open(row['image']).convert('RGB'));h,w=rgb.shape[:2]
        resized = Image.fromarray(rgb).resize((round(w*640/min(h,w)),round(h*640/min(h,w))),Image.Resampling.BICUBIC)
        tensor = torch.from_numpy(np.array(resized).copy()).permute(2,0,1).float()
        images = model.preprocess_image([{'image':tensor}], 'custom')
        started = time.perf_counter()
        with torch.inference_mode():
            result = core(images,{},'custom',batch_name_list=OBJECTS+PARTS,is_train=False,
                          custom_object_categories_idx=list(range(len(OBJECTS))),
                          custom_part_categories_idx=list(range(len(OBJECTS),len(OBJECTS)+len(PARTS))))
        elapsed = time.perf_counter()-started
        scores, classes = result['pred_logits'][0].sigmoid().max(-1)
        target = np.array(Image.open(row['mask']).convert('L'))
        candidates=[];predictions=[]
        with torch.inference_mode():
            for i,small in enumerate(result['pred_masks'][0]):
                if int(classes[i]) < len(OBJECTS):
                    continue
                full = F.interpolate(small[None,None],size=images.tensor.shape[-2:],mode='bilinear',align_corners=False)
                full = full[:,:,:tensor.shape[1],:tensor.shape[2]]
                full = F.interpolate(full,size=(h,w),mode='bilinear',align_corners=False)[0,0]
                mask = (full>0).numpy()
                if not mask[point[1],point[0]]:
                    continue
                score = float(scores[i])
                candidates.append({'candidate':i,'label':(OBJECTS+PARTS)[int(classes[i])],
                                   'score':score,**mask_metrics(mask.astype(np.uint8)*255,target)})
                predictions.append(mask)
        chosen = max(range(len(candidates)),key=lambda i:candidates[i]['score']) if candidates else None
        oracle = max(range(len(candidates)),key=lambda i:candidates[i]['iou']) if candidates else None
        default_mask = predictions[chosen] if chosen is not None else np.zeros((h,w),bool)
        oracle_mask = predictions[oracle] if oracle is not None else np.zeros((h,w),bool)
        for label,mask in [('selected',default_mask),('oracle',oracle_mask)]:
            Image.fromarray(mask.astype(np.uint8)*255).save(output/f'{name}-{label}.png')
        record = {'case':name,'style':style,'point':point,'seconds':elapsed,'candidates':candidates,
                  'selected':candidates[chosen] if chosen is not None else None,
                  'oracle_upper_bound':candidates[oracle] if oracle is not None else None}
        report_rows.append(record)
        print(json.dumps({k:v for k,v in record.items() if k!='candidates'},ensure_ascii=True),flush=True)
        edge=cv2.morphologyEx((target>127).astype(np.uint8),cv2.MORPH_GRADIENT,np.ones((3,3),np.uint8))>0
        for column,mask in enumerate([np.zeros((h,w),bool),target>127,default_mask,oracle_mask]):
            view=rgb.copy();view[mask]=(view[mask]*.55+np.array([120,100,250])*.45).astype(np.uint8)
            view[edge]=[0,190,70]
            thumb=Image.fromarray(view).resize((300,300));px,py=point[0]*300/w,point[1]*300/h
            ImageDraw.Draw(thumb).ellipse((px-3,py-3,px+3,py+3),fill='red',outline='white')
            x,y=column*300,case_index*330;sheet.paste(thumb,(x,y))
            draw.text((x+4,y+305),name+' '+['RGB','Target','Highest model score','Oracle upper bound'][column],fill='black')
        del result
    sheet.save(output/'comparison.jpg')
    sheet.crop((0,0,1200,990)).save(output/'main-comparison.jpg')
    report={'model':'PartGLEE RN50 official checkpoint','device':'cpu','strict_checkpoint_load':True,
            'checkpoint_sha256':hashlib.sha256(checkpoint.read_bytes()).hexdigest(),
            'objects':OBJECTS,'parts':PARTS,'cases':report_rows,
            'note':'Eight fixed clicks on three familiar RGB images; proposals at 640 short edge with fixed garment vocabulary. Click filters part masks by point containment; highest raw class score is selected without answer mask. Targets used only in scoring/display. Oracle is post-hoc upper bound, not auto accuracy. Custom missing top-k counts use official PACO limits. Full CLIP weights loaded from official checkpoint, excluding training-only teacher. CPU device substitutions/upstream attention fallback only; no training, no cloud, no production activation. Not an external blind test.'}
    (output/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')

if __name__=='__main__':
    main()
