"""Evaluate image-only straight edge fitting; do not enable without evidence."""
import json,subprocess,sys
from pathlib import Path
import cv2,numpy as np
from PIL import Image
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from app.evaluation import mask_metrics
out=ROOT/'reference/model-comparison/frontend-line-snap';out.mkdir(parents=True,exist_ok=True)
cases=json.loads((ROOT/'reference/model-comparison/frontend-browser/report.json').read_text(encoding='utf-8'))['cases'];inputs=[]
for row in cases:
    image=out/(row['style']+'.rgba')
    if not image.exists():image.write_bytes(Image.open(row['image']).convert('RGBA').tobytes())
    mask=out/f"{row['id']}.mask";mask.write_bytes((np.array(Image.open(ROOT/row['prediction']).convert('L'))>127).astype(np.uint8).tobytes());inputs.append({'id':row['id'],'image':str(image),'mask':str(mask)})
(out/'inputs.json').write_text(json.dumps(inputs,ensure_ascii=False),encoding='utf-8');subprocess.run(['node',str(ROOT/'reference/experiment_frontend_line_snap.cjs')],cwd=ROOT,check=True)
rows=json.loads((out/'paths.json').read_text(encoding='utf-8'));by_id={r['id']:r for r in cases}
for row in rows:
    case=by_id[row['id']];mask=np.zeros((1000,1000),np.uint8)
    cv2.fillPoly(mask,[np.round(p).astype(np.int32) for p in row['paths']],255);row.update(style=case['style'],before=case['iou'],**mask_metrics(mask,np.array(Image.open(case['target']).convert('L'))));Image.fromarray(mask).save(out/f"{row['id']}-{row['tolerance']}-{row['radius']}.png")
summary={f'{t}-{r}':{style:float(np.mean([row['iou'] for row in rows if row['tolerance']==t and row['radius']==r and row['style']==style])) for style in {row['style'] for row in rows}} for t in [2,4,6] for r in [4,8]}
(out/'report.json').write_text(json.dumps({'note':'Straight-edge fitting of predicted candidates only. No target geometry enters inference.','summary':summary,'cases':rows},ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(summary,ensure_ascii=True,indent=2))
