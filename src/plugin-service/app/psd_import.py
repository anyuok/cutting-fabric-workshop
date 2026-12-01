import base64,io
import cv2
import numpy as np
from PIL import Image
from psd_tools import PSDImage
from psd_tools.constants import ColorMode
from psd_tools.api.utils import get_transparency_index,has_transparency
from app.reference import layer_paths
from app.engine import contours
from app.curve_fit import mask_paths,prepare_pattern_alpha,snap_outlying_anchors

MAX_WORK_PIXELS=18000000
# psd-tools default is 4GiB; 12k×10k layout composites peak around 6GiB+.
PSD_MAX_ALLOC_BYTES=16*1024**3
# Close kernel reaches 18px. This margin keeps a cropped distance transform
# identical to the same component on the full canvas.
FIT_PAD=48

def open_psd(source):
    return PSDImage.open(source,max_alloc_bytes=PSD_MAX_ALLOC_BYTES)

def _layer_outer_stroke_width(layer):
    """Largest visible outside stroke inherited from the layer's group chain."""
    width=0.
    current=layer
    while current is not None:
        effects=getattr(current,'effects',())
        effect_scale=float(getattr(effects,'scale',100.))/100.
        find=getattr(effects,'find',None)
        strokes=find('Stroke',enabled=True) if find is not None else ()
        for effect in strokes:
            position=getattr(effect,'position',None)
            position_name=getattr(position,'name',None)
            outside_fraction={None:1.,'OUTSIDE':1.,'CENTER':.5,'INSIDE':0.}.get(position_name,0.)
            width=max(width,float(getattr(effect,'size',0.))*effect_scale*outside_fraction)
        current=getattr(current,'parent',None)
    return width

def encode_png(image):
    out=io.BytesIO()
    # Default level 6 spends seconds on a 4k preview. Pixels stay the same.
    level=1 if image.width*image.height>2_000_000 else 6
    image.save(out,format='PNG',compress_level=level)
    return 'data:image/png;base64,'+base64.b64encode(out.getvalue()).decode()

def _scale_paths(paths,sx,sy,left,top):
    return [[[v*sx+left*sx if j%2==0 else v*sy+top*sy for j,v in enumerate(n)] for n in c] for c in paths]

def _offset_paths(paths,dx,dy):
    if not dx and not dy:return paths
    return [[[v+dx if j%2==0 else v+dy for j,v in enumerate(n)] for n in c] for c in paths]

def _paper_light(pixels,opaque):
    """Fraction of opaque pixels whose darkest channel is still paper-white."""
    if not np.any(opaque):return 0.
    if opaque.size>2_000_000:
        step=8
        opaque=opaque[::step,::step]
        pixels=pixels[::step,::step]
        if not np.any(opaque):return 0.
    return float(np.mean(np.min(pixels[:,:,:3],axis=2)[opaque]>220))


def _is_paper_pattern(name,light):
    """Keep white pattern pieces. 贴布 has denser gray linework than the 0.96 gate.

    QR stickers (贴二维码 / 二维码) stay out: their paper-white ratio can sit next to 贴布.
    """
    if light>=.96:return True
    return '贴布' in str(name) and light>=.90

def _unmatte_white(rgb,alpha):
    """Undo the white matte Photoshop stores in a merged preview. Matches psd-tools."""
    a=alpha.astype(np.float32)
    x=rgb.astype(np.float32)
    amin=np.minimum(a,1.)[...,None]
    out=(x+a[...,None]-255.)*(255./np.maximum(a,1.)[...,None])*amin+x*(1.-amin)
    return np.clip(np.rint(out),0,255).astype(np.uint8)

def _work_preview(psd,size):
    """Work-size RGBA of the merged preview.

    psd.topil() then runs ImageMath across every pixel of the full sheet.
    On a 12k layout that is most of the preview time, and the page only keeps
    the resized work image. Returns None when the fast path does not apply.
    """
    if psd.depth!=8 or psd.color_mode!=ColorMode.RGB or not psd.has_preview():return None
    raw=psd._record.image_data.get_data(psd._record.header)
    if not isinstance(raw,list) or len(raw)<3:return None
    w,h=psd.size
    if any(len(plane)!=w*h for plane in raw):return None
    planes=[np.frombuffer(plane,dtype=np.uint8).reshape(h,w) for plane in raw]
    tw,th=size
    if (tw,th)!=(w,h):
        planes=[cv2.resize(plane,(tw,th),interpolation=cv2.INTER_AREA) for plane in planes]
    alpha_index=get_transparency_index(psd) if has_transparency(psd) else -1
    if alpha_index<0 or alpha_index>=len(planes) or len(planes)-1<3:return None
    color=[planes[i] for i in range(len(planes)) if i!=alpha_index][:3]
    if len(color)!=3:return None
    rgb=_unmatte_white(np.dstack(color),planes[alpha_index])
    return Image.fromarray(np.dstack([rgb,planes[alpha_index]]),'RGBA')

