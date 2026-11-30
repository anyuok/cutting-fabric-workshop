"""Offline fresh-image click benchmark. PSD labels are used only for scoring."""
import hashlib,json,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'training_runtime/unsamv2/sam2'))
import cv2,numpy as np,torch
from PIL import Image
from app.evaluation import mask_metrics
from sam2.build_sam import build_sam2
from sam2.sam2_image_predictor import SAM2ImagePredictor

def main():
    torch.set_num_threads(4)
    folder=ROOT/'reference/independent-psd-check';output=ROOT/'reference/model-comparison/unsamv2';output.mkdir(parents=True,exist_ok=True)
    checkpoint=ROOT/'models/unsamv2/unsamv2_plus_verified.pt'
    if checkpoint.stat().st_size!=188689844:raise ValueError('模型尚未完整下载')
    model=build_sam2('configs/unsamv2_small.yaml',str(checkpoint),device='cpu')
    predictor=SAM2ImagePredictor(model);image=np.array(Image.open(folder/'image.png').convert('RGB'))
    start=time.perf_counter();predictor.set_image(image);encoder=time.perf_counter()-start
    rows=[]
    data=json.loads((folder/'manifest.json').read_text(encoding='utf-8'))['validation']
    for r in data:
        if r['part'] not in ('右门襟','左门襟','领右','领左'):continue
        target=np.array(Image.open(r['mask']).convert('L'));y,x=np.unravel_index(cv2.distanceTransform((target>127).astype(np.uint8),cv2.DIST_L2,5).argmax(),target.shape)
        for level in (.1,.2,.3,.5,.7):
            start=time.perf_counter();masks,scores,logits=predictor.predict(point_coords=np.array([[x,y]],np.float32),point_labels=np.array([1]),multimask_output=True,gra=level)
            best=int(np.argmax(scores))
            refined,quality,_=predictor.predict(point_coords=np.array([[x,y]],np.float32),point_labels=np.array([1]),multimask_output=False,gra=level,mask_input=logits[best:best+1])
            mask=refined[0].astype(np.uint8)*255
            file=f'{len(rows):02d}.png';Image.fromarray(mask).save(output/file)
            rows.append({'part':r['part'],'point':[int(x),int(y)],'granularity':level,'quality':float(quality[0]),'seconds':time.perf_counter()-start,**mask_metrics(mask,target),'mask':file})
            print(json.dumps(rows[-1],ensure_ascii=True),flush=True)
    report={'model':'UnSAMv2+ author weights','checkpoint_sha256':hashlib.sha256(checkpoint.read_bytes()).hexdigest(),'encoder_seconds':encoder,'note':'仅一个正点；不输入PSD路径、负点、目标框或历史蒙版。不同granularity分开报告，按目标IoU挑最佳粒度仅是上界，不能作为自动选择精度。','cases':rows}
    (output/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')

if __name__=='__main__':main()
