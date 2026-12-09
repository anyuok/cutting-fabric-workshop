"""Local SAM 2 ONNX inference. RGB input, cached image embedding."""
import hashlib
import threading
from pathlib import Path
import cv2
import numpy as np
from app.runtime import module_available
ort=None
try:
    if module_available('onnxruntime'):
        import onnxruntime as ort
except Exception:
    ort=None  # Missing or unloadable (e.g. macOS too old for the wheel).
from app.learning import mask_prompt,apply_corrections

def resized_labels(logits,width,height):
    # Avoid materializing all class logits at full photo resolution at once.
    best=cv2.resize(logits[0],(width,height));labels=np.zeros((height,width),np.uint8)
    for i in range(1,len(logits)):
        score=cv2.resize(logits[i],(width,height));higher=score>best
        np.copyto(best,score,where=higher);labels[higher]=i
    return labels

def selection_scope(allowed,scope):
    if scope is None:return allowed
    if scope.shape!=allowed.shape:raise ValueError('前景蒙版与图片尺寸不一致')
    return (scope>127).astype(np.uint8)

def clean_mask(mask,positive):
    mask=cv2.morphologyEx(mask,cv2.MORPH_CLOSE,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(3,3)))
    _,labels,stats,_=cv2.connectedComponentsWithStats(mask)
    h,w=mask.shape
    keep={int(labels[min(h-1,max(0,int(y))),min(w-1,max(0,int(x)))]) for x,y in positive}
    keep.discard(0)
    if keep:mask=np.isin(labels,list(keep)).astype(np.uint8)*255
    n,holes,stats,_=cv2.connectedComponentsWithStats(255-mask)
    limit=max(64,np.count_nonzero(mask)*.003)
    for i in range(1,n):
        x,y,bw,bh,area=stats[i]
        if area<limit and x>0 and y>0 and x+bw<w and y+bh<h:mask[holes==i]=255
    return mask

def choose_candidate(masks,scores,positive,negative):
    h,w=masks.shape[-2:]
    valid=[]
    for i,m in enumerate(masks):
        inside=lambda p: m[min(h-1,max(0,int(p[1]))),min(w-1,max(0,int(p[0])))]>0
        if all(inside(p) for p in positive) and not any(inside(p) for p in negative):valid.append(i)
    if not valid: return int(np.argmax(scores))
    best=max(float(scores[i]) for i in valid)
    plausible=[i for i in valid if scores[i]>=max(.55,best-.30) and np.count_nonzero(masks[i]>0)>h*w*.001]
    return min(plausible or valid,key=lambda i:np.count_nonzero(masks[i]>0))

class SmartSegmenter:
    def __init__(self,model_folder=None):
        if ort is None:raise ValueError('当前部署未包含模型运行时（onnxruntime），智能识别不可用')
        folder=Path(model_folder) if model_folder else Path(__file__).resolve().parents[1]/'models'
        options=ort.SessionOptions();options.intra_op_num_threads=4;options.log_severity_level=3
        options.enable_cpu_mem_arena=False
        self.encoder=ort.InferenceSession(str(folder/'encoder.onnx'),options,providers=['CPUExecutionProvider'])
        self.decoder=ort.InferenceSession(str(folder/'decoder.onnx'),options,providers=['CPUExecutionProvider'])
        self.clothing=ort.InferenceSession(str(Path(__file__).resolve().parents[1]/'models'/'clothing.onnx'),options,providers=['CPUExecutionProvider'])
        self.key=None;self.features=None;self.lock=threading.Lock()
    def predict(self,image,positive,negative,box=None,previous=None,correction=None,manual_region=False,scope=None):
        with self.lock:
            key=hashlib.sha256(image.tobytes()).digest()
            if key!=self.key:
                cloth=cv2.resize(image,(512,512),interpolation=cv2.INTER_LINEAR).astype(np.float32)/255
                cloth=(cloth-np.array([.485,.456,.406],np.float32))/np.array([.229,.224,.225],np.float32)
                logits=self.clothing.run(None,{self.clothing.get_inputs()[0].name:cloth.transpose(2,0,1)[None]})[0][0]
                labels=resized_labels(logits,image.shape[1],image.shape[0])
                self.upper_mask=np.isin(labels,[1,4,17])
                self.allowed=np.isin(labels,[1,4,5,6,7,8,9,10,17]).astype(np.uint8)
                self.allowed=cv2.dilate(self.allowed,np.ones((5,5),np.uint8))
                rgb=cv2.resize(image,(1024,1024)).astype(np.float32)/255
                rgb=(rgb-np.array([.485,.456,.406],np.float32))/np.array([.229,.224,.225],np.float32)
                self.features=self.encoder.run(None,{'image':rgb.transpose(2,0,1)[None]});self.key=key
            h,w=image.shape[:2]
            allowed=selection_scope(self.allowed,scope)
            if not positive:return [allowed*255],[1.0],0
            for x,y in positive:
                if not manual_region and not allowed[min(h-1,max(0,int(y))),min(w-1,max(0,int(x)))]:
                    if scope is not None:raise ValueError('划线经过了已去除的背景，请在可见目标内部划一小段；漏抠区域可先修正去背景')
                    raise ValueError('该位置未识别为服饰，请点帽子、衣身或袖子内部；边缘漏识别可用钢笔或保留笔刷修正')
            points=np.array(positive+negative,np.float32)[None]
            points*=np.array([1024/w,1024/h],np.float32)
            labels=np.array([[1]*len(positive)+[0]*len(negative)],np.float32)
            if box:
                points=np.concatenate([points,np.array(box,np.float32).reshape(1,2,2)*np.array([1024/w,1024/h],np.float32)],axis=1)
                labels=np.concatenate([labels,np.array([[2,3]],np.float32)],axis=1)
            prompt,has_prompt=mask_prompt(previous)
            f0,f1,embed=self.features
            masks,scores=self.decoder.run(None,{'image_embed':embed,'high_res_feats_0':f0,'high_res_feats_1':f1,'point_coords':points,'point_labels':labels,'mask_input':prompt,'has_mask_input':has_prompt})
            masks=np.array([cv2.resize(m,(w,h)) for m in masks[0]])
            if not manual_region:masks[:,allowed==0]=-100
            index=choose_candidate(masks,scores[0],positive,negative)
            output=[]
            for m in masks:
                result=clean_mask((m>0).astype(np.uint8)*255,positive)
                if scope is not None and not manual_region:result[allowed==0]=0
                output.append(apply_corrections(result,correction))
            return output,scores[0].tolist(),index

_model=None
def predict(image,positive,negative,box=None,previous=None,correction=None,manual_region=False,scope=None):
    global _model
    if _model is None:_model=SmartSegmenter()
    from app.trained_predictor import active_job,predict as trained_predict
    job=active_job()
    if job and positive:
        _model.predict(image,[],[])
        h,w=image.shape[:2]
        allowed=selection_scope(_model.allowed,scope)
        if not manual_region and any(not allowed[min(h-1,max(0,int(y))),min(w-1,max(0,int(x)))] for x,y in positive):
            if scope is not None:raise ValueError('划线经过了已去除的背景，请在可见目标内部划线')
            raise ValueError('该位置未识别为服饰，请点目标内部，边缘漏选可用钢笔或像素笔刷修正')
        return trained_predict(job,image,positive,negative,box,previous,correction,None if manual_region else allowed.copy())
    return _model.predict(image,positive,negative,box,previous,correction,manual_region,scope)
