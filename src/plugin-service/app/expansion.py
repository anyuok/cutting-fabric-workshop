"""Directional SAM proposals plus image-edge growth, without garment presets."""
import cv2,numpy as np
from app.smart import predict

def stroke_focus(points,width,height):
    p=np.asarray(points,np.float32)
    if len(p)<3:return None
    length=float(np.linalg.norm(p[-1]-p[0]))
    if length<max(12,np.hypot(width,height)*.07):return None
    if np.linalg.norm(np.diff(p,axis=0),axis=1).sum()>length*1.8:return None
    axis=(p[-1]-p[0])/length;normal=np.array([-axis[1],axis[0]])
    corners=np.array([point+side*normal*length*.2+end*axis*length*.5 for point,end in [(p[0],-1),(p[-1],1)] for side in [-1,1]])
    hull=cv2.convexHull(corners.astype(np.int32));mask=np.zeros((height,width),np.uint8);cv2.fillConvexPoly(mask,hull,255)
    lo=np.maximum(corners.min(0),0);hi=np.minimum(corners.max(0),[width-1,height-1])
    return dict(mask=mask,box=[*lo.tolist(),*hi.tolist()],axis=axis,normal=normal,length=length,center=p.mean(0))

def fill_region(mask,scope=None):
    out=np.zeros_like(mask);curves,_=cv2.findContours(mask,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
    cv2.drawContours(out,curves,-1,255,-1)
    if scope is not None:out[scope<128]=0
    return out

def rank_regions(candidates,points,geometry):
    h,w=geometry['mask'].shape;length=geometry['length'];rows=[]
    scale=min(1,256/max(h,w));size=(max(1,round(w*scale)),max(1,round(h*scale)))
    focus=cv2.resize(geometry['mask'],size,interpolation=cv2.INTER_NEAREST)
    for mask,score,name in candidates:
        small=cv2.resize(mask,size,interpolation=cv2.INTER_NEAREST);ys,xs=np.nonzero(small>127)
        if not len(xs):continue
        coverage=np.mean([mask[min(h-1,max(0,round(y))),min(w-1,max(0,round(x)))]>127 for x,y in points])
        if coverage<.8:continue
        area=len(xs)/(scale*scale);locality=np.mean(focus[ys,xs]>0)
        projection=(np.stack([xs,ys],1)/scale-geometry['center'])@geometry['axis']
        extent=min(1,np.ptp(projection)/max(1,length*1.6))
        thickness=min(1,area/max(1,length*length*.3))
        contour,_=cv2.findContours(small,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
        hull=cv2.convexHull(np.concatenate(contour)) if contour else None
        solidity=min(1,len(xs)/max(1,cv2.contourArea(hull))) if hull is not None else 0
        value=.35*float(score)+.3*coverage+.15*extent+.2*locality+.1*solidity-.1*np.sqrt(area/(length*length))-.2*(1-thickness)
        rows.append(dict(mask=mask,score=float(score),name=name,rank=float(value)))
    return sorted(rows,key=lambda r:r['rank'],reverse=True)

def seam_regions(image,proposals,points,geometry,scope,negative):
    """Grow from interior hints until image edges compete with neighboring regions."""
    h,w=image.shape[:2];scale=min(1,1000/max(h,w));size=(max(1,round(w*scale)),max(1,round(h*scale)))
    rgb=cv2.GaussianBlur(cv2.resize(image,size),(3,3),0);p=np.asarray(points,np.float32)*scale
    trim=len(p)//6 if len(p)>=6 else 0;core=p[trim:-1] if trim else p
    length=geometry['length']*scale;normal=geometry['normal'];best=[]
    for base,confidence,_ in proposals:
        if confidence<.5:continue
        domain=fill_region(base,scope);m=cv2.resize(domain,size,interpolation=cv2.INTER_NEAREST)
        foreground=core.tolist()
        if len(core)>1:
            direction=core[-1]-core[-2];direction/=max(.001,np.linalg.norm(direction))
            for distance in np.arange(0,length*.4,2):
                point=core[-1]+direction*distance;x,y=np.round(point).astype(int)
                if not (0<=x<size[0] and 0<=y<size[1] and m[y,x]):break
                foreground.append(point.tolist())
        for sign in [-1,1]:
            for offset in [.22,.32]:
                labels=np.zeros(m.shape,np.int32);labels[m==0]=1
                for x,y in foreground:cv2.circle(labels,(round(x),round(y)),max(1,round(length*.008)),2,-1)
                neighbors=core[len(core)//3:len(core)*2//3]+sign*normal*length*offset
                anchors=0
                for x,y in neighbors:
                    x,y=round(x),round(y)
                    if 0<=x<size[0] and 0<=y<size[1] and m[y,x] and labels[y,x]!=2:
                        cv2.circle(labels,(x,y),max(2,round(length*.016)),1,-1);anchors+=1
                if not anchors:continue
                for x,y in np.asarray(negative,np.float32).reshape(-1,2)*scale:
                    cv2.circle(labels,(round(x),round(y)),max(1,round(length*.008)),1,-1)
                cv2.watershed(rgb,labels);raw=fill_region((labels==2).astype(np.uint8)*255,m)
                variants=[(raw,'接缝分区')]
                curves,_=cv2.findContours(raw,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
                if curves:
                    hull=cv2.convexHull(np.concatenate(curves));area=np.count_nonzero(raw)
                    if cv2.contourArea(hull)<=area*1.25:
                        smooth=np.zeros_like(raw);cv2.fillConvexPoly(smooth,hull,255);smooth[m==0]=0
                        variants.append((smooth,'平滑接缝'))
                for mask,name in variants:
                    coverage=np.mean([mask[min(size[1]-1,max(0,round(y))),min(size[0]-1,max(0,round(x)))]>127 for x,y in core])
                    area=np.count_nonzero(mask)
                    if coverage<.9 or area<length*length*.04 or area>length*length*1.5:continue
                    if any(mask[min(size[1]-1,max(0,round(y*scale))),min(size[0]-1,max(0,round(x*scale)))]>127 for x,y in negative):continue
                    rank=.4*coverage+.2*float(confidence)-.2*np.sqrt(area/max(1,length*length))
                    thumb=cv2.resize(mask,(128,128),interpolation=cv2.INTER_NEAREST)>127
                    duplicate=next((i for i,r in enumerate(best) if np.count_nonzero(thumb&r['thumb'])/max(1,np.count_nonzero(thumb|r['thumb']))>.975),None)
                    row=dict(mask=mask.copy(),thumb=thumb,score=float(confidence),name=name,rank=float(rank))
                    if duplicate is not None:
                        if best[duplicate]['rank']>=rank:continue
                        best.pop(duplicate)
                    best.append(row);best.sort(key=lambda r:r['rank'],reverse=True);best=best[:6]
    result=[]
    for row in best:
        mask=cv2.resize(row['mask'],(w,h),interpolation=cv2.INTER_NEAREST)
        if scope is not None:mask[scope<128]=0
        if any(mask[min(h-1,max(0,round(y))),min(w-1,max(0,round(x)))]>127 for x,y in negative):continue
        result.append(dict(mask=mask,score=row['score'],name=row['name'],rank=row['rank']))
    return result

def stroke_regions(image,points,negative,box=None,scope=None,predictor=predict):
    masks,scores,index=predictor(image,points,negative,box,scope=scope)
    geometry=stroke_focus(points,image.shape[1],image.shape[0])
    if geometry is None:return masks,scores,index,['模型候选']*len(masks),False
    candidates=[(m,s,'模型候选') for m,s in zip(masks,scores)];focused=[]
    trim=len(points)//6 if len(points)>=6 else 0;core=points[trim:-1] if trim else points
    p=np.asarray(points,np.float32);lo=p.min(0);hi=p.max(0);length=geometry['length'];h,w=image.shape[:2]
    boxes=[box] if box is not None else [[max(0,lo[0]-length*width),max(0,lo[1]-length*.05),min(w-1,hi[0]+length*width),min(h-1,hi[1]+length*.3)] for width in [.18,.28]]
    for focus in boxes:
        regional,confidence,_=predictor(image,core,negative,focus,scope=scope)
        focused.extend((m,s,'局部区域') for m,s in zip(regional,confidence))
    candidates.extend(focused)
    def respects_negative(row):
        mask=row[0]
        return not any(mask[min(h-1,max(0,round(y))),min(w-1,max(0,round(x)))]>127 for x,y in negative)
    candidates=[row for row in candidates if respects_negative(row)]
    seams=seam_regions(image,focused,points,geometry,scope,negative)
    ranked=rank_regions(candidates,points,geometry)
    if not seams and not ranked:return masks,scores,index,['模型候选']*len(masks),False
    result=[];small=[]
    for row in seams+ranked:
        thumb=cv2.resize(row['mask'],(128,128),interpolation=cv2.INTER_NEAREST)>127
        if any(np.count_nonzero(thumb&a)/max(1,np.count_nonzero(thumb|a))>.97 for a in small):continue
        result.append(row);small.append(thumb)
        if len(result)>=9:break
    # Keep the original model's choice available even when seam-specific ranking rejects its coverage.
    original=(masks[index],scores[index],'原模型候选')
    thumb=cv2.resize(original[0],(128,128),interpolation=cv2.INTER_NEAREST)>127
    if respects_negative(original) and not any(np.count_nonzero(thumb&a)/max(1,np.count_nonzero(thumb|a))>.97 for a in small):
        result=result[:8]+[dict(mask=original[0],score=float(original[1]),name=original[2])]
    return [r['mask'] for r in result],[r['score'] for r in result],0,[r['name'] for r in result],True
