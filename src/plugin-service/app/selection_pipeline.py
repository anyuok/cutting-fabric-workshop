"""Explicit input/region constraints for optional candidates and local refinement."""
import cv2
import numpy as np
from app.semantic_selection import validate_point


def canonical_rgb(image):
    if image.ndim!=3 or image.shape[2] not in (3,4):raise ValueError('模型输入应为 RGB 或 RGBA 图片')
    if image.shape[2]==3:return image.copy()
    alpha=image[:,:,3:4].astype(np.uint16)
    return ((image[:,:,:3].astype(np.uint16)*alpha+255*(255-alpha)+127)//255).astype(np.uint8)


def region_mask(value,shape,name):
    if value is None:return np.ones(shape,bool)
    if value.shape!=shape:raise ValueError(name+'尺寸与图片不一致')
    return value>127


def checked_points(points,width,height):
    if not isinstance(points,list) or len(points)>256:raise ValueError('提示点数量或格式无效')
    for point in points:validate_point(point,width,height)
    return points


def candidate_region(image,point,scope=None,foreground=None):
    h,w=image.shape[:2];validate_point(point,w,h)
    allowed=region_mask(scope,(h,w),'部位范围')&region_mask(foreground,(h,w),'前景蒙版')
    if not allowed[int(point[1]),int(point[0])]:raise ValueError('请在可见服装和部位范围内部点击')
    bounds=(0,0,w,h)
    if scope is not None:
        ys,xs=np.where(allowed);bounds=(int(xs.min()),int(ys.min()),int(xs.max())+1,int(ys.max())+1)
    left,top,right,bottom=bounds;crop=image[top:bottom,left:right].copy()
    # Only explicit scope changes contextual inference. Foreground alone clips results.
    if scope is not None:crop[~allowed[top:bottom,left:right]]=255
    return crop,[point[0]-left,point[1]-top],bounds,allowed


def restore_candidates(masks,bounds,allowed):
    left,top,right,bottom=bounds
    if masks.ndim!=3 or masks.shape[1:]!=(bottom-top,right-left):raise ValueError('候选裁剪尺寸无效，原选区未修改')
    result=np.zeros((len(masks),*allowed.shape),np.uint8)
    result[:,top:bottom,left:right]=masks;result[:,~allowed]=0
    return result


def bounded_refinement(seed,refined,positive=None,negative=None,scope=None,foreground=None):
    if seed.ndim!=2 or refined.shape!=seed.shape or not np.any(seed>127):raise ValueError('精修蒙版为空或尺寸不一致')
    h,w=seed.shape
    positive=checked_points(positive or [],w,h);negative=checked_points(negative or [],w,h)
    binary=(seed>127).astype(np.uint8)
    if any(not binary[int(y),int(x)] for x,y in positive) or any(binary[int(y),int(x)] for x,y in negative):
        raise ValueError('提示点与当前选区冲突，请先修正选区或撤销提示，再精修')
    radius=max(2,round(min(h,w)*.006))
    kernel=cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(radius*2+1,radius*2+1))
    inner=cv2.erode(binary,kernel)>0;outer=cv2.dilate(binary,kernel)>0
    band=outer&~inner&region_mask(scope,(h,w),'部位范围')&region_mask(foreground,(h,w),'前景蒙版')
    output=seed.copy();output[band]=refined[band]
    for x,y in positive+negative:output[int(y),int(x)]=seed[int(y),int(x)]
    changed=output!=seed
    return output,dict(radius=radius,changed_pixels=int(changed.sum()),changes_outside_band=int(np.count_nonzero(changed&~band)))
