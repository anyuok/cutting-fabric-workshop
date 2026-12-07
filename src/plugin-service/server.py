import base64, io, json, os, re, sys, uuid, zipfile, time
from pathlib import Path
from xml.sax.saxutils import escape
import numpy as np
import cv2
from PIL import Image,ImageDraw
from flask import Flask, request, jsonify, send_file, send_from_directory, Response
from app.engine import segment, contours
from app.smart import predict
from app.background import remove_background
from app.psd_export import build_psd,annotate_psd
from app.learning import SampleStore
from app.reference import extract_pattern_regions
from app.guidance import part_boxes
from app.psd_import import read_regions
from app.flat_pattern import detect_flat_pattern
from app.strokes import merge_region
from app.expansion import stroke_regions
from app.matching import outline_mask,image_proposals,rank_masks
from app.training import TrainingJobs
from app.trained_predictor import active_job
from app.runtime import ASSET_ROOT,data_root,module_available
from app.model_package import export_model,import_model
from app.psd_samples import import_psd_samples
from app.semantic_selection import semantic_candidates, validate_point, validate_model, MODEL_LABELS, request_ident, candidate_status, cancel_candidate
from app.selection_pipeline import canonical_rgb, candidate_region, restore_candidates, bounded_refinement, checked_points

def resolve_web_root():
    # Electron / PyInstaller may embed pages under ASSET_ROOT; env wins for tests.
    env=os.environ.get('GARMENT_WEB_ROOT')
    if env:return Path(env).expanduser().resolve()
    bundled=ASSET_ROOT/'plugin-web'/'app'
    if (bundled/'index.html').is_file():return bundled
    if getattr(sys,'frozen',False):
        exe_dir=Path(sys.executable).resolve().parent
        for candidate in (exe_dir/'plugin-web'/'app',exe_dir.parent/'plugin-web'/'app'):
            if (candidate/'index.html').is_file():return candidate
    return Path(__file__).resolve().parent.parent/'plugin-web'/'app'

ROOT=data_root()
ROOT.mkdir(parents=True,exist_ok=True)
WEB_ROOT=resolve_web_root()
app=Flask(__name__,static_folder=str(WEB_ROOT),static_url_path='/app')
samples=SampleStore(ROOT/'local_data'/'samples')
training=TrainingJobs(ROOT,ASSET_ROOT)
app.config['MAX_CONTENT_LENGTH']=None
# Local user-selected images may exceed Pillow's generic web-image pixel threshold.
Image.MAX_IMAGE_PIXELS=None
from app.uploads import register_uploads,uploaded_path
register_uploads(app,ROOT/'local_data/uploads')
from app.ai_cutline_route import register_ai_cutline_export
register_ai_cutline_export(app,ROOT)
def decode(value,mode):
    source=uploaded_path(value,ROOT/'local_data/uploads')
    return np.array(Image.open(source or io.BytesIO(base64.b64decode(value.split(',')[-1]))).convert(mode))
def png(array):
    out=io.BytesIO();Image.fromarray(array).save(out,format='PNG');return out.getvalue()

def model_image(value):
    rgba=decode(value,'RGBA')
    alpha=rgba[:,:,3] if np.any(rgba[:,:,3]<255) else None
    if alpha is None:return rgba[:,:,:3].copy(),None
    return canonical_rgb(rgba),alpha

def request_region(d,name,alpha=None):
    value=decode(d[name],'L') if d.get(name) else None
    if name=='foreground' and alpha is not None:
        if value is not None and value.shape!=alpha.shape:raise ValueError('前景蒙版尺寸与图片不一致')
        value=np.minimum(value,alpha) if value is not None else alpha
    return value

def foreground_model_ready():
    # No-model deployment (Q25 covers both cases): missing onnxruntime package or
    # missing background.onnx weights → /api/foreground degrades instead of failing.
    return (module_available('onnxruntime')
            and (Path(__file__).resolve().parent/'models'/'background.onnx').is_file())
@app.get('/')
def index(): return send_file(WEB_ROOT/'index.html')
@app.get('/api/health')
def health():
    # Local desktop / ops probe only. Not a platform contract field.
    return jsonify(ok=True, local=True, host='127.0.0.1', foreground_model_ready=foreground_model_ready())

