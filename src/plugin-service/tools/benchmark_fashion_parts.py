"""Evaluate clothing-part proposals on pixels; never load PSD paths into inference."""
import json,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import cv2,numpy as np,torch
from PIL import Image
from app.evaluation import mask_metrics
from rfdetr import RFDETRSegSmall

def main():
    torch.set_num_threads(4)
    checkpoint=ROOT/'models/fashion-parts/checkpoint_best_ema.pth'
    metadata=torch.load(checkpoint,map_location='cpu',weights_only=True);names=metadata['args']['class_names']
    model=RFDETRSegSmall(pretrain_weights=str(checkpoint),device='cpu',num_classes=46)
    folder=ROOT/'reference/independent-psd-check';output=ROOT/'reference/model-comparison/fashion-parts';output.mkdir(parents=True,exist_ok=True)
    start=time.perf_counter();detections=model.predict(Image.open(folder/'image.png').convert('RGB'),threshold=.1);elapsed=time.perf_counter()-start
    proposals=[]
    for i,(mask,category,score) in enumerate(zip(detections.mask,detections.class_id,detections.confidence)):
        mask=mask.astype(np.uint8)*255;name=names[int(category)];file=f'proposal-{i:03d}.png';Image.fromarray(mask).save(output/file)
        proposals.append({'name':name,'score':float(score),'mask':file})
    rows=[]
    for r in json.loads((folder/'manifest.json').read_text(encoding='utf-8'))['validation']:
        if r['part'] not in ('右门襟','左门襟','领右','领左'):continue
        target=np.array(Image.open(r['mask']).convert('L'));y,x=np.unravel_index(cv2.distanceTransform((target>127).astype(np.uint8),cv2.DIST_L2,5).argmax(),target.shape)
        matches=[]
        for proposal in proposals:
            if proposal['name'] not in ('lapel','collar'):continue
            m=np.array(Image.open(output/proposal['mask']));_,labels=cv2.connectedComponents((m>127).astype(np.uint8))
            component=labels[y,x]
            if not component:continue
            m=(labels==component).astype(np.uint8)*255
            matches.append({**proposal,**mask_metrics(m,target),'area':int(np.count_nonzero(m))})
        matches.sort(key=lambda v:(v['area'],-v['score']))
        rows.append({'part':r['part'],'point':[int(x),int(y)],'click_candidate':matches[0] if matches else None,'all_candidates':matches})
    report={'model':'RF-DETR-Seg Small Fashionpedia','seconds':elapsed,'proposals':proposals,'cases':rows}
    (output/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report,ensure_ascii=True),flush=True)

if __name__=='__main__':main()
