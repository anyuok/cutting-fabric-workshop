"""Convert bottom-to-top Photoshop panel masks to disjoint visible regions."""
import numpy as np

def visible_panels(masks):
    if not masks:return []
    arrays=[np.asarray(mask) for mask in masks]
    shape=arrays[0].shape
    if len(shape)!=2 or any(mask.shape!=shape for mask in arrays):raise ValueError('裁片蒙版尺寸不一致')
    occupied=np.zeros(shape,bool);result=[None]*len(arrays)
    for i in range(len(arrays)-1,-1,-1):
        binary=arrays[i]>127
        result[i]=(binary&~occupied).astype(np.uint8)*255
        occupied|=binary
    return result