@app.post('/auth/login')
def auth_login():
    # Same-origin stand-in for POST {baseUrl}/auth/login. Desktop shell can also call the host directly.
    from app.auth_upstream import AuthUpstreamError, LoginRejected, auth_config_candidates, forward_login, resolve_auth_base
    try:
        raw = request.get_data(cache=False) or b''
        if len(raw) > 8192:
            return jsonify(code='VALIDATION_FAILED', message='登录请求无效'), 400
        try:
            payload = json.loads(raw.decode('utf-8'))
        except (UnicodeError, json.JSONDecodeError):
            return jsonify(code='VALIDATION_FAILED', message='登录请求无效'), 400
        status, content, content_type = forward_login(
            resolve_auth_base(candidates=auth_config_candidates(WEB_ROOT)), payload)
        mime = content_type.split(';', 1)[0].strip() or 'application/json'
        return Response(content, status=status, mimetype=mime)
    except LoginRejected as rejected:
        return jsonify(code=rejected.code, message=rejected.message), rejected.status
    except AuthUpstreamError:
        return jsonify(code='UPSTREAM_UNAVAILABLE', message='请稍后重试。'), 503
    except Exception:
        return jsonify(code='UPSTREAM_UNAVAILABLE', message='请稍后重试。'), 503
@app.get('/guide.md')
def download_guide():return send_file(ASSET_ROOT/'操作指南.md',as_attachment=True,download_name='裁片工坊操作指南.md')
@app.post('/api/segment')
def identify():
    d=request.json; image,alpha=model_image(d['image'])
    masks,scores,index=predict(image,d['positive'],d.get('negative',[]),d.get('box'),decode(d['previous'],'L') if d.get('previous') else None,decode(d['correction'],'RGBA') if d.get('correction') else None,**({'scope':alpha} if alpha is not None else {}))
    options=[dict(mask='data:image/png;base64,'+base64.b64encode(png(m)).decode(),paths=contours(m,d.get('smooth',2)),score=scores[i]) for i,m in enumerate(masks)]
    return jsonify(**options[index],candidates=options,index=index,engine='SAM 2 Tiny · 本地')
@app.post('/api/semantic/candidates')
def semantic_options():
    started=time.perf_counter();d=request.json;ident=request_ident(d.get('request_id'));timing={}
    model=validate_model(d.get('model','semantic-sam'));image,alpha=model_image(d['image'])
    point=validate_point(d.get('point'),image.shape[1],image.shape[0])
    negative=checked_points(d.get('negative',[]),image.shape[1],image.shape[0])
    crop,crop_point,bounds,allowed=candidate_region(image,point,request_region(d,'scope'),request_region(d,'foreground',alpha))
    masks,scores=semantic_candidates(crop,crop_point,model=model,request_id=ident,telemetry=timing)
    masks=restore_candidates(masks,bounds,allowed)
    valid=[i for i,m in enumerate(masks) if not any(m[int(y),int(x)]>127 for x,y in negative)]
    if not valid:raise ValueError('没有满足去除提示的候选，请调整部位范围或继续修正')
    options=[dict(mask='data:image/png;base64,'+base64.b64encode(png(m)).decode(),
                  paths=contours(m,d.get('smooth',2)),score=scores[i],token=i) for i,m in enumerate(masks)]
    timing['api_total_ms']=(time.perf_counter()-started)*1000
    return jsonify(candidates=[options[i] for i in valid],model=model,engine=MODEL_LABELS[model]+' · 本地候选预览',request_id=ident,timings=timing,
                   audit=dict(raw_count=len(masks),returned_count=len(valid),bounds=bounds,rejected_negative=[i for i in range(len(masks)) if i not in valid]))

@app.get('/api/semantic/status/<ident>')
def semantic_progress(ident):return jsonify(candidate_status(ident))

