import base64,io
import cv2
import numpy as np
from PIL import Image
from psd_tools import PSDImage
from psd_tools.constants import ColorMode
from psd_tools.api.utils import get_transparency_index,has_transparency
from app.reference import layer_paths
from app.engine import contours
from app.curve_fit import mask_paths,prepare_pattern_alpha,snap_outlying_anchors,reinforce_corner_anchors,merge_short_stair_anchors,offset_paths_to_visible_outline,simplify_diagonal_stairs,smooth_pixel_steps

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


def _stroke_chain(layer):
    """Enabled Stroke effects in render order: outermost parent group first
    (parent styles render above child layers), file order preserved within
    one node. Returns ([(raw_size, position_name, (r,g,b), effective_size)],
    own) with own=True when the layer itself carries a stroke."""
    blocks=[];own=False
    current=layer
    while current is not None:
        effects=getattr(current,'effects',())
        scale=float(getattr(effects,'scale',100.))/100.
        find=getattr(effects,'find',None)
        node=[]
        if find is not None:
            for effect in find('Stroke',enabled=True):
                color=getattr(effect,'color',{}) or {}
                rgb=(int(color.get(b'Rd  ',0)),int(color.get(b'Grn ',0)),int(color.get(b'Bl  ',0)))
                position=getattr(getattr(effect,'position',None),'name',None)
                size=float(getattr(effect,'size',0.))
                node.append((size,position,rgb,size*scale))
        if current is layer and node:
            own=True
        blocks.append(node)
        current=getattr(current,'parent',None)
    strokes=[]
    for node in reversed(blocks):
        strokes.extend(node)
    return strokes,own


# 用户 2026-12-06 方向纠正：钢笔目标改回「图层自绘线」——贴白 Alpha 边缘
# 内侧的自绘暗线（外移量 = 0）。描边栈推导逻辑原样保留在本开关之后，以便
# 日后回退到「可见描边带内缘」目标；开关关闭时 read_regions 完全跳过
# offset 阶段，路径行为与该阶段引入前的 HEAD 一致。
VISIBLE_OUTLINE_OFFSET_ENABLED = False


def visible_outline_offsets(layer):
    """(inner, outer) of the visible dark stroke band adjacent outward from
    the alpha edge, derived exactly from the file's stroke stack via interval
    endpoints (no sampling). Breakpoints = {0} ∪ {OUTSIDE effective} ∪
    {CENTER effective/2}; within each interval the topmost covering stroke
    wins; dark = luma<128. Returns the first contiguous dark band scanning
    outward, or (0,0) without one.

    Fallback (plan §1.1 / F-04): when the layer itself carries a stroke the
    cross-node stacking order is undeterminable, so return (0,0) — the pen
    falls back to the white alpha edge; callers report this via warnings.

    2026-12-06 direction change: the pen target is the layer's own drawn
    line at the white alpha edge (offset 0), per the user ruling. The whole
    derivation is kept behind VISIBLE_OUTLINE_OFFSET_ENABLED; when disabled
    this returns (0.0, 0.0) unconditionally and callers skip the offset
    stage entirely.
    """
    if not VISIBLE_OUTLINE_OFFSET_ENABLED:
        return 0.0,0.0
    strokes,own=_stroke_chain(layer)
    if own or not strokes:
        return 0.0,0.0
    breaks={0.0}
    for _size,position,_rgb,effective in strokes:
        if position=='OUTSIDE':breaks.add(float(effective))
        elif position=='CENTER':breaks.add(float(effective)/2.)
    ordered=sorted(breaks)
    bounds=list(zip(ordered,ordered[1:]))
    if ordered:bounds.append((ordered[-1],ordered[-1]+1e9))
    def topmost(lo,hi):
        mid=(lo+hi)/2.
        for _size,position,rgb,effective in strokes:
            if position=='OUTSIDE' and 0.<mid<=effective+1e-9:return rgb
            if position=='CENTER' and abs(mid)<=effective/2.+1e-9:return rgb
        return None
    inner=outer=0.0;started=False
    for lo,hi in bounds:
        rgb=topmost(lo,hi)
        dark=rgb is not None and (0.299*rgb[0]+0.587*rgb[1]+0.114*rgb[2])<128.
        if dark and not started:
            started=True;inner,outer=lo,hi
        elif dark and started:
            outer=hi
        elif started:break
    return (inner,outer) if started else (0.0,0.0)


