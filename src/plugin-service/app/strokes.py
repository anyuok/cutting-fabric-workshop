import numpy as np
import cv2

def subtract_region(before,target):
    # Clean only around this removal, never globally discard other small pieces.
    target=(target>127).astype(np.uint8)*255
    area=np.count_nonzero(target)
    if not area:return before.copy()
    h,w=target.shape;radius=max(1,min(5,round(min(h,w)/333)))
    kernel=cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(radius*2+1,radius*2+1))
    target=cv2.morphologyEx(target,cv2.MORPH_CLOSE,kernel)
    count,labels,stats,_=cv2.connectedComponentsWithStats(255-target)
    limit=max(32,min(2048,area*.03))
    for i in range(1,count):
        x,y,bw,bh,size=stats[i]
        if size<=limit and x>0 and y>0 and x+bw<w and y+bh<h:target[labels==i]=255
    after=before.copy();after[target>0]=0
    near=cv2.dilate(target,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(radius*6+1,radius*6+1)))>0
    opened=cv2.morphologyEx(after,cv2.MORPH_OPEN,kernel)
    after[near&(opened==0)]=0
    count,labels,stats,_=cv2.connectedComponentsWithStats(after)
    for i in range(1,count):
        if stats[i,cv2.CC_STAT_AREA]<=limit:
            region=labels==i
            if np.all(near[region]):after[region]=0
    return after

def merge_region(before,target,mode,clean=True):
    if before.shape!=target.shape:raise ValueError('选区尺寸不一致')
    if mode=='keep':return np.maximum(before,target)
    if mode=='remove':return subtract_region(before,target) if clean else np.where(target>127,0,before).astype(np.uint8)
    raise ValueError('请选择保留或去除')