@app.post('/api/semantic/cancel')
def semantic_abort():return jsonify(cancelled=cancel_candidate(request.json.get('request_id')))
@app.post('/api/stroke')
def smart_region_stroke():
    d=request.json;image,source_alpha=model_image(d['image']);before=decode(d['mask'],'L');mode=d.get('mode','keep')
    if mode=='initialize':
        masks,_,_=predict(image,[],[],**({'scope':source_alpha} if source_alpha is not None else {}));m=masks[0]
        return jsonify(mask='data:image/png;base64,'+base64.b64encode(png(m)).decode(),paths=contours(m,d.get('smooth',2)))
    points=d.get('points',[])
    if not points or len(points)>16:raise ValueError('请在目标部位点击或划一小段线')
    scope=request_region(d,'foreground',source_alpha)
    targets,scores,index,names,expanded=stroke_regions(image,points,d.get('negative',[]),d.get('box'),scope=scope,predictor=predict)
    if not np.any(before) and mode=='remove':before=predict(image,[],[],scope=scope)[0][0]
    options=[]
    for i,target in enumerate(targets):
        m=merge_region(before,target,mode,clean=names[i] not in ['接缝分区','平滑接缝'])
        options.append(dict(mask='data:image/png;base64,'+base64.b64encode(png(m)).decode(),paths=contours(m,d.get('smooth',2)),score=scores[i],name=names[i]))
    return jsonify(**options[index],candidates=options,index=index,expanded=expanded)
@app.post('/api/refine')
def refine_selection():
    d=request.json;image,alpha=model_image(d['image']);mask=decode(d['mask'],'L')
    if mask.shape!=image.shape[:2] or not np.any(mask>127):raise ValueError('请先粗圈目标区域，再运行 SAM 精修')
    binary=(mask>127).astype(np.uint8);dist=cv2.distanceTransform(binary,cv2.DIST_L2,5);y,x=np.unravel_index(dist.argmax(),dist.shape)
    bx,by,bw,bh=cv2.boundingRect(binary);pad=max(3,int(max(bw,bh)*.04));h,w=mask.shape
    box=[max(0,bx-pad),max(0,by-pad),min(w-1,bx+bw+pad),min(h-1,by+bh+pad)]
    if not d.get('bounded',False):
        masks,scores,index=predict(image,[[int(x),int(y)]],[],box,mask,None,manual_region=True)
        return jsonify(mask='data:image/png;base64,'+base64.b64encode(png(masks[index])).decode(),paths=contours(masks[index],d.get('smooth',2)),score=scores[index])
    positive=checked_points(d.get('positive',[]),w,h) or [[int(x),int(y)]]
    negative=checked_points(d.get('negative',[]),w,h)
    # Validate intent before inference; never silently drop conflicting prompts.
    bounded_refinement(mask,mask,positive,negative,request_region(d,'scope'),request_region(d,'foreground',alpha))
    masks,scores,index=predict(image,positive,negative,box,mask,None,manual_region=True)
    result,audit=bounded_refinement(mask,masks[index],positive,negative,request_region(d,'scope'),request_region(d,'foreground',alpha))
    return jsonify(mask='data:image/png;base64,'+base64.b64encode(png(result)).decode(),paths=contours(result,d.get('smooth',2)),score=scores[index],refinement=audit)
def style_folder(ident):
    if ident=='style1':raise ValueError('预置数据已停用，请自行上传效果图与裁片图')
    if not re.fullmatch('[a-zA-Z0-9_-]+',ident):raise ValueError('款式编号错误')
    return ROOT/'local_data'/'styles'/ident
@app.post('/api/patterns/match')
def match_pattern():
    d=request.json;image,_=model_image(d['image']);folder=style_folder(d['collection'])
    manifest=json.loads((folder/'manifest.json').read_text(encoding='utf-8'))
    pattern=next((p for p in manifest['patterns'] if p['id']==d['pattern']),None)
    if pattern is None:raise ValueError('请选择已上传的裁片')
    template=outline_mask(np.array(Image.open(folder/pattern['thumbnail']).convert('RGB')))
    known=d.get('known_regions',[])
    if len(known)>100:raise ValueError('已有区域过多')
    proposals=[(decode(r['mask'],'L'),1.) for r in known] if known else image_proposals(image)
    if any(m.shape!=image.shape[:2] for m,_ in proposals):raise ValueError('候选区域与当前图片尺寸不一致')
    ranking=rank_masks(template,proposals)[:6];options=[]
    for row in ranking:
        mask=proposals[row['candidate']][0];ref=known[row['candidate']] if known else {}
        options.append(dict(mask='data:image/png;base64,'+base64.b64encode(png(mask)).decode(),paths=ref.get('paths') or contours(mask,2),name=ref.get('name','模型候选'),shape_score=row['shape_score']))
    if not options:raise ValueError('没有可匹配候选')
    return jsonify(candidates=options,index=0,source='PSD已有边界' if known else 'SAM自动生成',note='轮廓相似度不是准确率，左右对称和变形区域需要检查')