def _merged_piece_alphas(alpha,min_area,pad=FIT_PAD):
    """Split one paper-pattern alpha into large opaque islands (holes stay inside each island).

    Each item is (crop, x0, y0). The crop is the island plus pad pixels of empty
    margin, not a copy of the whole sheet.
    """
    binary=(np.asarray(alpha)>127).astype(np.uint8)
    count,labels,stats,_=cv2.connectedComponentsWithStats(binary,8)
    ids=[i for i in range(1,count) if int(stats[i,cv2.CC_STAT_AREA])>=min_area]
    def sort_key(i):
        return (stats[i,cv2.CC_STAT_TOP]+stats[i,cv2.CC_STAT_HEIGHT]/2,
                stats[i,cv2.CC_STAT_LEFT]+stats[i,cv2.CC_STAT_WIDTH]/2)
    height,width=binary.shape
    src=np.asarray(alpha)
    pieces=[]
    for i in sorted(ids,key=sort_key):
        x,y=int(stats[i,cv2.CC_STAT_LEFT]),int(stats[i,cv2.CC_STAT_TOP])
        bw,bh=int(stats[i,cv2.CC_STAT_WIDTH]),int(stats[i,cv2.CC_STAT_HEIGHT])
        x0,y0=max(0,x-pad),max(0,y-pad)
        x1,y1=min(width,x+bw+pad),min(height,y+bh+pad)
        crop=np.zeros((y1-y0,x1-x0),np.uint8)
        region=labels[y0:y1,x0:x1]==i
        crop[region]=src[y0:y1,x0:x1][region]
        pieces.append((crop,x0,y0))
    return pieces

