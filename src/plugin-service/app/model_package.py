"""Portable tensor-only archives. Never unpickle an uploaded model."""
import hashlib,io,json,math,shutil,uuid,zipfile
from pathlib import Path
import numpy as np

LIMIT=512*1024*1024
ARCH='sam2-hiera-tiny-original'

def identity(assets):
    base=assets/'training_runtime/checkpoints/sam2_hiera_tiny.pt'
    meta=json.loads((assets/'training_runtime/manifest.json').read_text(encoding='utf-8'))
    return {'architecture':ARCH,'commit':meta['commit'],'base_sha256':hashlib.sha256(base.read_bytes()).hexdigest()}

def export_model(folder,assets):
    import torch
    state=json.loads((folder/'state.json').read_text(encoding='utf-8'))
    if state['status']!='completed':raise ValueError('请等待训练完成再导出模型')
    weights=torch.load(folder/'candidate.pt',map_location='cpu',weights_only=True)['model']
    payload=io.BytesIO();np.savez(payload,**{key:value.detach().cpu().numpy() for key,value in weights.items()})
    raw=payload.getvalue()
    manifest=dict(identity(assets),format=1,weights_sha256=hashlib.sha256(raw).hexdigest(),validation={k:state.get(k) for k in ('eligible','smoke','baseline_iou','candidate_iou','baseline_by_prompt','candidate_by_prompt','gate')})
    gate=manifest['validation'].get('gate')
    if isinstance(gate,dict):
        # Keep the decision and a bounded preview; full cases stay in validation_report.json.
        preview={k:gate[k] for k in ('eligible','cases','baseline_mean','candidate_mean') if k in gate}
        preview['reasons']=[str(x)[:200] for x in gate.get('reasons',[])[:20]]
        preview['regressions']=[{**r,'part':str(r.get('part',''))[:100],'prompt':str(r.get('prompt',''))[:20]} for r in gate.get('regressions',[])[:20]]
        preview['regression_count']=len(gate.get('regressions',[]))
        manifest['validation']['gate']=preview
    result=io.BytesIO()
    with zipfile.ZipFile(result,'w') as z:
        z.writestr('manifest.json',json.dumps(manifest,ensure_ascii=False));z.writestr('weights.npz',raw)
    return result.getvalue()

def import_model(stream,root,assets):
    import torch
    with zipfile.ZipFile(stream) as z:
        if sorted(z.namelist())!=['manifest.json','weights.npz']:raise ValueError('模型包内容不正确')
        if z.getinfo('manifest.json').file_size>65536 or z.getinfo('weights.npz').file_size>LIMIT:raise ValueError('模型包超出大小限制')
        manifest=json.loads(z.read('manifest.json'));raw=z.read('weights.npz')
    if manifest.get('format')!=1 or any(manifest.get(k)!=v for k,v in identity(assets).items()):raise ValueError('模型架构或基础版本不兼容')
    if hashlib.sha256(raw).hexdigest()!=manifest.get('weights_sha256'):raise ValueError('模型文件校验失败')
    with zipfile.ZipFile(io.BytesIO(raw)) as inner:
        if sum(i.file_size for i in inner.infolist())>LIMIT:raise ValueError('模型张量超出大小限制')
    expected=torch.load(assets/'training_runtime/checkpoints/sam2_hiera_tiny.pt',map_location='cpu',weights_only=True)['model']
    weights={}
    with np.load(io.BytesIO(raw),allow_pickle=False) as arrays:
        if set(arrays.files)!=set(expected):raise ValueError('模型张量名称不匹配')
        for key,template in expected.items():
            value=arrays[key]
            if value.shape!=tuple(template.shape) or value.dtype!=template.numpy().dtype or not np.isfinite(value).all():raise ValueError('模型张量形状、类型或数值无效')
            weights[key]=torch.from_numpy(value.copy())
    validation=manifest.get('validation') or {}
    baseline=validation.get('baseline_iou');candidate=validation.get('candidate_iou')
    valid=lambda v:isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v) and 0<=v<=1
    gate=validation.get('gate')
    if gate is not None and not isinstance(gate,dict):raise ValueError('模型验证报告格式不正确')
    eligible=bool(validation.get('eligible') is True and validation.get('smoke') is False and valid(baseline) and valid(candidate) and candidate>baseline+.001 and (gate is None or gate.get('eligible') is True))
    ident=uuid.uuid4().hex;parent=root/'local_data/training';parent.mkdir(parents=True,exist_ok=True)
    temp=parent/('.import-'+ident);temp.mkdir()
    try:
        torch.save({'model':weights},temp/'candidate.pt')
        state={**validation,'status':'completed','eligible':eligible,'smoke':not eligible,'imported':True,'stage':'已导入模型，尚未启用','note':'验证指标来自导出电脑，未在本机复测；启用前请检查新图片效果'}
        (temp/'state.json').write_text(json.dumps(state,ensure_ascii=False),encoding='utf-8')
        (temp/'manifest.json').write_text(json.dumps(manifest),encoding='utf-8')
        temp.rename(parent/ident)
    finally:
        if temp.exists():shutil.rmtree(temp)
    return ident