def _outline_context(psd,layer):
    """(sibling alpha union, outside-document mask) in the layer raster frame.

    The group stroke does not paint inside the union of all sibling alphas and
    is clipped at the document boundary, so neither region may be treated as
    visible-outline reference. Sibling rasters above ~3e7 px are integer-step
    downsampled and nearest-upsampled back (approximate paste; not triggered
    by the audited production files)."""
    from app.psd_export import parse_carrier_name
    left,top=layer.bbox[0],layer.bbox[1]
    ww,hh=layer.bbox[2]-left,layer.bbox[3]-top
    outside_doc=np.zeros((hh,ww),bool)
    if left<0:outside_doc[:, :min(ww,-left)]=True
    if top<0:outside_doc[:min(hh,-top), :]=True
    if left+ww>psd.width:outside_doc[:, max(0,psd.width-left):]=True
    if top+hh>psd.height:outside_doc[max(0,psd.height-top):, :]=True
    union=np.zeros((hh,ww),bool)
    parent=layer.parent
    for s in psd.descendants():
        if s is layer or getattr(s,'parent',None) is not parent:continue
        if s.is_group() or not s.is_visible():continue
        if parse_carrier_name(getattr(s,'name','')) is not None:continue
        kw,kh=s.bbox[2]-s.bbox[0],s.bbox[3]-s.bbox[1]
        if kw<=0 or kh<=0:continue
        sx0,sy0=s.bbox[0]-left,s.bbox[1]-top
        if sx0>=ww or sy0>=hh or sx0+kw<=0 or sy0+kh<=0:continue
        try:raster=s.topil()
        except Exception:continue
        if raster is None or 'A' not in raster.getbands():continue
        alpha_s=np.asarray(raster.convert('RGBA'))[:,:,3]>127
        if s.mask and not s.mask.disabled:
            local=Image.new('L',raster.size,s.mask.background_color)
            local.paste(s.mask.topil(),(s.mask.left-s.left,s.mask.top-s.top))
            alpha_s=alpha_s&(np.asarray(local)>127)
        area=int(alpha_s.shape[0])*int(alpha_s.shape[1])
        if area>3e7:
            step=int(np.sqrt(area/3e7))+1
            alpha_s=np.repeat(np.repeat(alpha_s,step,axis=0),step,axis=1)[:kh,:kw]
        ys0,xs0=max(0,sy0),max(0,sx0)
        ys1=min(hh,sy0+alpha_s.shape[0]);xs1=min(ww,sx0+alpha_s.shape[1])
        if ys1<=ys0 or xs1<=xs0:continue
        union[ys0:ys1,xs0:xs1]|=alpha_s[ys0-sy0:ys1-sy0,xs0-sx0:xs1-sx0]
    return union,outside_doc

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

def _sheet_edges(alpha,min_area,pieces,*,outline):
    """Match complete nests in native layer coordinates, before path fitting."""
    binary=(alpha>127).astype(np.uint8)
    curves,h=cv2.findContours(binary,cv2.RETR_CCOMP,cv2.CHAIN_APPROX_NONE)
    edges={}
    low,high,deep=np.inf,0.,0.
    for i,c in enumerate(curves):
        area=cv2.contourArea(c)
        if h[0,i,3]!=-1 or area<min_area:continue
        box=cv2.boundingRect(c)
        if box in edges:return None
        # A hole can be valid far below the minimum production island size.
        holes=[curves[j] for j in np.flatnonzero(h[0,:,3]==i)
               if cv2.contourArea(curves[j])>=max(16.,area*.0005)
               and min(cv2.boundingRect(curves[j])[2:])>=6]
        if len(holes)!=int(outline):return None
        if outline:
            if cv2.contourArea(holes[0])<=area/2:return None
            x,y,w,height=box
            filled=np.zeros((height+2,w+2),np.uint8)
            cv2.drawContours(filled,[c],0,1,-1,offset=(1-x,1-y))
            depth=cv2.distanceTransform(filled,cv2.DIST_L2,5)[1:-1,1:-1]
            band=binary[y:y+height,x:x+w]
            voids=cv2.findContours(((filled[1:-1,1:-1]>0)&(band==0)).astype(np.uint8),
                                   cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE)[0]
            if not voids:return None
            xx,yy=max(voids,key=cv2.contourArea)[:,0,:].T
            widths=depth[yy,xx]
            low=min(low,widths.min())
            high=max(high,widths.max())
            local=depth[band>0].max()
            deep=max(deep,local)
            if high-low>2*np.sqrt(2) or local>min(w,height)/10:return None
        xx,yy=c[:,0,:].T
        edges[box]=(c,alpha[yy,xx],local if outline else None)
    if len(edges)<2 or deep>high:return None
    # contourArea misses thin pieces, e.g. a 16x16 island has 256 cells but area 225.
    stats=cv2.connectedComponentsWithStats(binary,8)[2][1:]
    raw=[tuple(row[:4]) for row in stats if row[4]>=min_area]
    prepared=[]
    for crop,left,top in pieces:
        x,y,w,height=cv2.boundingRect(crop)
        prepared.append((left+x,top+y,w,height))
    for boxes in (raw,prepared):
        if len(boxes)!=len(set(boxes)) or not set(boxes)<=edges.keys():return None
        if not outline and len(boxes)!=len(edges):return None
    return edges

