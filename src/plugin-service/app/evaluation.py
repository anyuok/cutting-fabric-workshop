import cv2
import numpy as np

def mask_metrics(prediction,target):
    a=prediction>127;b=target>127
    intersection=np.count_nonzero(a&b);union=np.count_nonzero(a|b)
    def edge(m):
        return cv2.morphologyEx(m.astype(np.uint8),cv2.MORPH_GRADIENT,np.ones((3,3),np.uint8))>0
    ea,eb=edge(a),edge(b);kernel=np.ones((5,5),np.uint8)
    near_a=cv2.dilate(ea.astype(np.uint8),kernel)>0;near_b=cv2.dilate(eb.astype(np.uint8),kernel)>0
    precision=np.count_nonzero(ea&near_b)/max(1,np.count_nonzero(ea));recall=np.count_nonzero(eb&near_a)/max(1,np.count_nonzero(eb))
    return {'iou':float(intersection/max(1,union)),'boundary_f1_2px':float(2*precision*recall/max(1e-9,precision+recall))}
