"""Research local normalization / line evidence before changing frontend behavior."""
import json
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from app.evaluation import mask_metrics

out=ROOT/'reference/model-comparison/frontend-line-maps';out.mkdir(parents=True,exist_ok=True)
cases=json.loads((ROOT/'reference/frontend-heldout/cases.json').read_text(encoding='utf-8'))['cases'];inputs=[]
for style in sorted({r['style'] for r in cases}):
    subset=[r for r in cases if r['style']==style];gray=cv2.cvtColor(np.array(Image.open(subset[0]['image']).convert('RGB')),cv2.COLOR_RGB2GRAY).astype(np.float32)
    blur=cv2.blur(gray,(3,3));edge=np.zeros_like(blur);edge[1:-1,1:-1]=np.maximum(np.abs(blur[1:-1,2:]-blur[1:-1,:-2]),np.abs(blur[2:,1:-1]-blur[:-2,1:-1]))
    fields={'original':edge}
    for radius in (9,25):
        mean=cv2.blur(edge,(radius*2+1,radius*2+1));fields[f'local-{radius}']=np.where(edge>=2,edge*12/(mean+4),0)
    lines=cv2.createLineSegmentDetector().detect(blur.astype(np.uint8))[0];line_map=np.zeros_like(edge)
    if lines is not None:
        for line in lines[:,0,:]:
            a,b=line[:2],line[2:];length=float(np.linalg.norm(b-a))
            if length<20:continue
            cv2.line(line_map,tuple(np.round(a).astype(int)),tuple(np.round(b).astype(int)),min(45,15+length*.15),2)
    fields['lines']=np.maximum(edge,line_map);fields['lines-local']=np.maximum(fields['local-9'],line_map)
    paths={}
    for name,field in fields.items():
        path=out/f'{style}-{name}.float32';field.astype(np.float32).tofile(path);paths[name]=str(path)
    inputs.append({'style':style,'fields':paths,'points':[{'id':r['id'],'point':r['point']} for r in subset]})
(out/'inputs.json').write_text(json.dumps(inputs,ensure_ascii=False),encoding='utf-8')
subprocess.run(['node',str(ROOT/'reference/experiment_line_maps.cjs')],cwd=ROOT,check=True)
rows=json.loads((out/'paths.json').read_text(encoding='utf-8'));by_id={r['id']:r for r in cases}
for row in rows:
    case=by_id[row['id']];row.update(style=case['style'],part=case['part']);mask=np.zeros((1000,1000),np.uint8)
    if row['result']:cv2.fillPoly(mask,[np.array(row['result']['path'],np.int32)],255)
    row.update(mask_metrics(mask,np.array(Image.open(case['target']).convert('L'))));Image.fromarray(mask).save(out/f"{row['id']}-{row['variant']}.png")
summary={}
for variant in inputs[0]['fields']:
    summary[variant]={style:float(np.mean([r['iou'] for r in rows if r['variant']==variant and r['style']==style])) for style in {r['style'] for r in cases}}
(out/'report.json').write_text(json.dumps({'note':'Image-only edge variants with fixed radial bias .015. RGB source / fixed click only; PSD scoring labels never enter the JS process. Style3 development, 4/5 un-tuned. Line detector is research-only OpenCV, not a frontend dependency.','summary':summary,'cases':rows},ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(summary,ensure_ascii=True,indent=2))
