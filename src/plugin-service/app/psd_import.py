import base64,io
import cv2
import numpy as np
from PIL import Image
from psd_tools import PSDImage
from psd_tools.constants import ColorMode
from psd_tools.api.utils import get_transparency_index,has_transparency
from app.reference import layer_paths
from app.engine import contours
from app.curve_fit import mask_paths,prepare_pattern_alpha,snap_outlying_anchors,reinforce_corner_anchors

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
    """Keep white pattern pieces; reject QR stickers and non-paper layers.

    Dense CAD linework (罗纹拼版 / 领 / 袋 / 袖叉 / 贴布) can pull the
    paper-white ratio down to 0.92-0.96 while the layer is still a real piece.
    A scan of all 11.27 production sources found no other layer in that band
    except QR stickers, which are excluded by name rather than by colour.
    """
    text=str(name)
    if '二维码' in text:return False
    if light>=.96:return True
    return light>=.90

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


def _prune_redundant_anchors(paths,white=None,tolerance=1.,escape_slack=0.):
    """Drop zero-handle anchors that do not change the drawn outline.

    The finished pen is a chord polyline: nearly every knot carries zero-length
    handles. Raster fitting still leaves sibling knots (exact duplicates or
    1-2px apart) and 0.45-0.55px stair steps on otherwise straight edges; those
    are the visible "extra points" that make a diagonal look jagged in
    Photoshop. A Douglas-Peucker pass on each run between protected corners
    removes only knots whose distance to the replacement chord is within
    ``tolerance`` px, so every removed point stays within ``tolerance`` of the
    final path. Real corners and knots carrying Bezier handles are protected.

    ``white`` is the original layer alpha in the same pixel frame as ``paths``.
    When supplied, a shortcut chord is rejected if it bows further outside the
    white piece than the original polyline did (plus ``escape_slack``). That keeps
    the sub-pixel edge hugging won by the chord-refinement stage while still
    deleting the purely redundant knots. The comparison is relative because the
    original pen already has a few deliberate >1px excursions (ink caps).
    """
    outside=None
    if white is not None:
        binary=np.ascontiguousarray(np.asarray(white)>0,np.uint8)*255
        if binary.any():
            outside=cv2.distanceTransform(255-binary,cv2.DIST_L2,cv2.DIST_MASK_PRECISE)
    def chord_escape(p,q):
        if outside is None:return 0.
        samples=np.linspace(np.asarray(p,float),np.asarray(q,float),13)
        xs=np.clip(np.rint(samples[:,0]).astype(int),0,outside.shape[1]-1)
        ys=np.clip(np.rint(samples[:,1]).astype(int),0,outside.shape[0]-1)
        return float(outside[ys,xs].max())
    result=[]
    for path in paths:
        nodes=[list(map(float,node)) for node in path]
        count=len(nodes)
        if count<4:
            result.append(nodes)
            continue
        points=np.asarray([node[:2] for node in nodes],float)
        handles=np.asarray([node[2:6] for node in nodes],float)
        flat=((np.linalg.norm(handles[:,:2]-points,axis=1)<=1e-4)&
              (np.linalg.norm(handles[:,2:]-points,axis=1)<=1e-4))
        edge_escape=(np.asarray([chord_escape(points[k],points[(k+1)%count])
                                 for k in range(count)]) if outside is not None else None)
        protected=set()
        for index in range(count):
            if not flat[index]:
                protected.update(((index-1)%count,index,(index+1)%count))
        for index in range(count):
            incoming=points[index]-points[index-1]
            outgoing=points[(index+1)%count]-points[index]
            li,lo=float(np.linalg.norm(incoming)),float(np.linalg.norm(outgoing))
            # Short-leg turns are raster siblings, not real pattern corners.
            if li<3. or lo<3.:continue
            if float(incoming@outgoing)/(li*lo)<0.5:protected.add(index)
        if len(protected)<2:
            first=int(np.argmin(points[:,0]));second=int(np.argmax(points[:,0]))
            if first==second:second=(first+count//2)%count
            protected.update((first,second))
        splits=sorted(protected)
        keep=np.zeros(count,bool)

        def rdp(order):
            lo,hi=0,len(order)-1
            keep[order[lo]]=keep[order[hi]]=True
            stack=[(lo,hi)]
            while stack:
                a,b=stack.pop()
                if b<=a+1:continue
                chord=points[order[b]]-points[order[a]]
                length=float(np.linalg.norm(chord))
                relative=points[order[a+1:b]]-points[order[a]]
                if length<1e-9:
                    deviation=np.linalg.norm(relative,axis=1)
                else:
                    # Distance to the *segment*, not the infinite chord line.
                    # An out-and-back slit can project beyond either endpoint:
                    # its perpendicular distance to the infinite line is tiny,
                    # but dropping it would erase a long narrow protrusion.
                    t=np.clip(relative@chord/(length*length),0.,1.)
                    deviation=np.linalg.norm(relative-t[:,None]*chord[None,:],axis=1)
                middle=a+1+int(np.argmax(deviation))
                if edge_escape is not None:
                    direct=chord_escape(points[order[a]],points[order[b]])
                    baseline=float(edge_escape[order[a:b]].max())
                    escapes=direct>baseline+escape_slack
                else:
                    escapes=False
                if float(deviation.max())>tolerance or escapes:
                    keep[order[middle]]=True
                    stack.append((a,middle))
                    stack.append((middle,b))

        for position,start in enumerate(splits):
            end=splits[(position+1)%len(splits)]
            order=[]
            cursor=start
            while True:
                order.append(cursor)
                if cursor==end:break
                cursor=(cursor+1)%count
                if len(order)>count:break
            if len(order)>1:rdp(order)
        kept=[index for index in range(count) if keep[index]]
        deduped=[]
        for index in kept:
            if deduped and index not in protected and float(np.linalg.norm(points[index]-points[deduped[-1]]))<0.5:
                continue
            deduped.append(index)
        if len(deduped)<3:
            result.append(nodes)
            continue
        pruned=[]
        for index in deduped:
            node=nodes[index]
            if flat[index]:
                pruned.append([node[0],node[1],node[0],node[1],node[0],node[1]])
            else:
                pruned.append(node)
        result.append(pruned)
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

def _part_bridges_notches(name):
    lower=name.lower()
    return (any(key in name for key in ('帽','袖')) or
            any(key in lower for key in ('hood','sleeve')))


# numpy() allocates a float32 buffer of the layer's bounding box; an oversized
# layer is left undecided rather than risking a multi-GB spike during import.
CARRIER_TRANSPARENCY_MAX_PIXELS=32_000_000


def _carrier_is_transparent(layer):
    """True/False/None: whether the layer's transparency channel is all zero.

    None means it could not be determined safely. numpy() is used instead of
    topil() because a CMYK carrier has no 'A' band even though its record does
    carry a transparency channel.
    """
    try:
        left,top,right,bottom=layer.bbox
    except Exception:return None
    if max(0,right-left)*max(0,bottom-top)>CARRIER_TRANSPARENCY_MAX_PIXELS:return None
    try:
        data=layer.numpy()
    except Exception:return None
    if data is None or data.ndim!=3 or data.shape[2]<2:return None
    return float(data[...,-1].max())==0.0


def _carrier_shaped_layers(psd):
    """Descendant indexes of layers that look like exported path carriers.

    annotate_psd writes each piece path on a fully transparent carrier layer
    named '<piece> · L<source index> · 路径'. A re-imported export skips them,
    so the document reports the same pieces as before the export and the source
    layers are traced exactly as they would be in an unexported document.
    """
    from app.psd_export import parse_carrier_name
    shaped=set()
    for index,l in enumerate(psd.descendants()):
        parsed=parse_carrier_name(getattr(l,'name',''))
        if parsed is None or l.is_group():continue
        try:
            if not l.has_vector_mask():continue
        except Exception:continue
        if _carrier_is_transparent(l) is False:continue
        shaped.add(index)
    return shaped


def read_regions(stream):
    psd=open_psd(stream);w,h=psd.size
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
    # An exported document states its pieces on carrier layers; the source
    # layers must not be auto-traced again or every piece would appear twice.
    # Carriers written by an export must never become pieces of their own.
    suppressed=_carrier_shaped_layers(psd)
    for layer_index,l in enumerate(psd.descendants()):
        if layer_index in suppressed:
            # Reported rather than dropped silently, so a layer that merely
            # looks like a carrier can still be noticed by the caller.
            skipped.append(getattr(l,'name',''));continue
        if not l.is_visible():continue
        paths=layer_paths(l,size)
        if not paths and l.mask and l.is_group():
            raster=l.mask.topil()
            if size!=(w,h):raster=raster.resize((max(1,round(raster.width*sx)),max(1,round(raster.height*sy))),Image.Resampling.NEAREST)
            mask=Image.new('L',size,l.mask.background_color);mask.paste(raster,(round(l.mask.left*sx),round(l.mask.top*sy)));paths=contours(np.array(mask),1)
        origin='vector';notch_count=0
        background_layer=l.bbox==(0,0,w,h) and l.name.lower() in ['bg','原图','底图','背景','去背景图']
        if not paths and not background_layer and not l.is_group() and l.kind in ('pixel','smartobject') and l.is_visible():
            # Fallback is for transparent paper-pattern layers, not arbitrary photos.
            # Smart objects carry a rasterised RGBA preview that topil() can read
            # just like a pixel layer; skipping them loses whole cord/帽 pieces.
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
                    part_notches=_part_bridges_notches(l.name)
                    pieces=_merged_piece_alphas(alpha,min_piece)
                    if len(pieces)>1:
                        # One raster layer holding the whole nest — emit one region per island.
                        # Paths hug the white alpha edge; the PSD stroke effect stays a
                        # render effect and is not added to the geometry.
                        for i,(piece,x0,y0) in enumerate(pieces,1):
                            piece_paths,_=snap_outlying_anchors(mask_paths(piece,1.,bridge_part_notches=part_notches),piece)
                            piece_white=opaque[y0:y0+piece.shape[0],x0:x0+piece.shape[1]]
                            piece_paths=_pull_anchors_to_white_alpha(piece_paths,piece_white)
                            # Prune in the alpha's own pixel frame, before the
                            # document downscale: a 1px tolerance here is 1px of
                            # real white boundary, not 1/sx document pixels.
                            piece_paths=_prune_redundant_anchors(piece_paths,piece_white)
                            # Corner reinforcement runs after pruning, still in the
                            # alpha's own pixel frame, so the added knots survive.
                            piece_paths=reinforce_corner_anchors(piece_paths,piece_white)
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
                        paths,_=snap_outlying_anchors(mask_paths(crop,1.,bridge_part_notches=part_notches),crop)
                        crop_white=opaque[y0:y1,x0:x1]
                        paths=_pull_anchors_to_white_alpha(paths,crop_white)
                        paths=_prune_redundant_anchors(paths,crop_white)
                        paths=reinforce_corner_anchors(paths,crop_white)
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
