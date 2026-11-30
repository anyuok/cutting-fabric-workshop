"""Collect explicit PSD boundaries as pending, deduplicated training annotations."""
import hashlib,threading
import numpy as np
from PIL import Image
from psd_tools.composite.vector import draw_vector_mask
from app.psd_import import open_psd

_lock=threading.Lock()

def import_psd_samples(stream,store):
    psd=open_psd(stream);w,h=psd.size
    if w*h>18000000:raise ValueError('PSD 超过1800万像素，请缩小后导入')
    original=next((l for l in psd.descendants() if l.name.lower() in ('bg','原图','底图','背景') and not l.is_group() and l.bbox==(0,0,w,h)),None)
    if original is None:raise ValueError('未找到全幅原图层，请将原图层命名为“原图”后导入')
    image=np.array(original.topil().convert('RGB'));source=hashlib.sha256(image.tobytes()).hexdigest();prepared=[]
    for layer in psd.descendants():
        if layer.vector_mask and not layer.vector_mask.disabled:
            mask=(np.clip(np.squeeze(draw_vector_mask(layer,viewport=(0,0,w,h))),0,1)*255).astype(np.uint8)
        elif layer.is_group() and layer.mask and not layer.mask.disabled:
            raster=layer.mask
            canvas=Image.new('L',(w,h),raster.background_color);canvas.paste(raster.topil(),(raster.left,raster.top));mask=np.array(canvas)
        else:continue
        if mask.shape!=(h,w) or not np.any(mask>127):continue
        if np.count_nonzero(mask>127)>w*h*.95:continue
        prepared.append((layer.name,mask))
    if not prepared:raise ValueError('未找到可用的裁片矢量边界或组蒙版')
    if len(prepared)>200:raise ValueError('单个 PSD 的部位超过200个，请拆分后导入')
    added=skipped=0
    with _lock:
        known=set()
        for row in store.list():
            if row['source_hash']==source and row['status']!='deleted':
                mask=np.array(Image.open(store.root/row['id']/'mask.png').convert('L'))
                known.add(hashlib.sha256((mask>127).tobytes()).digest())
        for name,mask in prepared:
            key=hashlib.sha256((mask>127).tobytes()).digest()
            if key in known:skipped+=1;continue
            store.save(image,mask,{'name':name,'part':name},confirmed=False)
            known.add(key);added+=1
    return {'added':added,'skipped':skipped}
