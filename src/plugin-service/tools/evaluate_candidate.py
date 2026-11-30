"""Compare base/candidate on held-out images at original resolution."""
import argparse,hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'training_runtime/sam2'))
import numpy as np
from PIL import Image
import torch
from app.evaluation import mask_metrics
from app.training_prompts import make_prompt
from sam2.build_sam import build_sam2
from sam2.sam2_image_predictor import SAM2ImagePredictor

def image_hash(path):return hashlib.sha256(np.array(Image.open(path).convert('RGB')).tobytes()).hexdigest()

def main():
    parser=argparse.ArgumentParser();parser.add_argument('config');parser.add_argument('candidate');parser.add_argument('output');args=parser.parse_args()
    config=json.loads(Path(args.config).read_text(encoding='utf-8'))
    training={image_hash(r['image']) for r in config['train']};validation={image_hash(r['image']) for r in config['validation']}
    if not validation or training&validation:raise ValueError('验证集为空或与训练原图重合')
    torch.set_num_threads(4);rows=[];output=Path(args.output);output.parent.mkdir(parents=True,exist_ok=True)
    for label,checkpoint in [('base',ROOT/'training_runtime/checkpoints/sam2_hiera_tiny.pt'),('candidate',Path(args.candidate))]:
        model=build_sam2('configs/sam2/sam2_hiera_t.yaml',str(checkpoint),device='cpu',apply_postprocessing=False)
        predictor=SAM2ImagePredictor(model);last=None
        for i,row in enumerate(config['validation']):
            image=np.array(Image.open(row['image']).convert('RGB'));target=np.array(Image.open(row['mask']).convert('L'))
            if row['image']!=last:predictor.set_image(image);last=row['image']
            for mode in ('point','stroke','box'):
                coords,labels=make_prompt(target,mode)
                masks,scores,_=predictor.predict(point_coords=coords,point_labels=labels,multimask_output=False)
                prediction=masks[0].astype(np.uint8)*255
                rows.append({'model':label,'part':row['part'],'sample':i,'prompt':mode,**mask_metrics(prediction,target),'quality':float(scores[0])})
        del predictor,model
    summary={}
    for label in ('base','candidate'):
        summary[label]={}
        for mode in ('point','stroke','box','all'):
            group=[r for r in rows if r['model']==label and (mode=='all' or r['prompt']==mode)]
            summary[label][mode]={metric:float(np.mean([r[metric] for r in group])) for metric in ('iou','boundary_f1_2px')}
    report={'train_sources':len(training),'validation_sources':len(validation),'note':'原图尺寸；按人工目标蒙版生成点/内划线/框提示，不提供负点。属于交互提示评估，不能视为无提示自动识别或所有新款泛化验收。仅一个验证原图时证据范围有限。','summary':summary,'samples':rows}
    output.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(summary))

if __name__=='__main__':main()
