"""Single-positive-click HQ-SAM evaluation; target masks only score the output."""
import json,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'training_runtime/sam_hq'))
import cv2,numpy as np,torch
from PIL import Image
from app.evaluation import mask_metrics
from segment_anything import sam_model_registry,SamPredictor

def main():
    torch.set_num_threads(4)
    checkpoint=ROOT/'models/hq-sam/sam_hq_vit_b.pth'
    model=sam_model_registry['vit_b'](checkpoint=None)
    model.load_state_dict(torch.load(checkpoint,map_location='cpu',weights_only=True));model.to('cpu');model.eval()
    predictor=SamPredictor(model)
    folder=ROOT/'reference/independent-psd-check';output=ROOT/'reference/model-comparison/hq-sam';output.mkdir(parents=True,exist_ok=True)
    image=np.array(Image.open(folder/'image.png').convert('RGB'))
    start=time.perf_counter();predictor.set_image(image);encoder=time.perf_counter()-start;rows=[]
    for r in json.loads((folder/'manifest.json').read_text(encoding='utf-8'))['validation']:
        if r['part'] not in ('右门襟','左门襟','领右','领左'):continue
        target=np.array(Image.open(r['mask']));y,x=np.unravel_index(cv2.distanceTransform((target>127).astype(np.uint8),cv2.DIST_L2,5).argmax(),target.shape)
        for token_only in (False,True):
            for multi in (True,False):
                start=time.perf_counter();masks,scores,_=predictor.predict(point_coords=np.array([[x,y]],np.float32),point_labels=np.array([1]),multimask_output=multi,hq_token_only=token_only)
                elapsed=time.perf_counter()-start
                for candidate in range(len(masks)):
                    mask=masks[candidate].astype(np.uint8)*255;file=f'{len(rows):02d}.png';Image.fromarray(mask).save(output/file)
                    row={'part':r['part'],'hq_only':token_only,'multimask':multi,'candidate':candidate,'selected_by_quality':candidate==int(np.argmax(scores)),'quality':float(scores[candidate]),'seconds':elapsed,**mask_metrics(mask,target),'mask':file};rows.append(row);print(json.dumps(row,ensure_ascii=True),flush=True)
    (output/'report.json').write_text(json.dumps({'model':'HQ-SAM ViT-B','encoder_seconds':encoder,'note':'单正点，无目标边界、目标框、负点或历史蒙版；不同输出设置分别报告，不按答案选择默认结果。','cases':rows},ensure_ascii=False,indent=2),encoding='utf-8')

if __name__=='__main__':main()