@app.post('/api/patterns/upload')
def upload_patterns():
    files=request.files.getlist('files')
    if not files or len(files)>30:raise ValueError('请选择 1～30 张裁片图')
    prepared=[]
    for f in files:
        im=Image.open(f.stream).convert('RGB')
        im.thumbnail((2400,2400));prepared.append((Path(f.filename.replace('\\','/')).name,im))
    ident=request.form.get('collection') or 'upload-'+uuid.uuid4().hex
    if not re.fullmatch('upload-[0-9a-f]{32}',ident):raise ValueError('请创建新的用户裁片图库')
    folder=style_folder(ident);folder.mkdir(parents=True,exist_ok=True)
    manifest_path=folder/'manifest.json'
    manifest=json.loads(manifest_path.read_text(encoding='utf-8')) if manifest_path.exists() else {'id':ident,'name':'上传的裁片图','width':0,'height':0,'effect':None,'regions':[],'sheets':[],'patterns':[],'mode':'uploaded_patterns'}
    for name,im in prepared:
        sid='sheet-'+uuid.uuid4().hex[:12];im.save(folder/(sid+'.png'))
        manifest['sheets'].append({'id':sid,'name':name,'file':sid+'.png'})
        regions=extract_pattern_regions(np.array(im))
        if not regions:regions=[{'bbox':[0,0,im.width,im.height],'contour':None}]
        for j,r in enumerate(regions):
            pid='pattern-'+uuid.uuid4().hex[:12];box=r['bbox']
            isolated=Image.new('RGB',im.size,'white')
            if r['contour']:
                points=[tuple(v) for v in r['contour']];ImageDraw.Draw(isolated).line(points+[points[0]],fill='black',width=3)
            else:isolated=im.copy()
            thumb=isolated.crop((max(0,box[0]-5),max(0,box[1]-5),min(im.width,box[2]+5),min(im.height,box[3]+5)));thumb.thumbnail((240,240));thumb.save(folder/(pid+'.png'))
            manifest['patterns'].append({'id':pid,'name':f'{name} · 裁片 {j+1}','sheet':name,'sheet_id':sid,'thumbnail':pid+'.png','bbox':box,'whole_sheet':not bool(r['contour'])})
    temp=folder/'manifest.tmp';temp.write_text(json.dumps(manifest,ensure_ascii=False),encoding='utf-8');temp.replace(manifest_path)
    manifest['bindings']=json.loads((folder/'bindings.json').read_text(encoding='utf-8')) if (folder/'bindings.json').exists() else {}
    return jsonify(manifest)
@app.get('/api/styles/<ident>')
def get_style(ident):
    folder=style_folder(ident);d=json.loads((folder/'manifest.json').read_text(encoding='utf-8'))
    d['bindings']=json.loads((folder/'bindings.json').read_text(encoding='utf-8')) if (folder/'bindings.json').exists() else {}
    return jsonify(d)
@app.get('/api/styles/<ident>/asset/<path:filename>')
def style_asset(ident,filename):return send_from_directory(style_folder(ident),filename)
@app.post('/api/styles/<ident>/bindings')
def bind_style(ident):
    folder=style_folder(ident);manifest=json.loads((folder/'manifest.json').read_text(encoding='utf-8'));d=request.json
    if d['pattern'] not in {p['id'] for p in manifest['patterns']}:raise ValueError('裁片编号错误')
    if not isinstance(d['regions'],list) or any(r not in {p['id'] for p in manifest['regions']} for r in d['regions']):raise ValueError('区域编号错误')
    bindings=json.loads((folder/'bindings.json').read_text(encoding='utf-8')) if (folder/'bindings.json').exists() else {}
    bindings[d['pattern']]=list(dict.fromkeys(d['regions']));temp=folder/'bindings.tmp';temp.write_text(json.dumps(bindings,ensure_ascii=False,indent=2),encoding='utf-8');temp.replace(folder/'bindings.json')
    return jsonify(bindings=bindings)
@app.get('/api/samples')
def list_samples():return jsonify(samples=samples.list(),training='not_started')

