"""Local chunked image upload; later operations reuse the original file."""
import json,re,uuid,threading
from pathlib import Path
from flask import Blueprint,request,jsonify,send_file
from PIL import Image

def register_uploads(app,root):
    root=Path(root);lock=threading.Lock();bp=Blueprint('image_uploads',__name__)
    def folder(ident):
        if not re.fullmatch('[0-9a-f]{32}',ident):raise ValueError('图片编号无效')
        return root/ident
    @bp.post('/api/uploads')
    def start():
        size=int(request.json['size'])
        if size<=0:raise ValueError('图片文件为空')
        ident=uuid.uuid4().hex;p=folder(ident);p.mkdir(parents=True)
        (p/'meta.json').write_text(json.dumps({'size':size}),encoding='utf-8')
        (p/'image.bin').touch();return jsonify(id=ident)
    @bp.post('/api/uploads/<ident>/chunk')
    def chunk(ident):
        p=folder(ident);offset=int(request.args['offset']);data=request.get_data()
        if not data or len(data)>4*1024*1024:raise ValueError('单块大小应为1字节至4MB')
        with lock:
            meta=json.loads((p/'meta.json').read_text())
            if meta.get('ready'):raise ValueError('图片已完成上传')
            if offset!=(p/'image.bin').stat().st_size or offset+len(data)>meta['size']:raise ValueError('上传偏移不一致，请重新上传')
            with (p/'image.bin').open('ab') as f:f.write(data)
        return jsonify(offset=offset+len(data))
    @bp.post('/api/uploads/<ident>/finish')
    def finish(ident):
        p=folder(ident)
        with lock:
            meta=json.loads((p/'meta.json').read_text())
            if (p/'image.bin').stat().st_size!=meta['size']:raise ValueError('图片尚未上传完整')
            with Image.open(p/'image.bin') as im:
                if im.format not in ['PNG','JPEG','WEBP']:raise ValueError('请选择PNG、JPG或WebP图片')
                width,height=im.size;im.verify()
            meta.update(ready=True,width=width,height=height)
            (p/'meta.json').write_text(json.dumps(meta),encoding='utf-8')
        return jsonify(image=f'/api/uploads/{ident}/image',width=width,height=height)
    @bp.get('/api/uploads/<ident>/image')
    def image(ident):
        p=folder(ident)
        if not json.loads((p/'meta.json').read_text()).get('ready'):raise ValueError('图片尚未完成上传')
        return send_file(p/'image.bin',mimetype='application/octet-stream')
    app.register_blueprint(bp)

def uploaded_path(value,root):
    match=re.fullmatch('/api/uploads/([0-9a-f]{32})/image',value)
    if not match:return None
    p=Path(root)/match[1]
    if not json.loads((p/'meta.json').read_text()).get('ready'):raise ValueError('图片尚未完成上传')
    return p/'image.bin'
