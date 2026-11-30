"""Evaluate confirmed samples; never train or replace model files."""
import argparse,hashlib,json,sys,time
from datetime import datetime
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import cv2
import numpy as np
from PIL import Image
from app.learning import SampleStore
from app.smart import predict
from app.evaluation import mask_metrics

def main():
    parser=argparse.ArgumentParser(description='评估已确认样本；不训练、不替换模型')
    parser.add_argument('--split',choices=['validation','train','all'],default='validation')
    args=parser.parse_args();root=Path(__file__).resolve().parents[1];store=SampleStore(root/'local_data/samples')
    records=[r for r in store.confirmed() if args.split=='all' or r['split']==args.split]
    if not records:parser.exit(1,'没有符合条件的已确认样本；请先收录样本，不会自动使用待检查数据。\n')
    rows=[]
    for r in records:
        folder=store.root/r['id'];image=np.array(Image.open(folder/'image.png').convert('RGB'));target=np.array(Image.open(folder/'mask.png').convert('L'))
        prompts=r.get('prompts') or {};positive=prompts.get('positive') or []
        if not positive:
            distance=cv2.distanceTransform((target>127).astype(np.uint8),cv2.DIST_L2,5);y,x=np.unravel_index(distance.argmax(),distance.shape);positive=[[int(x),int(y)]]
        start=time.perf_counter()
        try:
            masks,scores,index=predict(image,positive,prompts.get('negative',[]),prompts.get('box'))
            rows.append({'id':r['id'],'part':r['part'],'source_hash':r['source_hash'],**mask_metrics(masks[index],target),'seconds':time.perf_counter()-start})
        except Exception as e:rows.append({'id':r['id'],'error':str(e)})
    report={'created_at':datetime.now().isoformat(),'split':args.split,'note':'未反馈目标蒙版或手工锁定区域；仅按记录的点与框提示评估。train/all 结果不可视作独立泛化验收。','model_hashes':{name:hashlib.sha256((root/'models'/name).read_bytes()).hexdigest() for name in ['encoder.onnx','decoder.onnx','clothing.onnx']},'samples':rows}
    good=[r for r in rows if 'iou' in r];report['summary']={'count':len(rows),'failures':len(rows)-len(good),'mean_iou':float(np.mean([r['iou'] for r in good])) if good else None,'mean_boundary_f1_2px':float(np.mean([r['boundary_f1_2px'] for r in good])) if good else None}
    folder=root/'local_data/evaluations';folder.mkdir(parents=True,exist_ok=True);path=folder/(datetime.now().strftime('%Y%m%d-%H%M%S')+'.json');path.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(path);print(json.dumps(report['summary']))
    return 1 if report['summary']['failures'] else 0
if __name__=='__main__':raise SystemExit(main())