@app.post('/api/samples/import-psd')
def import_training_psds():
    files=request.files.getlist('files')
    if not files or len(files)>30:raise ValueError('请选择1～30个 PSD 文件')
    results=[]
    for uploaded in files:
        name=Path(uploaded.filename.replace('\\','/')).name
        try:results.append({'name':name,**import_psd_samples(uploaded.stream,samples)})
        except Exception as e:results.append({'name':name,'error':str(e)})
    return jsonify(results=results)
@app.get('/api/training')
def training_status():return jsonify(readiness=training.readiness(samples),job=training.status(),active=active_job())
@app.post('/api/training/start')
def training_start():return jsonify(training.start(samples,request.json.get('epochs',2),request.json.get('smoke') is True))
@app.post('/api/training/stop')
def training_stop():return jsonify(training.stop())
@app.post('/api/training/activate')
def training_activate():return jsonify(training.activate())
@app.post('/api/training/revert')
def training_revert():return jsonify(training.revert())

@app.get('/api/training/export')
def training_export():
    with training.lock:
        if training.running() or not training.job:raise ValueError('请先完成训练或导入模型')
        data=export_model(ROOT/'local_data/training'/training.job,ASSET_ROOT)
    return send_file(io.BytesIO(data),mimetype='application/zip',as_attachment=True,download_name='garment-model.zip')

@app.post('/api/training/import')
def training_import():
    uploaded=request.files.get('file')
    if not uploaded:raise ValueError('请选择模型包')
    with training.lock:
        if training.running():raise ValueError('请等待当前训练结束')
        training.job=import_model(uploaded.stream,ROOT,ASSET_ROOT)
        return jsonify(training.status())
@app.post('/api/samples')
def save_sample():
    d=request.json
    return jsonify(sample=samples.save(decode(d['image'],'RGB'),decode(d['mask'],'L'),d.get('meta',{}),d.get('confirmed') is True))
@app.post('/api/samples/review')
def review_sample():
    d=request.json;return jsonify(sample=samples.review(d['id'],d.get('confirmed') is True))
@app.post('/api/samples/edit')
def edit_sample():
    d=request.json;return jsonify(sample=samples.edit(d['id'],d['name'],d['part'],d['split']))
@app.post('/api/samples/delete')
def delete_sample():
    d=request.json;return jsonify(sample=samples.delete(d['id'],restore=d.get('restore') is True))
@app.get('/api/samples/export')
def export_samples():return send_file(io.BytesIO(samples.export()),mimetype='application/zip',as_attachment=True,download_name='confirmed-training-samples.zip')
@app.get('/api/samples/<ident>/mask')
def sample_mask(ident):
    if not re.fullmatch('[0-9a-f]{32}',ident):raise ValueError('样本编号错误')
    return send_file(samples.root/ident/'mask.png')
@app.get('/api/samples/<ident>/image')
def sample_image(ident):
    if not re.fullmatch('[0-9a-f]{32}',ident):raise ValueError('样本编号错误')
    return send_file(samples.root/ident/'image.png')
@app.post('/api/foreground')
def foreground():
    value=request.json['image']
    source=uploaded_path(value,ROOT/'local_data/uploads')
    with Image.open(source or io.BytesIO(base64.b64decode(value.split(',')[-1]))) as preview:
        original_size=preview.size
        # Native transparency remains authoritative. JPEG draft avoids decoding a
        # 119MP RGB sheet into several full-size arrays merely to identify outlines.
        native_alpha=None
        if 'A' in preview.getbands():native_alpha=preview.getchannel('A')
        elif 'transparency' in preview.info:native_alpha=preview.convert('RGBA').getchannel('A')
        if native_alpha is not None and native_alpha.getextrema()[0]<255:
            out=io.BytesIO();native_alpha.save(out,format='PNG')
            return jsonify(mask='data:image/png;base64,'+base64.b64encode(out.getvalue()).decode(),source_alpha=True)
        preview.draft('RGB',(4096,4096))
        preview.thumbnail((4096,4096),Image.Resampling.LANCZOS)
        flat=detect_flat_pattern(preview)
        if flat is not None:
            alpha,count=flat
            if alpha.size!=original_size:alpha=alpha.resize(original_size,Image.Resampling.BILINEAR)
            out=io.BytesIO();alpha.save(out,format='PNG')
            return jsonify(mask='data:image/png;base64,'+base64.b64encode(out.getvalue()).decode(),source_alpha=False,mode='flat-pattern',region_count=count)
    image,alpha=model_image(request.json['image'])
    source_alpha=alpha is not None
    if alpha is None and not foreground_model_ready():
        # Degraded, explicitly announced — never a silent fake "background removed".
        # Keeps PSD one-click / plain uploads / project restore working without the model.
        full=np.full(image.shape[:2],255,np.uint8)
        return jsonify(mask='data:image/png;base64,'+base64.b64encode(png(full)).decode(),source_alpha=False,mode='degraded')
    if alpha is None:alpha=remove_background(image)
    return jsonify(mask='data:image/png;base64,'+base64.b64encode(png(alpha)).decode(),source_alpha=source_alpha)
