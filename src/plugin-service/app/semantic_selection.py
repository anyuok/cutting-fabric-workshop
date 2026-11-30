"""Run optional local candidate models without importing their dependencies here."""
import os
import atexit
import hashlib
import re
import subprocess
import tempfile
import threading
import time
import uuid
from pathlib import Path

import numpy as np
from PIL import Image
from app.runtime import ASSET_ROOT, data_root
from app.candidate_worker import CandidateWorker

_running = threading.Lock()
_resident=CandidateWorker()
atexit.register(_resident.close)
MODEL_LABELS = {'semantic-sam':'Semantic-SAM', 'partglee':'PartGLEE'}


def input_key(image):
    digest=hashlib.sha256(str((image.shape,str(image.dtype))).encode())
    digest.update(image.tobytes())
    return digest.hexdigest()


def request_ident(value=None):
    if value is None:return uuid.uuid4().hex
    if not isinstance(value,str) or not re.fullmatch('[0-9a-f]{32}',value):raise ValueError('候选请求编号无效')
    return value


def candidate_status(ident):return _resident.status(request_ident(ident))
def cancel_candidate(ident):return _resident.cancel(request_ident(ident))


def validate_model(model):
    if model not in ('semantic-sam', 'partglee'):
        raise ValueError('请选择 Semantic-SAM 或 PartGLEE')
    return model


def inference_size(width, height):
    scale = min(640/min(width,height), 1536/max(width,height))
    return max(1,round(width*scale)), max(1,round(height*scale))


def validate_point(point, width, height):
    if (not isinstance(point, list) or len(point) != 2 or
            any(isinstance(v, bool) or not isinstance(v, (int, float)) or not np.isfinite(v) for v in point) or
            not 0 <= point[0] < width or not 0 <= point[1] < height):
        raise ValueError('请在图片内部点击一个部位')
    return point


def read_result(path, shape, expected_count=6):
    with np.load(path, allow_pickle=False) as result:
        masks, scores = result['masks'], result['scores']
    count=len(masks) if masks.ndim==3 else -1
    if (not 0<=count<=6 or (expected_count is not None and count!=expected_count) or
            masks.shape != (count, *shape) or masks.dtype != np.uint8 or
            not np.isin(masks, [0, 255]).all() or scores.shape != (count,) or not np.isfinite(scores).all()):
        raise ValueError('本地候选输出无效，原选区未修改')
    return masks, scores.tolist()


def semantic_candidates(image, point, model='semantic-sam', *, request_id=None, telemetry=None):
    validate_model(model)
    ident=request_ident(request_id)
    label=MODEL_LABELS[model]
    h, w = image.shape[:2]
    validate_point(point, w, h)
    if h * w > 25_000_000 or max(h, w) > 20000:
        raise ValueError('候选预览请使用不超过2500万像素、长边不超过20000像素的图片')
    env = ASSET_ROOT/'training_runtime/semantic_eval_env'
    python = env/('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
    worker,weight = ('semantic_candidates.py','models/semantic-sam/swint_only_sam_many2many.pth') if model=='semantic-sam' else ('partglee_candidates.py','models/partglee/PartGLEE_RN50.pth')
    checkpoint = ASSET_ROOT/weight
    if not python.is_file() or not checkpoint.is_file():
        raise ValueError(label+' 本地试用环境未安装；可关闭候选选片继续使用原工具')
    if not _running.acquire(blocking=False):
        raise ValueError('本地候选模型正在处理另一张图片，请稍后重试')
    try:
        folder = data_root()/'local_data/semantic-tmp'
        folder.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=folder) as temp:
            source, output = Path(temp)/'image.png', Path(temp)/'result.npz'
            variables = dict(os.environ, PYTHONUTF8='1', HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1')
            if model=='semantic-sam':
                started=time.perf_counter()
                source=Path(temp)/'image.npy';np.save(source,image,allow_pickle=False)
                script=ASSET_ROOT/'tools/semantic_resident.py'
                fingerprints=[python,checkpoint,script,Path(__file__),ASSET_ROOT/'training_runtime/semantic_sam/configs/semantic_sam_only_sa-1b_swinT.yaml']
                signature=tuple((str(p),p.stat().st_size,p.stat().st_mtime_ns) for p in fingerprints)
                try:
                    stats=_resident.execute([str(python),'-u',str(script),'--serve'],signature,
                                            dict(id=ident,key=input_key(image),input=str(source),output=str(output),point=point),
                                            env=variables,cwd=ASSET_ROOT,log_path=data_root()/'local_data/semantic-worker.log',timeout=90)
                except (TimeoutError,RuntimeError,OSError) as error:raise ValueError(str(error)) from error
                if telemetry is not None:telemetry.update({k:v for k,v in stats.items() if k in ('feature_cache_hit','model_inference_ms','pid','process_reused')},candidate_total_ms=(time.perf_counter()-started)*1000)
                return read_result(output,(h,w))
            # PartGLEE remains isolated; do not retain two large CPU models simultaneously.
            _resident.close()
            Image.fromarray(image).save(source)
            try:
                result = subprocess.run([str(python), str(ASSET_ROOT/'tools'/worker),
                                         str(source), str(output), str(point[0]), str(point[1])],
                                        cwd=ASSET_ROOT, env=variables, capture_output=True, text=True,
                                        encoding='utf-8', errors='replace', timeout=90,
                                        creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
            except subprocess.TimeoutExpired as error:
                raise ValueError('候选识别超过90秒，已停止；原选区未修改，请稍后重试') from error
            if result.returncode:
                raise ValueError(label+' 候选识别未完成：'+result.stderr[-800:])
            if not output.is_file():
                raise ValueError('本地模型没有生成候选，原选区未修改')
            return read_result(output, (h, w), expected_count=6 if model=='semantic-sam' else None)
    finally:
        _running.release()
