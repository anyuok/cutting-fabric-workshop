"""White CAD sheets need filled outer outlines, not photographic subject matting."""
import cv2
import numpy as np
from PIL import Image


def detect_flat_pattern(image):
    """Return a preview-size L mask and region count, or None for uncertain inputs.

    Internal text, grain lines, seam allowances and red cutting guides remain opaque.
    This does not infer which internal closed lines should become production holes.
    """
    if min(image.size)<96:return None
    gray=image.convert('L')
    gray.thumbnail((4096,4096),Image.Resampling.LANCZOS)
    g=np.asarray(gray)
    if np.mean(g>=235)<.95:return None
    ink=(g<250).astype(np.uint8)*255
    density=np.count_nonzero(ink)/ink.size
    if not .0005<density<.12:return None
    ink=cv2.morphologyEx(ink,cv2.MORPH_CLOSE,np.ones((3,3),np.uint8))
    curves,_=cv2.findContours(ink,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
    curves=[c for c in curves if ink.size*.001<cv2.contourArea(c)<ink.size*.6 and min(cv2.boundingRect(c)[2:])>12]
    if not 3<=len(curves)<=200:return None
    # A solid light object is not a closed, mostly empty CAD outline.
    for curve in curves:
        x,y,w,h=cv2.boundingRect(curve)
        local=np.zeros((h,w),np.uint8)
        cv2.drawContours(local,[curve-[x,y]],-1,255,-1)
        if np.count_nonzero(ink[y:y+h,x:x+w][local>0])/np.count_nonzero(local)>.22:return None
    alpha=np.zeros_like(g)
    cv2.drawContours(alpha,curves,-1,255,-1)
    if not .1<np.count_nonzero(alpha)/alpha.size<.93:return None
    return Image.fromarray(alpha),len(curves)
