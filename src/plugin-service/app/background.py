"""Dedicated foreground matting, independent from clothing part labels."""
from pathlib import Path
import threading
import hashlib
import cv2
import numpy as np
from app.runtime import module_available
ort=None
try:
    if module_available('onnxruntime'):
        import onnxruntime as ort
except Exception:
    ort=None  # Missing or unloadable native wheel: degrade without killing startup.

_session=None
_key=None
_alpha=None
_lock=threading.Lock()
def remove_background(image):
    global _session,_key,_alpha
    if ort is None:raise ValueError('当前部署未包含模型，无法自动去背景')
    with _lock:
        key=(image.shape,hashlib.sha256(image.tobytes()).digest())
        if key==_key:return _alpha.copy()
        if _session is None:
            options=ort.SessionOptions();options.intra_op_num_threads=4;options.log_severity_level=3
            # BiRefNet has multi-GB temporary activations; release them between edits.
            options.enable_cpu_mem_arena=False
            _session=ort.InferenceSession(str(Path(__file__).resolve().parents[1]/'models/background.onnx'),options,providers=['CPUExecutionProvider'])
        rgb=cv2.resize(image,(1024,1024)).astype(np.float32)/255
        rgb=(rgb-np.array([.485,.456,.406],np.float32))/np.array([.229,.224,.225],np.float32)
        result=_session.run(None,{'input_image':rgb.transpose(2,0,1)[None]})[0][0,0]
        alpha=1/(1+np.exp(-np.clip(result,-30,30)))
        alpha=cv2.resize(alpha,(image.shape[1],image.shape[0]),interpolation=cv2.INTER_LINEAR)
        alpha[alpha<.03]=0;alpha[alpha>.97]=1
        _alpha=(alpha*255).astype(np.uint8);_key=key
        return _alpha.copy()
