import json
from pathlib import Path
import cv2,numpy as np
from PIL import Image,ImageDraw
from psd_tools import PSDImage

def extract_pattern_regions(image):
    gray=cv2.cvtColor(image,cv2.COLOR_RGB2GRAY)
    ink=(gray<200).astype(np.uint8)*255
    ink=cv2.morphologyEx(ink,cv2.MORPH_CLOSE,np.ones((3,3),np.uint8))
    contours,hierarchy=cv2.findContours(ink,cv2.RETR_TREE,cv2.CHAIN_APPROX_SIMPLE)
    if hierarchy is None:return []
    area=image.shape[0]*image.shape[1];result=[]
    for i,c in enumerate(contours):
        parent=hierarchy[0,i,3];a=cv2.contourArea(c);x,y,w,h=cv2.boundingRect(c)
        if parent<0 or a<max(600,area*.002) or a>area*.95 or min(w,h)<12:continue
        depth=0;p=parent
        while p>=0:depth+=1;p=hierarchy[0,p,3]
        if depth%2!=1:continue
        result.append({'bbox':[x,y,x+w,y+h],'area':a,'contour':cv2.approxPolyDP(c,1.5,True).reshape(-1,2).tolist()})
    return sorted(result,key=lambda r:(r['bbox'][1]//100,r['bbox'][0]))

def layer_paths(layer,size):
    w,h=size;out=[]
    if not layer.vector_mask:return out
    for path in layer.vector_mask.paths:
        nodes=[]
        for k in path:
            if not hasattr(k,'anchor'):continue
            nodes.append([k.anchor[1]*w,k.anchor[0]*h,k.preceding[1]*w,k.preceding[0]*h,k.leaving[1]*w,k.leaving[0]*h])
        if len(nodes)>=3:out.append(nodes)
    return out
