"""Generate reproducible image-space SAM prompts from reviewed masks."""
import cv2
import numpy as np


def make_prompt(mask,mode,seed=0,with_negative=False):
    binary=(mask>0).astype(np.uint8)
    if not binary.any():raise ValueError('训练蒙版为空')
    if mode not in ('point','stroke','box'):raise ValueError('未知训练提示')
    rng=np.random.default_rng(seed);h,w=binary.shape
    distance=cv2.distanceTransform(binary,cv2.DIST_L2,5)
    inside=np.argwhere(binary & (distance>=max(1,float(distance.max())*.4)))
    y,x=inside[rng.integers(len(inside))];points=[[float(x),float(y)]];labels=[1]
    if mode=='stroke':
        # A straight interior stroke stops at the first boundary on either side.
        best=[]
        for angle in np.linspace(0,np.pi,8,endpoint=False):
            line=[]
            for sign in (-1,1):
                half=[]
                for step in range(1,max(h,w)):
                    px=int(round(x+sign*step*np.cos(angle)));py=int(round(y+sign*step*np.sin(angle)))
                    if not (0<=px<w and 0<=py<h and binary[py,px]):break
                    half.append([float(px),float(py)])
                line=(half[::-1]+points) if sign==-1 else line+half
            if len(line)>len(best):best=line
        if best:points=[best[i] for i in np.unique(np.linspace(0,len(best)-1,min(6,len(best))).astype(int))];labels=[1]*len(points)
    ring=cv2.dilate(binary,np.ones((7,7),np.uint8)) & (1-binary)
    outside=np.argwhere(ring)
    if with_negative and len(outside):
        for i in rng.choice(len(outside),size=min(2,len(outside)),replace=False):
            ny,nx=outside[i];points.append([float(nx),float(ny)]);labels.append(0)
    if mode=='box':
        ys,xs=np.where(binary);pad=int(rng.integers(0,4))
        points.extend([[max(0,float(xs.min()-pad)),max(0,float(ys.min()-pad))],[min(w-1,float(xs.max()+pad)),min(h-1,float(ys.max()+pad))]])
        labels.extend([2,3])
    return np.asarray(points,np.float32),np.asarray(labels,np.int32)
