"""Offline single-click probe. Numbers are evaluation locations, not inference rules."""
import json,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'training_runtime/unsamv2/sam2'))
import numpy as np
import torch
from PIL import Image,ImageDraw
from sam2.build_sam import build_sam2
from sam2.sam2_image_predictor import SAM2ImagePredictor

def main():
    torch.set_num_threads(4)
    model=build_sam2('configs/unsamv2_small.yaml',str(ROOT/'models/unsamv2/unsamv2_plus_verified.pt'),device='cpu')
    predictor=SAM2ImagePredictor(model)
    cases=json.loads((ROOT/'reference/panel-review/numbered-baseline.json').read_text())
    level=float(sys.argv[1]) if len(sys.argv)>1 else .2
    folder=ROOT/'reference/panel-review'/f'unsam-numbered-{level}';folder.mkdir(exist_ok=True)
    sources={'front':ROOT/'local_data/uploads/d31b794f3c2348949fd8e456431f2a8b/image.bin','back':ROOT/'reference/back-hoodie/source.png'}
    report=[]
    for case in cases:
        image=Image.open(sources[case['name']]).convert('RGB');rgb=np.array(image);predictor.set_image(rgb)
        points=[r['point'] for r in case['result']]
        sheet=Image.new('RGB',(1000,((len(points)+3)//4)*280),'white')
        for i,point in enumerate(points):
            start=time.perf_counter()
            with torch.inference_mode():
                masks,scores,logits=predictor.predict(point_coords=np.array([point],np.float32),point_labels=np.array([1]),multimask_output=True,gra=level)
                best=int(np.argmax(scores))
                refined,quality,_=predictor.predict(point_coords=np.array([point],np.float32),point_labels=np.array([1]),multimask_output=False,gra=level,mask_input=logits[best:best+1])
            mask=refined[0].astype(bool)
            Image.fromarray(mask.astype(np.uint8)*255).save(folder/f"{case['name']}-{i+1}.png")
            overlay=rgb.copy();overlay[mask]=(overlay[mask]*.55+np.array([120,100,255])*.45).astype(np.uint8)
            thumb=Image.fromarray(overlay).resize((250,250));draw=ImageDraw.Draw(thumb)
            x,y=point;draw.ellipse((x/4-3,y/4-3,x/4+3,y/4+3),fill='red')
            tx,ty=i%4*250,i//4*280;sheet.paste(thumb,(tx,ty));ImageDraw.Draw(sheet).text((tx+5,ty+252),f"{i+1}: fixed gra={level}",fill='black')
            row={'image':case['name'],'part':i+1,'area':int(mask.sum()),'quality':float(quality[0]),'includes':[j+1 for j,(x,y) in enumerate(points) if mask[y,x]],'seconds':time.perf_counter()-start}
            report.append(row);print(json.dumps(row),flush=True)
        sheet.save(folder/f"{case['name']}-montage.jpg")
    (folder/'report.json').write_text(json.dumps({'granularity':level,'note':'Fixed granularity for all cases. No annotation masks, boxes, negatives or history. Areas/scores do not measure accuracy.','cases':report},indent=2),encoding='utf-8')

if __name__=='__main__':main()