@app.post('/api/paths')
def paths():
    d=request.json;return jsonify(paths=contours(decode(d['mask'],'L'),d.get('smooth',2)))
@app.post('/api/psd/import')
def import_psd_regions():
    uploaded=request.files.get('file')
    if not uploaded:raise ValueError('请选择 PSD 文件')
    folder=ROOT/'local_data/psd-sources';folder.mkdir(parents=True,exist_ok=True)
    ident=uuid.uuid4().hex;path=folder/(ident+'.psd')
    uploaded.save(path)
    try:
        with path.open('rb') as stream:result=read_regions(stream)
        metadata={'work_size':[result['width'],result['height']],'original_size':result['original_size'],'layers':[r['layer_index'] for r in result['regions']]}
        (folder/(ident+'.json')).write_text(json.dumps(metadata),encoding='utf-8')
    except Exception:
        path.unlink(missing_ok=True)
        raise
    result['source_id']=ident
    result['warnings']=[text for text in result['warnings'] if '工作尺寸' not in text]
    return jsonify(result)
@app.post('/api/psd')
def export_psd():
    d=request.json
    if d.get('psd_source_id'):
        ident=d['psd_source_id']
        if not isinstance(ident,str) or not re.fullmatch('[0-9a-f]{32}',ident):raise ValueError('PSD 源文件标识无效')
        folder=ROOT/'local_data/psd-sources';path=folder/(ident+'.psd');info=folder/(ident+'.json')
        if not path.is_file() or not info.is_file():raise ValueError('本机 PSD 源文件已不可用，请重新上传原始 PSD 后导出')
        metadata=json.loads(info.read_text(encoding='utf-8'))
        result=annotate_psd(path,d['pieces'],metadata['work_size'],metadata['layers'])
        return send_file(io.BytesIO(result),mimetype='image/vnd.adobe.photoshop',as_attachment=True,download_name='garment-original-paths.psd')
    image=decode(d['image'],'RGB')
    alpha=decode(d['foreground'],'L')
    pieces=[dict(name=p['name'],mask_array=decode(p['mask'],'L'),paths=p.get('paths') or contours(decode(p['mask'],'L'),d.get('smooth',2))) for p in d['pieces']]
    if alpha.shape!=image.shape[:2] or any(p['mask_array'].shape!=alpha.shape for p in pieces):raise ValueError('蒙版尺寸错误')
    result=build_psd(image,alpha,pieces)
    return send_file(io.BytesIO(result),mimetype='image/vnd.adobe.photoshop',as_attachment=True,download_name='garment-project.psd')
@app.post('/api/pieces/export')
def export_piece_images():
    d=request.json;pieces=d.get('pieces',[])
    if not pieces:raise ValueError('请先完成至少一块切片')
    image=decode(d['image'],'RGB');out=io.BytesIO()
    with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
        for i,p in enumerate(pieces):
            mask=decode(p['mask'],'L')
            if mask.shape!=image.shape[:2]:raise ValueError('裁片蒙版与原图尺寸不一致')
            name=re.sub(r'[\\/:*?"<>|\x00-\x1f]','_',str(p.get('name','裁片'))).strip(' .')[:80] or '裁片'
            z.writestr(f'{i+1:02d}_{name}.png',png(np.dstack([image,mask])))
    out.seek(0)
    return send_file(out,mimetype='application/zip',as_attachment=True,download_name='garment-piece-images.zip')
@app.errorhandler(Exception)
def error(e): return jsonify(error=str(e)),400
if __name__=='__main__': app.run(host='127.0.0.1',port=8765,debug=False)
