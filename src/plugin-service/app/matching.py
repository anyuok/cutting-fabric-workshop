"""Generate actual image proposals, then rank by flat-piece silhouette.

Shape similarity is a retrieval score, never a calibrated accuracy probability.
"""
import hashlib,threading
import cv2,numpy as np
from app.smart import predict
from app.guidance import part_boxes

def normalized(mask,angle=0,mirror=False):
    points=cv2.findNonZero((mask>127).astype(np.uint8))
    if points is None:return np.zeros((128,128),np.uint8)
    x,y,w,h=cv2.boundingRect(points);a=mask[y:y+h,x:x+w]
    scale=90/max(w,h);a=cv2.resize(a,(max(1,round(w*scale)),max(1,round(h*scale))))
    if mirror:a=cv2.flip(a,1)
    c=np.zeros((128,128),np.uint8);yy=(128-a.shape[0])//2;xx=(128-a.shape[1])//2;c[yy:yy+a.shape[0],xx:xx+a.shape[1]]=a
    return cv2.warpAffine(c,cv2.getRotationMatrix2D((64,64),angle,1),(128,128))>127

def variants(template):
    base=normalized(template).astype(np.uint8)*255
    return [cv2.warpAffine(cv2.flip(base,1) if flip else base,cv2.getRotationMatrix2D((64,64),angle,1),(128,128))>127 for flip in [False,True] for angle in range(0,360,15)]

def compare_variants(shapes,candidate):
    b=normalized(candidate)
    return float(max(np.count_nonzero(a&b)/max(1,np.count_nonzero(a|b)) for a in shapes))

def shape_similarity(template,candidate):return compare_variants(variants(template),candidate)

def rank_masks(template,candidates):
    shapes=variants(template)
    rows=[{'candidate':i,'shape_score':compare_variants(shapes,m),'model_score':float(s)} for i,(m,s) in enumerate(candidates)]
    return sorted(rows,key=lambda r:r['shape_score']*.9+min(1,max(0,r['model_score']))*.1,reverse=True)

def outline_mask(image):
    gray=cv2.cvtColor(image,cv2.COLOR_RGB2GRAY);ink=(gray<180).astype(np.uint8)*255
    curves,_=cv2.findContours(ink,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
    if not curves:raise ValueError('裁片缩略图中没有可匹配的轮廓')
    mask=np.zeros_like(gray);cv2.drawContours(mask,[max(curves,key=cv2.contourArea)],-1,255,-1)
    if np.count_nonzero(mask)<20:raise ValueError('裁片轮廓太小，请选择清晰的独立裁片')
    return mask

_lock=threading.Lock();_key=None;_proposals=[]
def image_proposals(image):
    global _key,_proposals
    from app.trained_predictor import active_job
    key=(hashlib.sha256(image.tobytes()).hexdigest(),active_job())
    # ponytail: one-image cache; use bounded per-project caches only if concurrent work is introduced.
    with _lock:
        if key==_key:return _proposals
        predict(image,[],[])
        from app import smart
        allowed=smart._model.allowed.copy();upper=smart._model.upper_mask.copy();h,w=allowed.shape
        points=cv2.findNonZero(allowed)
        if points is None:raise ValueError('尚未找到服饰区域，请先手动圈定或导入已有边界 PSD')
        x,y,bw,bh=cv2.boundingRect(points);prompts=[]
        for box in part_boxes(upper).values():
            p=[(box[0]+box[2])/2,(box[1]+box[3])/2]
            if allowed[min(h-1,int(p[1])),min(w-1,int(p[0]))]:prompts.append((p,box))
        for yy in np.linspace(y+bh*.1,y+bh*.9,7):
            for xx in np.linspace(x+bw*.1,x+bw*.9,5):
                if allowed[min(h-1,int(yy)),min(w-1,int(xx))]:prompts.append(([float(xx),float(yy)],None))
        output=[];small=[]
        for p,box in prompts:
            masks,scores,_=predict(image,[p],[],box)
            for mask,score in zip(masks,scores):
                if score<.45 or np.count_nonzero(mask)<h*w*.0005:continue
                thumb=cv2.resize(mask,(96,96),interpolation=cv2.INTER_NEAREST)>127
                if any(np.count_nonzero(thumb&a)/max(1,np.count_nonzero(thumb|a))>.90 for a in small):continue
                small.append(thumb);output.append((mask,float(score)))
        if not output:raise ValueError('未产生可靠候选，请手动粗圈后精修')
        _key=key;_proposals=output[:100]
        return _proposals