def _pull_anchors_to_white_alpha(paths,white,max_gap=0.5,refine=True):
    """Keep the finished pen on the user-visible white alpha, not the outer stroke.

    Pens are fitted to the opened/bridged alpha. Where a pattern tip is clipped
    by the layer bounds, the fitted outline runs along the crop edge and lands a
    few pixels outside the original white piece; Photoshop then draws those
    anchors on the outside stroke. Two small residuals remain after that fix:

    * anchors up to ``max_gap`` px outside the white alpha (sub-pixel, but the
      11px Photoshop stroke makes them visible at high zoom);
    * a straight chord between two boundary anchors that bows 1-3 px outside a
      slightly concave/slop edge.

    Stage 1 moves every outside anchor onto the nearest pixel of the original
    white-alpha boundary (all contours, hole walls included) with zero-length
    handles. Stage 2 inserts one extra boundary anchor on such short chords so
    the pen hugs the edge; deviations above 3 px are deliberate bridges over
    notches/ink caps and are left alone. Anchor count grows by <10%.
    """
    # ``white`` may be a boolean mask or a 0/255 alpha; both must read as solid.
    binary=np.ascontiguousarray(np.asarray(white)>0,np.uint8)*255
    if not binary.any():return paths
    height,width=binary.shape
    contours=cv2.findContours(binary,cv2.RETR_LIST,cv2.CHAIN_APPROX_NONE)[0]
    if not contours:return paths
    band=np.zeros_like(binary)
    cv2.drawContours(band,contours,-1,255,1)
    dist,labels=cv2.distanceTransformWithLabels(
        255-band,cv2.DIST_L2,cv2.DIST_MASK_PRECISE,labelType=cv2.DIST_LABEL_PIXEL)
    ys,xs=np.nonzero(band)
    if not len(xs):return paths
    # External contour only: a chord refinement must never jump into a hole.
    pad=FIT_PAD
    padded=np.pad(binary,pad)
    ext=cv2.findContours(padded,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE)[0]
    eband=np.zeros_like(padded)
    cv2.drawContours(eband,ext,-1,255,1)
    edist,elabels=cv2.distanceTransformWithLabels(
        255-eband,cv2.DIST_L2,cv2.DIST_MASK_PRECISE,labelType=cv2.DIST_LABEL_PIXEL)
    eys,exs=np.nonzero(eband)

    def clipxy(x,y):
        return (int(np.clip(round(float(x)),0,width-1)),
                int(np.clip(round(float(y)),0,height-1)))

    def pull_target(x,y):
        lab=int(labels[y,x])
        if 0<lab<=len(xs):return float(xs[lab-1]),float(ys[lab-1])
        return None

    def outer_target(x,y):
        lab=int(elabels[y+pad,x+pad])
        if 0<lab<=len(exs):return float(exs[lab-1])-pad,float(eys[lab-1])-pad
        return None

    result=[]
    for path in paths:
        nodes=[list(map(float,n)) for n in path]
        # Stage 1: every anchor outside the white alpha goes onto its edge.
        for n in nodes:
            x,y=clipxy(n[0],n[1])
            if binary[y,x]==0 and float(dist[y,x])>max_gap:
                tgt=pull_target(x,y)
                if tgt:n[:]=[tgt[0],tgt[1],tgt[0],tgt[1],tgt[0],tgt[1]]
        # Stage 2: short chords that bow 1-3 px outside get one boundary knot.
        if refine and edist.size:
            for _ in range(2):
                grown=[]
                for i,a in enumerate(nodes):
                    b=nodes[(i+1)%len(nodes)]
                    grown.append(a)
                    p0,p1=np.asarray(a[:2],float),np.asarray(a[4:6],float)
                    p2,p3=np.asarray(b[2:4],float),np.asarray(b[:2],float)
                    worst=None;worst_d=0.
                    for t in np.linspace(0,1,24,endpoint=False):
                        u=1-t
                        pt=u**3*p0+3*u*u*t*p1+3*u*t*t*p2+t**3*p3
                        x,y=clipxy(pt[0],pt[1])
                        if binary[y,x]==0:
                            d=float(edist[y+pad,x+pad])
                            if d>worst_d:worst_d,worst=d,pt
                    if worst is not None and 1.<worst_d<=3.:
                        x,y=clipxy(worst[0],worst[1])
                        tgt=outer_target(x,y)
                        if tgt and np.linalg.norm(np.asarray(tgt)-p0)>2.:
                            grown.append([tgt[0],tgt[1],tgt[0],tgt[1],tgt[0],tgt[1]])
                nodes=grown
        result.append(nodes)
    return result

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
    if source is None:source=_work_preview(psd,size)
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
            bw,bh=l.bbox[2]-l.bbox[0],l.bbox[3]-l.bbox[1]
            if bw*bh<min_piece or min(bw,bh)<24:
                skipped.append(l.name);continue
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
                light=_paper_light(pixels,opaque)
                if area>=min_piece and min(raster.size)>=24 and area<w*h*.95 and _is_paper_pattern(l.name,light):
                    alpha,notch_count=prepare_pattern_alpha(alpha,pixels[:,:,:3])
                    notch_total+=notch_count
                    pieces=_merged_piece_alphas(alpha,min_piece)
                    if len(pieces)>1:
                        # One raster layer holding the whole nest — emit one region per island.
                        # Paths hug the white alpha edge; the PSD stroke effect stays a
                        # render effect and is not added to the geometry.
                        for i,(piece,x0,y0) in enumerate(pieces,1):
                            piece_paths,_=snap_outlying_anchors(mask_paths(piece,1.),piece)
                            piece_paths=_pull_anchors_to_white_alpha(
                                piece_paths,opaque[y0:y0+piece.shape[0],x0:x0+piece.shape[1]])
                            piece_paths=_scale_paths(_offset_paths(piece_paths,x0,y0),sx,sy,l.left,l.top)
                            if not piece_paths:continue
                            _append_region(regions,f'{l.name}-{i}',layer_index,'alpha',0,piece_paths)
                            auto_count+=1;merged_splits+=1
                        continue
                    x,y,bw,bh=cv2.boundingRect((np.asarray(alpha)>127).astype(np.uint8))
                    if bw:
                        x0,y0=max(0,x-FIT_PAD),max(0,y-FIT_PAD)
                        x1=min(alpha.shape[1],x+bw+FIT_PAD);y1=min(alpha.shape[0],y+bh+FIT_PAD)
                        crop=np.asarray(alpha)[y0:y1,x0:x1]
                        paths,_=snap_outlying_anchors(mask_paths(crop,1.),crop)
                        paths=_pull_anchors_to_white_alpha(paths,opaque[y0:y1,x0:x1])
                        paths=_scale_paths(_offset_paths(paths,x0,y0),sx,sy,l.left,l.top)
                    else:paths=[]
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
