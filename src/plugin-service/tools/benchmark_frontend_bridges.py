"""Bounded experiment: thin image edges + tangent-compatible gap completion."""
import json,sys
from pathlib import Path
import cv2,numpy as np
from PIL import Image
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from app.evaluation import mask_metrics

def bridge_edges(edge,gap):
    if not gap:return edge.copy(),0
    binary=(edge>0).astype(np.uint8);neighbors=cv2.filter2D(binary,cv2.CV_16S,np.ones((3,3),np.int16))-binary
    ys,xs=np.where((binary>0)&(neighbors==1));directions=[]
    for x,y in zip(xs,ys):
        top,left=max(0,y-6),max(0,x-6);yy,xx=np.where(binary[top:y+7,left:x+7]);dx=x-float((xx+left).mean());dy=y-float((yy+top).mean());length=np.hypot(dx,dy);directions.append((dx/max(1e-6,length),dy/max(1e-6,length)))
    points=np.c_[xs,ys];directions=np.array(directions);pairs=[]
    for i,(x,y) in enumerate(points):
        delta=points-points[i];length=np.linalg.norm(delta,axis=1);valid=np.where((length>2)&(length<=gap)&(np.arange(len(points))>i))[0]
        for j in valid:
            u=delta[j]/length[j];a=float(u@directions[i]);b=float(-u@directions[j])
            if a>=.65 and b>=.65:pairs.append((length[j]*(3-a-b),i,j))
    result=edge.copy();used=set();count=0
    for _,i,j in sorted(pairs):
        if i in used or j in used:continue
        a,b=points[i],points[j];steps=max(abs(b-a))+1;xx=np.round(np.linspace(a[0],b[0],steps)).astype(int);yy=np.round(np.linspace(a[1],b[1],steps)).astype(int)
        if np.count_nonzero(edge[yy[2:-2],xx[2:-2]])>max(1,(steps-4)*.2):continue
        cv2.line(result,tuple(a),tuple(b),255,1);used.update([i,j]);count+=1
    return result,count

def main():
    out=ROOT/'reference/model-comparison/frontend-bridges';out.mkdir(parents=True,exist_ok=True)
    cases=json.loads((ROOT/'reference/frontend-heldout/cases.json').read_text(encoding='utf-8'))['cases'];rows=[]
    for style in sorted({r['style'] for r in cases}):
        group=[r for r in cases if r['style']==style];rgb=np.array(Image.open(group[0]['image']).convert('RGB'));gray=cv2.GaussianBlur(cv2.cvtColor(rgb,cv2.COLOR_RGB2GRAY),(3,3),.8)
        for low,high in [(6,18),(12,36),(20,60)]:
            edges=cv2.Canny(gray,low,high,L2gradient=True)
            for gap in [0,12,24,36]:
                connected,count=bridge_edges(edges,gap);_,labels=cv2.connectedComponents((connected==0).astype(np.uint8),connectivity=4);border=set(np.r_[labels[0],labels[-1],labels[:,0],labels[:,-1]])
                for case in group:
                    x,y=case['point'];label=labels[y,x];mask=((labels==label)&(label>0)&(label not in border)).astype(np.uint8)*255
                    row={'id':case['id'],'style':style,'part':case['part'],'low':low,'high':high,'gap':gap,'bridges':count,**mask_metrics(mask,np.array(Image.open(case['target']).convert('L')))};rows.append(row)
                    Image.fromarray(mask).save(out/f"{case['id']}-{low}-{gap}.png")
    summary={f'{low}-{gap}':{style:float(np.mean([r['iou'] for r in rows if r['low']==low and r['gap']==gap and r['style']==style])) for style in sorted({r['style'] for r in rows})} for low in [6,12,20] for gap in [0,12,24,36]}
    (out/'report.json').write_text(json.dumps({'note':'Image-only edge / tangent gap completion. No target paths supplied to the edge algorithm. All configurations reported; no per-case best-candidate oracle.','summary':summary,'cases':rows},ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(summary,ensure_ascii=True,indent=2))
if __name__=='__main__':main()
