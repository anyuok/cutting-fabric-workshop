"""Reproduce PSD auto-trace measurements and overlays using one source file."""
import argparse,io,json,time,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import cv2,numpy as np
from PIL import Image,ImageDraw
from psd_tools import PSDImage
from app.psd_import import read_regions
from app.curve_fit import prepare_pattern_alpha


def sample(paths):
    result=[]
    for path in paths:
        parts=[]
        for i,a in enumerate(path):
            b=path[(i+1)%len(path)]
            controls=np.array([a[:2],a[4:6] if len(a)==6 else a[:2],b[2:4] if len(b)==6 else b[:2],b[:2]])
            count=max(8,int(np.linalg.norm(np.diff(controls,axis=0),axis=1).sum()*2)+1)
            t=np.linspace(0,1,count)[:,None];u=1-t
            parts.append(u**3*controls[0]+3*u*u*t*controls[1]+3*u*t*t*controls[2]+t**3*controls[3])
        result.append(np.vstack(parts))
    return result


def main():
    parser=argparse.ArgumentParser();parser.add_argument('source');parser.add_argument('output');args=parser.parse_args()
    out=Path(args.output);out.mkdir(parents=True,exist_ok=True)
    began=time.perf_counter()
    with open(args.source,'rb') as f:result=read_regions(f)
    elapsed=time.perf_counter()-began
    (out/'import.json').write_text(json.dumps(result,ensure_ascii=False),encoding='utf-8')
    psd=PSDImage.open(args.source);sx=result['width']/psd.width;sy=result['height']/psd.height
    layers=list(psd.descendants())
    rows=[]
    image=Image.open(io.BytesIO(__import__('base64').b64decode(result['image'].split(',')[1]))).convert('RGBA')
    image.thumbnail((1100,1500));scale=image.width/result['width']
    yy,xx=np.indices((image.height,image.width));checker=np.where(((xx//10+yy//10)%2)[...,None],230,250).astype('uint8');checker=np.repeat(checker,3,axis=2)
    before=Image.fromarray(checker).convert('RGBA');before.alpha_composite(image)
    overlay=before.copy();draw=ImageDraw.Draw(overlay)
    for index,r in enumerate(result['regions']):
        curves=sample(r['paths']);color=tuple(int(c) for c in cv2.cvtColor(np.uint8([[[index*179//max(1,len(result['regions'])),220,170]]]),cv2.COLOR_HSV2RGB)[0,0])
        for points in curves:draw.line([tuple(p*scale) for p in points]+[tuple(points[0]*scale)],fill=(*color,255),width=2)
        for c in r['paths']:
            for n in c:
                x,y=n[0]*scale,n[1]*scale;draw.rectangle((x-1,y-1,x+1,y+1),fill=(220,40,30,255))
        row={'id':r['id'],'name':r['name'],'source':r['source'],'curves':len(curves),'anchors':sum(map(len,r['paths']))}
        if r['source']=='alpha':
            layer=layers[r['layer_index']];rgba=np.array(layer.topil().convert('RGBA'));alpha=rgba[:,:,3]
            if layer.mask and not layer.mask.disabled:
                local=Image.new('L',layer.size,layer.mask.background_color);local.paste(layer.mask.topil(),(layer.mask.left-layer.left,layer.mask.top-layer.top));alpha=(alpha.astype('uint16')*np.array(local)//255).astype('uint8')
            raw=(alpha>127).astype('uint8')*255
            raw,notches=prepare_pattern_alpha(raw,rgba[:,:,:3])
            row['notch_count']=notches
            original=[np.array([[p[0]/sx-layer.left,p[1]/sy-layer.top] for p in c]) for c in curves]
            rounded=[np.rint(c).astype('int32') for c in original]
            fitted=np.zeros_like(raw);cv2.fillPoly(fitted,rounded,255)
            iou=float(np.count_nonzero((fitted>0)&(raw>0))/np.count_nonzero((fitted>0)|(raw>0)))
            contours,h=cv2.findContours(raw,cv2.RETR_CCOMP,cv2.CHAIN_APPROX_NONE);valid=[];ignored=0
            for j,c in enumerate(contours):
                parent=h[0,j,3]
                if parent<0:
                    if cv2.contourArea(c)>=64:valid.append(c)
                elif cv2.contourArea(c)>=max(16,cv2.contourArea(contours[parent])*.0005) and min(cv2.boundingRect(c)[2:])>=6:valid.append(c)
                else:ignored+=1
            padding=32
            target=np.zeros((raw.shape[0]+padding*2,raw.shape[1]+padding*2),np.uint8);cv2.drawContours(target,[c+padding for c in valid],-1,255,1)
            traced=np.zeros_like(target);cv2.polylines(traced,[c+padding for c in rounded],True,255,1)
            dt=cv2.distanceTransform(255-target,cv2.DIST_L2,cv2.DIST_MASK_PRECISE)
            dr=cv2.distanceTransform(255-traced,cv2.DIST_L2,cv2.DIST_MASK_PRECISE)
            row.update(iou=iou,boundary_max_original_px=max(float(dt[traced>0].max()),float(dr[target>0].max())),ignored_tiny_holes=ignored)
        rows.append(row)
        anchor=r['paths'][0][0];draw.text((anchor[0]*scale+4,anchor[1]*scale+4),str(index+1),fill=(220,0,0,255))
    before.convert('RGB').save(out/'before.png');overlay.convert('RGB').save(out/'after.png')
    pair=Image.new('RGB',(before.width*2,before.height));pair.paste(before,(0,0));pair.paste(overlay,(before.width,0));pair.save(out/'comparison.png')
    report={'source':args.source,'original_size':result['original_size'],'work_size':[result['width'],result['height']],'seconds':elapsed,'regions':len(rows),'auto_count':result['auto_count'],'notch_count':result.get('notch_count',0),'rows':rows,'warnings':result['warnings']}
    report['worst_boundary']=max((r for r in rows if 'boundary_max_original_px' in r),key=lambda r:r['boundary_max_original_px'],default=None)
    (out/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False))


if __name__=='__main__':main()
