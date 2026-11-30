import cv2
import numpy as np

def segment(image, positive, negative, tolerance=30):
    h,w=image.shape[:2]
    lab=cv2.cvtColor(image,cv2.COLOR_RGB2LAB)
    result=np.zeros((h,w),np.uint8)
    for point in positive:
        x,y=np.clip(np.round(point).astype(int),[0,0],[w-1,h-1])
        work=lab.copy(); flood=np.zeros((h+2,w+2),np.uint8)
        cv2.floodFill(work,flood,(int(x),int(y)),(0,0,0),(tolerance,)*3,(tolerance,)*3,cv2.FLOODFILL_MASK_ONLY | cv2.FLOODFILL_FIXED_RANGE | (255<<8))
        result |= flood[1:-1,1:-1]
    if negative and positive:
        seeds=np.full((h,w),cv2.GC_PR_BGD,np.uint8)
        seeds[result>0]=cv2.GC_PR_FGD
        for points,value in [(positive,cv2.GC_FGD),(negative,cv2.GC_BGD)]:
            for x,y in points: cv2.circle(seeds,(int(x),int(y)),3,value,-1)
        cv2.grabCut(image,seeds,None,np.zeros((1,65)),np.zeros((1,65)),3,cv2.GC_INIT_WITH_MASK)
        result=np.where((seeds==1)|(seeds==3),255,0).astype(np.uint8)
    return result

def polygon_mask(w,h,points):
    mask=np.zeros((h,w),np.uint8)
    if len(points)>=3: cv2.fillPoly(mask,[np.round(points).astype(np.int32)],255)
    return mask

def contours(mask,smooth=2):
    curves,_=cv2.findContours(mask,cv2.RETR_LIST,cv2.CHAIN_APPROX_SIMPLE)
    return [cv2.approxPolyDP(c,float(smooth),True).reshape(-1,2).tolist() for c in curves if cv2.contourArea(c)>8]
