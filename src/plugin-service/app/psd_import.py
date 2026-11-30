import base64,io
import cv2
import numpy as np
from PIL import Image
from psd_tools import PSDImage
from app.reference import layer_paths
from app.engine import contours
from app.curve_fit import mask_paths,prepare_pattern_alpha

MAX_WORK_PIXELS=18000000
# psd-tools default is 4GiB; 12k×10k layout composites peak around 6GiB+.
PSD_MAX_ALLOC_BYTES=16*1024**3

def open_psd(source):
    return PSDImage.open(source,max_alloc_bytes=PSD_MAX_ALLOC_BYTES)

def encode_png(image):
    out=io.BytesIO();image.save(out,format='PNG')
    return 'data:image/png;base64,'+base64.b64encode(out.getvalue()).decode()

def _scale_paths(paths,sx,sy,left,top):
    return [[[v*sx+left*sx if j%2==0 else v*sy+top*sy for j,v in enumerate(n)] for n in c] for c in paths]

def _merged_piece_alphas(alpha,min_area):
    """Split one paper-pattern alpha into large opaque islands (holes stay inside each island)."""
    binary=(np.asarray(alpha)>127).astype(np.uint8)
    count,labels,stats,_=cv2.connectedComponentsWithStats(binary,8)
    ids=[i for i in range(1,count) if int(stats[i,cv2.CC_STAT_AREA])>=min_area]
    def sort_key(i):
        return (stats[i,cv2.CC_STAT_TOP]+stats[i,cv2.CC_STAT_HEIGHT]/2,
                stats[i,cv2.CC_STAT_LEFT]+stats[i,cv2.CC_STAT_WIDTH]/2)
    pieces=[]
    for i in sorted(ids,key=sort_key):
        piece=np.asarray(alpha).copy()
        piece[labels!=i]=0
        pieces.append(piece)
    return pieces

def _append_region(regions,name,layer_index,origin,notch_count,paths):
    nodes=[n for curve in paths for n in curve]
    regions.append({
        'id':'PSD_'+str(len(regions)+1).zfill(3),
        'name':name,
        'layer_index':layer_index,
        'source':origin,
        'notch_count':notch_count,
        'paths':paths,
        'area_hint':(max(n[0] for n in nodes)-min(n[0] for n in nodes))*(max(n[1] for n in nodes)-min(n[1] for n in nodes)),
    })

def read_regions(stream):
    psd=open_psd(stream);w,h=psd.size
    if w*h>200000000:raise ValueError('PSD 超过2亿像素，请先在 Photoshop 中缩小后导入')
    scale=min(1,(MAX_WORK_PIXELS/(w*h))**.5,4096/max(w,h))
    size=(max(1,int(w*scale)),max(1,int(h*scale)))
    sx,sy=size[0]/w,size[1]/h
    source=None
    for l in psd.descendants():
        if l.name.lower() in ['bg','原图','底图','背景'] and not l.is_group() and l.bbox==(0,0,w,h):
            source=l.topil();break
    if source is None:source=psd.topil() if psd.has_preview() else psd.composite()
    if source is None:raise ValueError('PSD 没有可读取的图片内容')
    if source.size!=size:source=source.resize(size,Image.Resampling.LANCZOS)
    regions=[];auto_count=0;skipped=[];notch_total=0;merged_splits=0
    min_piece=max(256,int(w*h*.0008))
    for layer_index,l in enumerate(psd.descendants()):
        if not l.is_visible():continue
        paths=layer_paths(l,size)
        if not paths and l.mask and l.is_group():
            raster=l.mask.topil()
            if size!=(w,h):raster=raster.resize((max(1,round(raster.width*sx)),max(1,round(raster.height*sy))),Image.Resampling.NEAREST)
            mask=Image.new('L',size,l.mask.background_color);mask.paste(raster,(round(l.mask.left*sx),round(l.mask.top*sy)));paths=contours(np.array(mask),1)
        origin='vector';notch_count=0
        background_layer=l.bbox==(0,0,w,h) and l.name.lower() in ['bg','原图','底图','背景','去背景图']
        if not paths and not background_layer and not l.is_group() and l.kind=='pixel' and l.is_visible():
            # Fallback is for transparent paper-pattern layers, not arbitrary photos.
            raster=l.topil()
            if raster is not None and 'A' in raster.getbands():
                pixels=np.asarray(raster.convert('RGBA'))
                alpha=pixels[:,:,3]
                if l.mask and not l.mask.disabled:
                    local=Image.new('L',raster.size,l.mask.background_color)
                    local.paste(l.mask.topil(),(l.mask.left-l.left,l.mask.top-l.top))
                    alpha=(alpha.astype(np.uint16)*np.asarray(local)//255).astype(np.uint8)
                opaque=alpha>127
                area=int(np.count_nonzero(opaque))
                light=float(np.mean(np.min(pixels[:,:,:3],axis=2)[opaque]>220)) if area else 0
                if area>=min_piece and min(raster.size)>=24 and area<w*h*.95 and light>=.96:
                    alpha,notch_count=prepare_pattern_alpha(alpha,pixels[:,:,:3])
                    notch_total+=notch_count
                    pieces=_merged_piece_alphas(alpha,min_piece)
                    if len(pieces)>1:
                        # One raster layer holding the whole nest — emit one region per island.
                        for i,piece in enumerate(pieces,1):
                            piece_paths=_scale_paths(mask_paths(piece,1.),sx,sy,l.left,l.top)
                            if not piece_paths:continue
                            _append_region(regions,f'{l.name}-{i}',layer_index,'alpha',0,piece_paths)
                            auto_count+=1;merged_splits+=1
                        continue
                    paths=_scale_paths(mask_paths(alpha,1.),sx,sy,l.left,l.top)
                    origin='alpha'
                    if paths:auto_count+=1
                else:skipped.append(l.name)
        if not paths:continue
        _append_region(regions,l.name,layer_index,origin,notch_count,paths)
    warnings=[]
    if size!=(w,h):warnings.append('预览及现有导出使用缩小后的工作尺寸，不能当作原尺寸生产文件')
    if auto_count:warnings.append('自动描边过滤了微小透明孔洞；请检查生产孔洞与缺口')
    if merged_splits:warnings.append(f'检测到合并拼版图层，已按连通域拆成 {merged_splits} 片')
    return {'width':size[0],'height':size[1],'original_size':[w,h],'resized':size!=(w,h),'image':encode_png(source.convert('RGBA')),'regions':regions,'auto_count':auto_count,'notch_count':notch_total,'skipped_layers':skipped,'fit_tolerance_original_px':1.,'warnings':warnings}