def _single_ink_spur(points,inside,pixels,dark,remote,depth):
    """Prove the raw chain retraces a single pixel branch, including its tip."""
    ids=np.flatnonzero(inside)
    if not len(ids) or not len(remote):return False
    gaps=np.diff(np.r_[ids,ids[0]+len(points)])
    if np.count_nonzero(gaps==gaps.max())!=1:return False
    start=ids[(gaps.argmax()+1)%len(ids)]
    run=points[(start+np.arange(len(points)-gaps.max()+1))%len(points),0,:]
    x,y=run.T
    rgba=pixels[y,x]
    if not (dark[y,x].all() and (rgba[:,:3]==255).all() and
            (rgba[:,3]>127).all() and (rgba[:,3]<255).all()):return False
    if len(run)%2==0:
        # A diagonal entry may add one connector at the root, never at the tip.
        if np.array_equal(run[1:],run[:0:-1]):
            extra,run=run[0],run[1:]
        else:
            extra,run=run[-1],run[:-1]
        if np.max(np.abs(extra-run[0]))!=1 or np.any(np.all(run==extra,axis=1)):return False
    if len(run)<3 or not np.array_equal(run,run[::-1]):return False
    arm=run[:len(run)//2+1]
    if len(np.unique(arm,axis=0))!=len(arm):return False
    for i,(px,py) in enumerate(arm[1:],1):
        patch=pixels[max(0,py-1):py+2,max(0,px-1):px+2,3]
        if np.count_nonzero(patch>127)!=(2 if i==len(arm)-1 else 3):return False
    return all(np.min(np.linalg.norm(arm-p,axis=1))<=2*depth for p in remote)

def _is_outline_copy(pixels,min_area,pieces,reference):
    alpha=pixels[:,:,3]
    edges,packed,ink=reference
    other=_sheet_edges(alpha,min_area,pieces,outline=True)
    if not other or other.keys()!=edges.keys():return False
    exact=0
    kernel=np.ones((3,3),np.uint8)
    solid=np.unpackbits(packed,axis=1,count=alpha.shape[1])
    for box,(c,values,depth) in other.items():
        main,original,_=edges[box]
        if np.array_equal(c,main) and np.array_equal(values,original):
            exact+=1
            if np.count_nonzero(values<255)<=len(values)/2:return False
            continue
        y,x=c[:,0,1],c[:,0,0]
        # Compare corresponding pixels even when contour traversal differs.
        left,top,w,height=box
        same=np.zeros((height,w),np.uint8)
        same[main[:,0,1]-top,main[:,0,0]-left]=original
        matched=same[y-top,x-left]==values
        if np.mean(matched)<=.99 or np.mean(matched&(values<255))<=.5:return False
        mx,my=main[:,0,:].T
        if np.mean(alpha[my,mx]==original)<=.99:return False
        far=cv2.dilate((alpha>127).astype(np.uint8),kernel)[my,mx]==0
        inside=cv2.erode(solid,kernel,borderType=cv2.BORDER_CONSTANT,borderValue=0)[y,x]>0
        if far.any() or inside.any():
            dark=np.unpackbits(ink,axis=1,count=alpha.shape[1])
            if not dark[my[far],mx[far]].all():return False
            if not _single_ink_spur(c,inside,pixels,dark,main[far,0,:],depth):return False
    if exact<max(2,len(edges)-1):return False
    return not np.any((alpha>127)&(cv2.dilate(solid,kernel)==0))

def _pull_anchors_to_white_alpha(paths,white,max_gap=0.5,refine=True,far_pull_cap=3.):
    """Keep the finished pen on the user-visible white alpha, not the outer stroke.

    Pens are fitted to the opened/bridged alpha. Where a pattern tip is clipped
    by the layer bounds, the fitted outline runs along the crop edge and lands a
    few pixels outside the original white piece; Photoshop then draws those
    anchors on the outside stroke. Two small residuals remain after that fix:

    * anchors up to ``max_gap`` px outside the white alpha (sub-pixel, but the
      11px Photoshop stroke makes them visible at high zoom);
    * a straight chord between two boundary anchors that bows 1-3 px outside a
      slightly concave/slop edge.

    Stage 1 moves every outside anchor onto the original white-alpha boundary
    (all contours, hole walls included) with zero-length handles. Near misses
    (≤ ``far_pull_cap`` px) use the Euclidean-nearest boundary pixel. Farther
    phantoms — e.g. a fitted hexagon corner that overshoots a flat top onto
    empty canvas — prefer the nearest external ``approxPolyDP`` vertex so the
    snap lands on the real corner instead of the adjacent slant (which would
    inset the whole flat edge by ~8px). Stage 2 inserts one extra boundary
    anchor on short outside-bowing chords so the pen hugs the edge; deviations
    above 3 px are deliberate bridges over notches/ink caps and are left alone.
    Anchor count grows by <10%.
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
    # Polygon vertices of the outer silhouette — flat-top hexagon corners that
    # _sharp_corners misses (135° turns) still appear here.
    vertices=np.zeros((0,2),float)
    if ext:
        ring=max(ext,key=cv2.contourArea)
        coarse=cv2.approxPolyDP(ring.astype(np.float32),2.,True).reshape(-1,2)
        if len(coarse):
            vertices=np.asarray(coarse,float)-pad

    def clipxy(x,y):
        return (int(np.clip(round(float(x)),0,width-1)),
                int(np.clip(round(float(y)),0,height-1)))

    def pull_target(x,y):
        lab=int(labels[y,x])
        if 0<lab<=len(xs):return float(xs[lab-1]),float(ys[lab-1])
        return None

    def vertex_target(ax,ay,search_r=None):
        if vertices.size==0:return None
        radius=float(FIT_PAD if search_r is None else search_r)
        delta=vertices-np.asarray([ax,ay],float)
        d2=(delta*delta).sum(axis=1)
        k=int(np.argmin(d2))
        if float(d2[k])>radius*radius:return None
        return float(vertices[k,0]),float(vertices[k,1])

    def outer_target(x,y):
        lab=int(elabels[y+pad,x+pad])
        if 0<lab<=len(exs):return float(exs[lab-1])-pad,float(eys[lab-1])-pad
        return None

    result=[]
    for path in paths:
        nodes=[list(map(float,n)) for n in path]
        # Stage 1: every anchor outside the white alpha goes onto its edge.
        for n in nodes:
            ax,ay=float(n[0]),float(n[1])
            x,y=clipxy(ax,ay)
            if binary[y,x]==0 and float(dist[y,x])>max_gap:
                tgt=pull_target(x,y)
                if tgt:
                    near_d=float(np.hypot(tgt[0]-ax,tgt[1]-ay))
                    if near_d>far_pull_cap:
                        corner=vertex_target(ax,ay)
                        if corner is not None:tgt=corner
                    n[:]=[tgt[0],tgt[1],tgt[0],tgt[1],tgt[0],tgt[1]]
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
    """Descendant indexes of layers/groups that look like exported path carriers.

    annotate_psd writes each piece path on a carrier *group* (组加蒙版) named
    '<piece> · L<source index> · 路径'. Legacy exports used blank pixel layers
    with the same naming. A re-imported export skips them, so the document
    reports the same pieces as before the export and the source layers are
    traced exactly as they would be in an unexported document.
    """
    from app.psd_export import parse_carrier_name
    shaped=set()
    for index,l in enumerate(psd.descendants()):
        parsed=parse_carrier_name(getattr(l,'name',''))
        if parsed is None:continue
        try:
            if not l.has_vector_mask():continue
        except Exception:continue
        # Group carriers have no pixel body; legacy pixel carriers must stay
        # fully transparent so we never suppress a real content layer.
        if l.is_group():
            shaped.add(index);continue
        if _carrier_is_transparent(l) is False:continue
        shaped.add(index)
    return shaped


def read_regions(stream,include_preview=True):
    """Identify piece paths from a PSD.

    include_preview=True keeps the single-piece workbench contract (PNG data URL).
    Batch headless callers may pass False to skip merged preview decode/encode; region
    geometry must still match the True path (proven by app.batch_cut.compare_preview_skip).
    """
    psd=open_psd(stream);w,h=psd.size
    scale=min(1,(MAX_WORK_PIXELS/(w*h))**.5,4096/max(w,h))
    size=(max(1,int(w*scale)),max(1,int(h*scale)))
    sx,sy=size[0]/w,size[1]/h
    source=None
    if include_preview:
        for l in psd.descendants():
            if l.name.lower() in ['bg','原图','底图','背景'] and not l.is_group() and l.bbox==(0,0,w,h):
                source=l.topil();break
        if source is None:source=_work_preview(psd,size)
        if source is None:source=psd.topil() if psd.has_preview() else psd.composite()
        if source is None:raise ValueError('PSD 没有可读取的图片内容')
        if source.size!=size:source=source.resize(size,Image.Resampling.LANCZOS)
    regions=[];auto_count=0;skipped=[];notch_total=0;merged_splits=0
    own_stroke_layers=[]
    solid_sheets={}
    nested_boxes={layer.bbox for layer in psd.descendants() if layer.kind=='pixel'
                  and layer.parent is not psd and layer.is_visible()}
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
                    source_alpha=alpha
                    alpha,notch_count=prepare_pattern_alpha(alpha,pixels[:,:,:3])
                    notch_total+=notch_count
                    # Visible dark stroke band inner edge from the file's own
                    # stroke stack (alpha-frame px). 0 means: no offset, the
                    # pen stays on the white alpha edge and the crop pad stays
                    # untouched so the paths remain point-identical.
                    inner_offset,_outer=visible_outline_offsets(l)
                    if inner_offset>30.:
                        raise ValueError(f'{l.name} 可见描边带内缘偏移 {inner_offset:.2f}px 超过 30px 上限，需人工确认描边栈')
                    if VISIBLE_OUTLINE_OFFSET_ENABLED and _stroke_chain(l)[1]:
                        own_stroke_layers.append(l.name)
                    pad_extra=int(np.ceil(inner_offset))+2 if inner_offset>0 else 0
                    outline_ctx=_outline_context(psd,l) if inner_offset>0 else None
                    part_notches=_part_bridges_notches(l.name)
                    pieces=_merged_piece_alphas(alpha,min_piece,pad=FIT_PAD+pad_extra)
                    if len(pieces)>1:
                        plain=(l.bbox in nested_boxes and l.kind=='pixel' and l.mask is None
                               and l.vector_mask is None and not l.clipping
                               and l.opacity==255 and not l.effects and not inner_offset)
                        parent=l.parent
                        while plain and parent is not psd:
                            plain=(parent.mask is None and parent.vector_mask is None and not parent.clipping and
                                   parent.opacity==255 and not parent.effects)
                            parent=parent.parent
                        if (plain and l.parent is not psd and solid_sheets.get(l.bbox) and
                                _is_outline_copy(pixels,min_piece,pieces,solid_sheets[l.bbox])):
                            skipped.append(l.name)
                            notch_total-=notch_count
                            continue
                        first=len(regions)
                        # One raster layer holding the whole nest — emit one region per island.
                        # The pen hugs the visible dark stroke band inner edge;
                        # the PSD stroke effect stays a render effect beyond that.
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
                            # H2: 删除台阶斜边密集短拐（alpha/部署帧，reinforce 之后、
                            # inner_offset/offset 与 _scale_paths 之前）。
                            # 判据来源见 Q54 / 方案文档；通过还原本行与 import 回退。
                            piece_paths=merge_short_stair_anchors(piece_paths,piece_white)
                            if inner_offset == 0:
                                piece_paths=simplify_diagonal_stairs(piece_paths,piece_white)
                                piece_paths=smooth_pixel_steps(piece_paths, piece_white, (
                                    (y0 == 0, y0 + piece.shape[0] == opaque.shape[0]),
                                    (x0 == 0, x0 + piece.shape[1] == opaque.shape[1])),
                                    source_alpha[y0:y0+piece.shape[0],x0:x0+piece.shape[1]])
                            if inner_offset>0:
                                # End-stage outward offset onto the visible
                                # outline, still in the alpha frame (before
                                # _scale_paths) per plan §1.1 / F-14.
                                union,out_doc=outline_ctx
                                exclude=union[y0:y0+piece.shape[0],x0:x0+piece.shape[1]]|out_doc[y0:y0+piece.shape[0],x0:x0+piece.shape[1]]
                                piece_paths=offset_paths_to_visible_outline(
                                    piece_paths,piece_white,inner_offset,prepared=piece,
                                    exclude=exclude,outside_doc=out_doc[y0:y0+piece.shape[0],x0:x0+piece.shape[1]])
                            piece_paths=_scale_paths(_offset_paths(piece_paths,x0,y0),sx,sy,l.left,l.top)
                            if not piece_paths:continue
                            _append_region(regions,f'{l.name}-{i}',layer_index,'alpha',0,piece_paths)
                            auto_count+=1;merged_splits+=1
                        if (plain and l.parent is psd and len(regions)-first==len(pieces)
                                and all(len(r['paths'])==1 for r in regions[first:])):
                            edges=_sheet_edges(source_alpha,min_piece,pieces,outline=False)
                            if edges:
                                # Ambiguous root sheets must never suppress another layer.
                                dark=cv2.inRange(pixels,(0,0,0,128),(127,127,127,255))
                                solid_sheets[l.bbox]=None if l.bbox in solid_sheets else (
                                    edges,np.packbits(opaque,axis=1),np.packbits(dark,axis=1))
                        continue
                    x,y,bw,bh=cv2.boundingRect((np.asarray(alpha)>127).astype(np.uint8))
                    if bw:
                        x0,y0=max(0,x-FIT_PAD-pad_extra),max(0,y-FIT_PAD-pad_extra)
                        x1=min(alpha.shape[1],x+bw+FIT_PAD+pad_extra);y1=min(alpha.shape[0],y+bh+FIT_PAD+pad_extra)
                        crop=np.asarray(alpha)[y0:y1,x0:x1]
                        paths,_=snap_outlying_anchors(mask_paths(crop,1.,bridge_part_notches=part_notches),crop)
                        crop_white=opaque[y0:y1,x0:x1]
                        paths=_pull_anchors_to_white_alpha(paths,crop_white)
                        paths=_prune_redundant_anchors(paths,crop_white)
                        paths=reinforce_corner_anchors(paths,crop_white)
                        # H2: 同上，单片裁片路径在 alpha/部署帧合并短拐。
                        paths=merge_short_stair_anchors(paths,crop_white)
                        if inner_offset>0:
                            union,out_doc=outline_ctx
                            exclude=union[y0:y1,x0:x1]|out_doc[y0:y1,x0:x1]
                            paths=offset_paths_to_visible_outline(
                                paths,crop_white,inner_offset,prepared=crop,
                                exclude=exclude,outside_doc=out_doc[y0:y1,x0:x1])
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
    if own_stroke_layers:
        warnings.append('图层自身带描边、跨节点堆叠顺序无法确定，这些图层已退回白 Alpha 边缘：'+', '.join(own_stroke_layers))
    image=''
    if include_preview:
        image=encode_png(source.convert('RGBA'))
    elif not regions and source is None:
        # Headless path still needs a readable document; empty regions with no preview is ok
        # when the file opened and yielded zero pieces.
        pass
    return {'width':size[0],'height':size[1],'original_size':[w,h],'resized':size!=(w,h),'image':image,'regions':regions,'auto_count':auto_count,'notch_count':notch_total,'skipped_layers':skipped,'fit_tolerance_original_px':1.,'warnings':warnings}
