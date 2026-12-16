"""Fit editable cubic paths to pixel outlines without rounding detected corners."""
import cv2
import math
import numpy as np


def _unit(v):
    length=np.linalg.norm(v)
    return v/length if length>1e-9 else np.array([1.,0.])


def _smooth_closed(points,radius=2):
    """Average a closed ring so 1px alpha stairs do not become hard corners."""
    points=np.asarray(points,dtype=float)
    n=len(points)
    if radius<1 or n<max(12,radius*6):return points
    idx=np.arange(-radius,radius+1)
    return np.mean(points[(np.arange(n)[:,None]+idx)%n],axis=1)


def _smooth_open(points,radius=3,endpoint_guard=0):
    """Smooth one edge without pulling its corner endpoints."""
    points=np.asarray(points,dtype=float)
    n=len(points)
    if radius<1 or n<radius*2+2:return points
    out=np.empty_like(points)
    for i in range(n):
        out[i]=points[max(0,i-radius):min(n,i+radius+1)].mean(0)
    out[0]=points[0];out[-1]=points[-1]
    guard=min(int(endpoint_guard),max(0,(n-1)//2))
    if guard:
        out[:guard+1]=points[:guard+1]
        out[-guard-1:]=points[-guard-1:]
    return out


def _sideways(points,start,end):
    chord=end-start;chord_len=float(np.linalg.norm(chord))
    if chord_len<=1e-9:return 0.,0.
    rel=points-start
    return chord_len,float(np.max(np.abs(chord[0]*rel[:,1]-chord[1]*rel[:,0])/chord_len))


def _outward_dt(mask):
    binary=np.ascontiguousarray(np.asarray(mask)>127,dtype=np.uint8)*255
    return cv2.distanceTransform(255-binary,cv2.DIST_L2,cv2.DIST_MASK_PRECISE),binary


def _sample_outside(outside,p):
    """Bilinear DT sample — nearest-pixel rounding false-flags boundary-hugging curves."""
    height,width=outside.shape
    x=float(p[0]);y=float(p[1])
    if x<-.5 or y<-.5 or x>width-.5 or y>height-.5:return 1e9
    x0=int(np.floor(x));y0=int(np.floor(y))
    x1=min(x0+1,width-1);y1=min(y0+1,height-1)
    x0=max(0,x0);y0=max(0,y0)
    fx=x-x0;fy=y-y0
    v00=float(outside[y0,x0]);v10=float(outside[y0,x1])
    v01=float(outside[y1,x0]);v11=float(outside[y1,x1])
    return (1-fy)*((1-fx)*v00+fx*v10)+fy*((1-fx)*v01+fx*v11)


def _segment_escapes(outside,a,b,c,d,max_out=0.75,samples=20):
    """True if the cubic (or chord) goes further outside the solid than max_out."""
    for t in np.linspace(0,1,samples):
        u=1-t
        p=u*u*u*np.asarray(a,float)+3*u*u*t*np.asarray(b,float)+3*u*t*t*np.asarray(c,float)+t*t*t*np.asarray(d,float)
        if _sample_outside(outside,p)>max_out:return True
    return False


def _project_inside(outside,binary,p,max_out=0.75):
    """Pull a point that sits outside the solid back onto the boundary band."""
    p=np.asarray(p,dtype=float)
    if _sample_outside(outside,p)<=max_out:return p
    height,width=outside.shape
    x=int(np.clip(round(float(p[0])),0,width-1));y=int(np.clip(round(float(p[1])),0,height-1))
    cy,cx=y,x
    for _ in range(32):
        if binary[cy,cx]>0 and float(outside[cy,cx])<=max_out:break
        patch=outside[max(0,cy-1):cy+2,max(0,cx-1):cx+2]
        if patch.size==0:break
        dy,dx=np.unravel_index(int(np.argmin(patch)),patch.shape)
        ny=max(0,cy-1)+int(dy);nx=max(0,cx-1)+int(dx)
        if (ny,nx)==(cy,cx):break
        cy,cx=ny,nx
    return np.array([float(cx),float(cy)])


def _fit(points,left,right,tolerance,depth=0,outside=None,max_out=0.75):
    if len(points)==2:
        return [(points[0],points[0],points[-1],points[-1])]
    distances=np.linalg.norm(np.diff(points,axis=0),axis=1)
    total=float(distances.sum())
    if total<=1e-9:
        return [(points[0],points[0],points[-1],points[-1])]
    # Near-linear spans, including 1px alpha stairs, collapse to one chord.
    # A stair's lateral jitter is about 1px; that must not become a chain of kinks.
    if len(points)>=4:
        chord_len,bulge=_sideways(points,points[0],points[-1])
        chord=(points[0],points[0],points[-1],points[-1])
        if chord_len>1e-9 and bulge<=max(tolerance,1.25) and total<=chord_len*1.08+tolerance:
            if outside is None or not _segment_escapes(outside,*chord,max_out=max(max_out,1.0)):
                return [chord]
    u=np.r_[0.,np.cumsum(distances)];u/=u[-1]
    split=len(points)//2
    for attempt in range(10):
        v=1-u
        b=np.array([v**3,3*v*v*u,3*v*u*u,u**3]).T
        residual=points-(b[:,0]+b[:,1])[:,None]*points[0]-(b[:,2]+b[:,3])[:,None]*points[-1]
        a=np.stack([b[:,1,None]*left,b[:,2,None]*right],axis=2).reshape(-1,2)
        lengths=np.linalg.lstsq(a,residual.reshape(-1),rcond=None)[0]
        chord=np.linalg.norm(points[-1]-points[0])
        if np.any(lengths<1e-6) or np.any(lengths>chord*3):
            lengths=np.array([chord/3,chord/3])
        lengths=np.minimum(lengths,max(chord/3,1.))
        controls=np.array([points[0],points[0]+left*lengths[0],points[-1]+right*lengths[1],points[-1]])
        fitted=b@controls;delta=fitted-points
        errors=np.linalg.norm(delta,axis=1);split=int(np.argmax(errors))
        escapes=outside is not None and _segment_escapes(outside,*controls,max_out=max_out)
        if errors[split]<=tolerance and not escapes:
            return [tuple(controls)]
        if errors[split]<=tolerance and escapes:
            shrunk=_shrink_outside_cubic(*controls,outside,max_out=max_out)
            if not _segment_escapes(outside,*shrunk,max_out=max_out):
                return [shrunk]
            if len(points)>3 and depth<32:break
        if len(points)<=3 or depth>=32:
            mid=points[len(points)//2]
            if len(points)<=3:
                return [(points[0],points[0],mid,mid),(mid,mid,points[-1],points[-1])] if len(points)==3 else [(points[0],points[0],points[-1],points[-1])]
            break
        if errors[split]>tolerance*8:break
        # Newton projection removes chord-parameter bias on long smooth arcs.
        first=3*(v*v)[:,None]*(controls[1]-controls[0])+6*(v*u)[:,None]*(controls[2]-controls[1])+3*(u*u)[:,None]*(controls[3]-controls[2])
        second=6*v[:,None]*(controls[2]-2*controls[1]+controls[0])+6*u[:,None]*(controls[3]-2*controls[2]+controls[1])
        denominator=np.sum(first*first+delta*second,axis=1)
        step=np.divide(np.sum(delta*first,axis=1),denominator,out=np.zeros_like(u),where=np.abs(denominator)>1e-9)
        updated=np.clip(u-step,0,1);updated[0]=0;updated[-1]=1
        if np.any(np.diff(updated)<=0):break
        u=updated
    split=max(1,min(len(points)-2,split))
    tangent=_unit(points[max(0,split-10)]-points[min(len(points)-1,split+10)])
    return _fit(points[:split+1],left,tangent,tolerance,depth+1,outside,max_out)+_fit(points[split:],-tangent,right,tolerance,depth+1,outside,max_out)


def _merge_segments(segments,tolerance,outside=None,max_out=0.75):
    """Join consecutive near-colinear / tiny spans so edges are not a dense zigzag."""
    if len(segments)<2:return segments
    out=[segments[0]]
    for seg in segments[1:]:
        a0,b0,c0,d0=out[-1]
        a1,b1,c1,d1=seg
        pts=np.stack([a0,d0,a1,d1])
        _,bulge=_sideways(pts,a0,d1)
        turn=_unit(d0-a0)@_unit(d1-a1)
        short=min(np.linalg.norm(d0-a0),np.linalg.norm(d1-a1))<=max(8.,tolerance*6)
        left_flat=np.linalg.norm(b0-a0)<=1e-6 and np.linalg.norm(c0-d0)<=1e-6
        right_flat=np.linalg.norm(b1-a1)<=1e-6 and np.linalg.norm(c1-d1)<=1e-6
        merged=(a0,a0,d1,d1)
        # Flat+nearly colinear only. Short+sharp merges used to cut corners outside the ink.
        if left_flat and right_flat and bulge<=tolerance and turn>=.985:
            if outside is None or not _segment_escapes(outside,*merged,max_out=max_out):
                out[-1]=merged
                continue
        elif left_flat and right_flat and short and turn>=.995 and bulge<=tolerance*.5:
            if outside is None or not _segment_escapes(outside,*merged,max_out=max_out):
                out[-1]=merged
                continue
        out.append(seg)
    return out


def _sharp_corners(points):
    """Real pattern corners. approxPolyDP drops 1px stairs before the turn test."""
    n=len(points)
    if n<12:return []
    coarse=cv2.approxPolyDP(np.asarray(points,np.float32),2.,True).reshape(-1,2)
    if len(coarse)<3:return []
    found=[]
    for i,p in enumerate(coarse):
        turn=float(_unit(p-coarse[i-1])@_unit(coarse[(i+1)%len(coarse)]-p))
        if turn>=.5:continue
        index=int(np.argmin(np.linalg.norm(points-p,axis=1)))
        found.append((index,np.asarray(p,float)))
    if not found:return []
    found.sort(key=lambda item:item[0])
    deduped=[found[0]]
    for item in found[1:]:
        if item[0]-deduped[-1][0]<=6:continue
        deduped.append(item)
    if len(deduped)>1 and (deduped[0][0]-deduped[-1][0])%n<=6:deduped.pop()
    return deduped


def _real_tip_apexes(mask,max_depth=24.,max_width=36.):
    """Apexes of genuine outward pattern tips that the close filter must keep.

    A real tip and a removable ink cap look alike to the close filter, but the
    real tip is a shallow, partly filled pocket at a cluster of true corners,
    with long flanks on both sides. Returning these lets the bridge and fold
    filters skip them without a cross-function notch mask.
    """
    binary=np.ascontiguousarray(np.asarray(mask)>127,dtype=np.uint8)*255
    contours=cv2.findContours(binary,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE)[0]
    if not contours:return []
    raw=max(contours,key=cv2.contourArea).reshape(-1,2)
    corners=_sharp_corners(raw)
    if len(corners)<4:return []
    corner_xy=np.asarray([p for _,p in corners],float)
    kw=int(max_width)//2*2+1;kd=int(max_depth)//2*2+1
    closed=cv2.morphologyEx(binary,cv2.MORPH_CLOSE,cv2.getStructuringElement(cv2.MORPH_RECT,(kw,kd)))
    added=((closed>0)&(binary==0)).astype(np.uint8)
    count,labels,stats,centroids=cv2.connectedComponentsWithStats(added)
    tips=[]
    for i in range(1,count):
        x=int(stats[i,cv2.CC_STAT_LEFT]);y=int(stats[i,cv2.CC_STAT_TOP])
        w=int(stats[i,cv2.CC_STAT_WIDTH]);h=int(stats[i,cv2.CC_STAT_HEIGHT]);area=int(stats[i,cv2.CC_STAT_AREA])
        if not (180<=area<=864 and w<=42 and h<=30):continue
        if area/(w*h)>0.95:continue
        cx,cy=centroids[i]
        near=np.linalg.norm(corner_xy-np.array([cx,cy]),axis=1)<=25.
        if int(near.sum())<4:continue
        apex=corner_xy[np.argmin(np.linalg.norm(corner_xy-np.array([cx,cy]),axis=1))]
        index=int(np.argmin(np.linalg.norm(raw-apex,axis=1)))
        n=len(raw)
        for direction in (1,-1):
            walk=0.;previous=apex
            reached=False
            for step in range(1,min(241,n)):
                point=raw[(index+direction*step)%n]
                walk+=float(np.linalg.norm(point-previous))
                previous=point
                if walk>=120.:
                    reached=True
                    break
            if not reached or float(np.linalg.norm(point-apex))<60.:
                break
        else:
            tips.append(apex)
    return tips


def _drop_short_corner_folds(corners,orientation,protected_tips=(),forced_folds=()):
    """Ignore a narrow four-corner inward fold between two long edge runs."""
    corners=list(corners)
    if len(corners)<6:return corners,set()
    remove=set()
    fold_spans=set()
    count=len(corners)
    for i in range(count):
        ids=[(i+j)%count for j in range(-1,5)]
        before,p0,p1,p2,p3,after=[np.asarray(corners[j][1],float) for j in ids]
        forced=any(all(x0<=p[0]<=x1 and y0<=p[1]<=y1 for p in (p0,p1,p2,p3))
                   for x0,y0,x1,y1 in forced_folds)
        if not forced and any(np.linalg.norm(p2-tip)<=25. or np.linalg.norm(p3-tip)<=25.
                              for tip in protected_tips):
            continue
        lengths=[float(np.linalg.norm(v)) for v in (p0-before,p1-p0,p2-p1,p3-p2,after-p3)]
        mouth=float(np.linalg.norm(p3-p0))
        if forced:
            if not (4<=mouth<=32):continue
        else:
            if lengths[0]<100 or lengths[4]<100:continue
            if not (8<=lengths[1]<=30 and lengths[2]<=15 and 8<=lengths[3]<=30 and mouth<=15):continue
        _,depth=_sideways(np.stack([p0,p1,p2,p3]),p0,p3)
        if depth<8:continue
        chord=p3-p0;side=p1-p0
        cross=float(chord[0]*side[1]-chord[1]*side[0])
        # cv2 outer contours run clockwise here. Only a detour toward the solid
        # interior has the same sign as the oriented contour area; the opposite
        # sign is a real outward tab whose corners must remain.
        if cross*orientation<=0:continue
        remove.update((ids[2],ids[3]))
        fold_spans.add((corners[ids[1]][0],corners[ids[4]][0]))
    return [corner for index,corner in enumerate(corners) if index not in remove],fold_spans


def _collapse_narrow_inward_valleys(corners,orientation,raw_count,max_width=100.,min_flank=500.):
    """Turn a narrow flat at the bottom of a long V into one sharp anchor."""
    corners=list(corners)
    if len(corners)<4:return corners
    collapsed=[];index=0
    while index<len(corners):
        nxt=index+1
        if nxt>=len(corners):
            collapsed.append(corners[index]);break
        before=np.asarray(corners[index-1][1],float)
        p0=np.asarray(corners[index][1],float)
        p1=np.asarray(corners[nxt][1],float)
        after=np.asarray(corners[(nxt+1)%len(corners)][1],float)
        short=p1-p0;incoming=p0-before;outgoing=after-p1
        cross0=float(incoming[0]*short[1]-incoming[1]*short[0])
        cross1=float(short[0]*outgoing[1]-short[1]*outgoing[0])
        inward=cross0*orientation<0 and cross1*orientation<0
        if (inward and np.linalg.norm(short)<=max_width and
                np.linalg.norm(incoming)>=min_flank and np.linalg.norm(outgoing)>=min_flank):
            start=int(corners[index][0]);end=int(corners[nxt][0])
            span=(end-start)%raw_count
            middle=(start+span//2)%raw_count
            collapsed.append((middle,(p0+p1)/2))
            index+=2
        else:
            collapsed.append(corners[index]);index+=1
    return collapsed


def _collapse_narrow_valley_outline(raw,max_width=100.,min_flank=500.):
    """Remove the short flat raster run before fitting a long narrow V."""
    raw=np.asarray(raw,float)
    corners=_sharp_corners(raw)
    if len(corners)<4:return raw
    orientation=float(cv2.contourArea(raw.astype(np.float32),oriented=True))
    for index in range(len(corners)-1):
        start,p0=corners[index];end,p1=corners[index+1]
        before=np.asarray(corners[index-1][1],float)
        after=np.asarray(corners[(index+2)%len(corners)][1],float)
        short=p1-p0;incoming=p0-before;outgoing=after-p1
        cross0=float(incoming[0]*short[1]-incoming[1]*short[0])
        cross1=float(short[0]*outgoing[1]-short[1]*outgoing[0])
        if (cross0*orientation<0 and cross1*orientation<0 and
                np.linalg.norm(short)<=max_width and
                np.linalg.norm(incoming)>=min_flank and np.linalg.norm(outgoing)>=min_flank):
            midpoint=(np.asarray(p0,float)+np.asarray(p1,float))/2
            return np.concatenate([raw[:start],midpoint[None,:],raw[end+1:]],axis=0)
    return raw


def _drop_terminal_corner_stubs(segments,max_length=15.):
    """Merge a tiny terminal fragment into its incoming run before a long true edge."""
    segments=list(segments)
    if len(segments)<3:return segments
    out=[];count=len(segments)
    for i,segment in enumerate(segments):
        a,b,c,d=segment
        prev=segments[(i-1)%count];nxt=segments[(i+1)%count]
        length=float(np.linalg.norm(d-a));prev_length=float(np.linalg.norm(prev[3]-prev[0]))
        next_length=float(np.linalg.norm(nxt[3]-nxt[0]))
        incoming=float(_unit(a-prev[0])@_unit(d-a))
        corner=float(_unit(d-a)@_unit(nxt[3]-nxt[0]))
        if length<=max_length and prev_length>max_length and next_length>100 and incoming>=.95 and corner<.5:
            if out:
                pa,_,_,_=out[-1]
                out[-1]=(pa,pa.copy(),np.asarray(d).copy(),np.asarray(d).copy())
            continue
        out.append(segment)
    return out


def _polyline_keep(points,max_err=0.6,max_turn=0.999):
    """Anchors of a finished pen: zero-handle chords, turn about 2°, stay within max_err of the outline."""
    points=np.asarray(points,float)
    n=len(points)
    if n<=2:return points
    keep=[0]
    i=1
    while i<n-1:
        start=keep[-1]
        nxt=min(n-1,i+1)
        _,bulge=_sideways(points[start:nxt+1],points[start],points[nxt])
        turn_ok=True
        if len(keep)>=2 and float(np.linalg.norm(points[nxt]-points[start]))>1e-6:
            prev=_unit(points[start]-points[keep[-2]])
            if float(prev@_unit(points[nxt]-points[start]))<max_turn:turn_ok=False
        if bulge>max_err or not turn_ok:
            if i>start:keep.append(i)
            else:keep.append(nxt);i+=1
        i+=1
    if keep[-1]!=n-1:keep.append(n-1)
    return points[np.array(keep)]


def _chord_segments(samples,closed):
    samples=np.asarray(samples,float)
    n=len(samples)
    if n<2:return []
    segs=[]
    steps=n if closed else n-1
    for i in range(steps):
        a=samples[i];d=samples[(i+1)%n]
        if float(np.linalg.norm(d-a))<0.4:continue
        segs.append((a,a.copy(),d,d.copy()))
    return segs


def _simplify(points,closed,epsilon=0.35):
    """Drop stair noise. epsilon is the max distance from the pen to this outline."""
    points=np.asarray(points,np.float32)
    if len(points)<3:return np.asarray(points,float)
    # Open spans may coalesce raster stairs up to the same 0.85px limit used by
    # _span_segments. Measure against the original span, not an intermediate
    # epsilon=.35 polyline, so a real bow above the straight gate stays curved.
    if not closed:
        return _polyline_keep(points,max_err=.85,max_turn=-1.)
    return np.asarray(cv2.approxPolyDP(points,epsilon,closed).reshape(-1,2),float)


def _span_segments(span,outside,max_out,closed=False,refine_err=None):
    span=np.asarray(span,float)
    if len(span)<2:return []
    if not closed:
        _,bulge=_sideways(span,span[0],span[-1])
        arc=float(np.linalg.norm(np.diff(span,axis=0),axis=1).sum())
        chord_len=float(np.linalg.norm(span[-1]-span[0]))
        # Straight side, including a 1px stair after smoothing. A real bow fails this.
        # Outer-ink refinement must not tighten this gate: a 0.49px stair still collapses.
        if bulge<=.85 and arc<=chord_len*1.02+1.5:
            chord=(span[0],span[0].copy(),span[-1],span[-1].copy())
            if outside is None or not _segment_escapes(outside,*chord,max_out=max(max_out,1.)):
                return [chord]
        simplified=_simplify(span,False)
        if refine_err is not None:
            simplified=_polyline_keep(span,max_err=refine_err,max_turn=-1.)
        segments=_chord_segments(simplified,False)
        if outside is not None and len(segments)==1:
            # The straight-span candidate may have been rejected because its chord
            # leaves the solid. Do not recreate that same chord in the simplifier
            # fallback: constrain fallback anchors to the allowed boundary band.
            projection_out=max(0.,max_out-1e-3)
            allowed=np.asarray(outside<=projection_out,dtype=np.uint8)*255
            for a,b,c,d in segments:
                if _segment_escapes(outside,a,b,c,d,max_out=max_out):
                    a=_project_inside(outside,allowed,a,projection_out)
                    d=_project_inside(outside,allowed,d,projection_out)
                chord=(a,a.copy(),d,d.copy())
                if not _segment_escapes(outside,*chord,max_out=max_out):
                    return [chord]
        return segments
    simplified=_simplify(span,True)
    if len(simplified)>=2 and np.linalg.norm(simplified[0]-simplified[-1])<1e-3:simplified=simplified[:-1]
    return _chord_segments(simplified,True)


def _shrink_outside_cubic(a,b,c,d,outside,max_out=0.75):
    """Shorten handles until the cubic stays inside.

    If even the chord leaves the solid (concave notch mouth), keep the least-bad
    shrink — never invent a longer outside cut.
    """
    a=np.asarray(a,float);b=np.asarray(b,float);c=np.asarray(c,float);d=np.asarray(d,float)
    best=(a,b,c,d);best_peak=1e9
    for scale in (1.,.85,.7,.55,.4,.25,.1,0.):
        bb=a+(b-a)*scale;cc=d+(c-d)*scale
        peak=0.
        for t in np.linspace(0,1,16):
            u=1-t;p=u*u*u*a+3*u*u*t*bb+3*u*t*t*cc+t*t*t*d
            peak=max(peak,_sample_outside(outside,p))
        if peak<=max_out:return (a,bb,cc,d)
        if peak<best_peak:best_peak=peak;best=(a,bb,cc,d)
    return best


def _clamp_segments(segments,outside,binary,max_out=0.75):
    """Project anchors that sit outside, then shrink handles that still escape."""
    if outside is None or not segments:return segments
    clamped=[]
    for a,b,c,d in segments:
        a=_project_inside(outside,binary,a,max_out)
        d=_project_inside(outside,binary,d,max_out)
        clamped.append(_shrink_outside_cubic(a,b,c,d,outside,max_out=max_out))
    return clamped


def contour_path(contour,tolerance=1.,mask=None,max_out=1.,endpoint_guard=0,drop_short_folds=True,refine_err=None,forced_folds=None):
    """Match finished pens: zero-handle anchors, ~2° turns, sharp only at real corners.

    Bezier handles were bowing off the ink. Finished paths keep the handle on the
    anchor and stay smooth by placing the next point before the line visibly turns.
    # TODO:Q20:待确认 像素中心/透明侧外缘的 Pen 基准未定：8831 5XL 上零内切与外弓上限冲突，见任务板 Q20。
    """
    raw=np.asarray(contour,dtype=float).reshape(-1,2)
    if len(raw)<3:return []
    raw=_collapse_narrow_valley_outline(raw)
    outside=None
    tips=()
    if mask is not None:
        outside,_=_outward_dt(mask)
        tips=_real_tip_apexes(mask)
    # Corners come from the raw outline so smoothing cannot round them off.
    sharp=_sharp_corners(raw)
    orientation=float(cv2.contourArea(raw.astype(np.float32),oriented=True))
    sharp=_collapse_narrow_inward_valleys(sharp,orientation,len(raw))
    corners,fold_spans=(_drop_short_corner_folds(sharp,orientation,tips,forced_folds or ())
                        if drop_short_folds else (sharp,set()))
    min_x,max_x=float(raw[:,0].min()),float(raw[:,0].max())
    wide_side_corners=max_x-min_x>=6000.
    if len(corners)<2:
        segments=_span_segments(_smooth_closed(raw,radius=4),outside,max_out,closed=True,refine_err=refine_err)
    else:
        segments=[]
        count=len(raw)
        for i,(start,start_xy) in enumerate(corners):
            end,end_xy=corners[(i+1)%len(corners)]
            indices=np.arange(start,end+1 if end>start else end+count+1)%count
            if (start,end) in fold_spans:
                segments.append((start_xy,start_xy.copy(),end_xy.copy(),end_xy.copy()))
                continue
            raw_span=raw[indices]
            _,raw_bulge=_sideways(raw_span,raw_span[0],raw_span[-1])
            guard=endpoint_guard if raw_bulge>2. else 0
            force_guard_support=bool(guard and wide_side_corners and (
                min(abs(start_xy[0]-min_x),abs(start_xy[0]-max_x),
                    abs(end_xy[0]-min_x),abs(end_xy[0]-max_x))<=1.
            ))
            if force_guard_support:
                guard=9
            # A moving average of radius 9 pulls the 1px outer stroke back into the white.
            # Radius 2 removes the 0.49px stair and keeps this outer edge.
            span=_smooth_open(raw_span,radius=2,endpoint_guard=guard) if refine_err is not None else _smooth_open(raw_span,radius=9,endpoint_guard=guard)
            span[0]=start_xy;span[-1]=end_xy
            if force_guard_support and len(span)>guard*2+1:
                # Keep one raw-outline support point beside each true corner.
                # Smoothing already preserves this guard band; splitting here
                # prevents the later polyline simplifier from spanning across it
                # and moving the filled edge one raster pixel inside the solid.
                leading=list(range(0,guard,5))+[guard]
                boundaries=leading+[len(span)-1-index for index in reversed(leading)]
                boundaries=sorted(set(boundaries))
                for start_index,end_index in zip(boundaries,boundaries[1:]):
                    guarded_span=span[start_index:end_index+1]
                    segments.extend(_span_segments(guarded_span,outside,max_out,closed=False,refine_err=refine_err))
            else:
                segments.extend(_span_segments(span,outside,max_out,closed=False,refine_err=refine_err))
    segments=_drop_terminal_corner_stubs(segments)
    if len(segments)<2:return []
    nodes=[]
    for i,(a,b,c,d) in enumerate(segments):
        incoming=segments[i-1][2]
        nodes.append([*a,*incoming,*b])
    return [[round(float(v),5) for v in n] for n in nodes]


def _square_notch_cut(mask,void_xy,bridge_xy,mouth_pad=4.):
    """Replace a jagged ink-capped notch void with a clean rectangle.

    Only called for voids that prepare_pattern_alpha already verified as grey-capped
    positioning notches — never for arbitrary convexity defects (sleeve tips / armholes).
    """
    coords=np.asarray(void_xy,dtype=float).reshape(-1,2)
    bridge=np.asarray(bridge_xy,dtype=float).reshape(-1,2)
    if len(coords)<4 or len(bridge)<1:return mask
    center=coords.mean(0)
    outward=_unit(bridge.mean(0)-center);into=-outward
    along=np.array([-into[1],into[0]])
    depths=np.concatenate([coords,bridge])-center;depths=depths@into
    across=(coords-center)@along
    d_ext=float(np.percentile(depths,5));d_inn=float(np.percentile((coords-center)@into,95))
    if d_inn-d_ext<4:return mask
    half_w=float(max(2.5,(np.percentile(across,90)-np.percentile(across,10))/2))
    height,width=mask.shape
    fill=np.zeros_like(mask)
    for x,y in np.round(np.concatenate([coords,bridge])).astype(np.int32):
        if 0<=y<height and 0<=x<width:fill[y,x]=1
    mask=mask.copy();mask[cv2.dilate(fill,np.ones((2,2),np.uint8))>0]=255
    mouth=d_ext-mouth_pad
    c0=center+into*mouth-along*half_w
    c1=center+into*d_inn-along*half_w
    c2=center+into*d_inn+along*half_w
    c3=center+into*mouth+along*half_w
    cv2.fillPoly(mask,[np.round(np.stack([c0,c1,c2,c3])).astype(np.int32).reshape(-1,1,2)],0)
    outward_strip=np.round(np.stack([c0+outward*3,c3+outward*3,c3,c0])).astype(np.int32)
    cv2.fillPoly(mask,[outward_strip.reshape(-1,1,2)],0)
    return mask


def prepare_pattern_alpha(mask,rgb=None,max_gap=3):
    """Open ink-capped edge notches; square only those confirmed voids.

    Never bridge across opaque white material. Do not reshape unrelated
    convexity (armholes, pointed tips) — that regresses outer contours.
    """
    binary=np.ascontiguousarray(np.asarray(mask)>127,dtype=np.uint8)*255
    if rgb is None:return binary,0
    curves,hierarchy=cv2.findContours(binary,cv2.RETR_CCOMP,cv2.CHAIN_APPROX_SIMPLE)
    if hierarchy is None:return binary,0
    candidates=[]
    for i,c in enumerate(curves):
        x,y,w,h=cv2.boundingRect(c)
        if hierarchy[0,i,3]>=0 and cv2.contourArea(c)>=12 and min(w,h)>=3 and max(w,h)<=100:
            candidates.append((c,x,y,w,h))
    if not candidates:return binary,0
    solid=np.zeros_like(binary)
    cv2.drawContours(solid,[c for i,c in enumerate(curves) if hierarchy[0,i,3]<0],-1,255,-1)
    distance=cv2.distanceTransform(np.pad(solid,1),cv2.DIST_L2,cv2.DIST_MASK_PRECISE)
    result=binary.copy();count=0;height,width=binary.shape
    for c,x,y,w,h in candidates:
        local=np.zeros((h,w),np.uint8);cv2.drawContours(local,[c-[x,y]],-1,1,-1)
        void=(local>0)&(binary[y:y+h,x:x+w]==0)
        local_distance=distance[y+1:y+h+1,x+1:x+w+1]
        starts=np.argwhere(void&(local_distance<=max_gap+1))
        if not len(starts):continue
        bridge=set()
        for dy,dx in starts:
            py,px=int(y+dy+1),int(x+dx+1)
            for _ in range(max_gap+3):
                if distance[py,px]<=0:break
                if 0<py<=height and 0<px<=width and binary[py-1,px-1]:bridge.add((py-1,px-1))
                neighborhood=distance[py-1:py+2,px-1:px+2]
                # On flat edges, equally short routes must go straight through the
                # cap instead of drifting diagonally into adjacent white material.
                shortest=neighborhood==neighborhood.min()
                step_cost=np.array([[2,1,2],[1,0,1],[2,1,2]])
                row,col=np.unravel_index(np.argmin(np.where(shortest,step_cost,9)),neighborhood.shape)
                ny,nx=py+int(row)-1,px+int(col)-1
                if distance[ny,nx]>=distance[py,px]:break
                py,px=ny,nx
        if not bridge:continue
        yy,xx=np.array(list(bridge)).T
        if np.mean(np.mean(np.asarray(rgb)[yy,xx,:3],axis=1)<245)<.7:continue
        result[yy,xx]=0;count+=1
        vys,vxs=np.where(void)
        result=_square_notch_cut(result,np.stack([vxs+x,vys+y],1),np.array([[px,py] for py,px in bridge],float))
    return result,count


def _bridge_small_edge_notches(mask,max_depth=24.,max_width=36.,protected_tips=None):
    """Fill isolated tiny edge bites so pens skim past them like finished paths.

    Uses morphological close to find notch pockets, then keeps periodic scallops:
    a filled pocket with two similar neighbors is left alone. Genuine pattern
    tips passed in ``protected_tips`` are never filled.
    """
    binary=np.ascontiguousarray(np.asarray(mask)>127,dtype=np.uint8)*255
    tips=_real_tip_apexes(binary,max_depth,max_width) if protected_tips is None else protected_tips
    kw=int(max_width)//2*2+1;kd=int(max_depth)//2*2+1
    closed=cv2.morphologyEx(binary,cv2.MORPH_CLOSE,cv2.getStructuringElement(cv2.MORPH_RECT,(kw,kd)))
    added=((closed>0)&(binary==0)).astype(np.uint8)
    count,labels,stats,_=cv2.connectedComponentsWithStats(added)
    pockets=[]
    height,width=binary.shape
    for i in range(1,count):
        x=int(stats[i,cv2.CC_STAT_LEFT]);y=int(stats[i,cv2.CC_STAT_TOP])
        w=int(stats[i,cv2.CC_STAT_WIDTH]);h=int(stats[i,cv2.CC_STAT_HEIGHT]);area=int(stats[i,cv2.CC_STAT_AREA])
        if area<4 or w>max_width+6 or h>max_depth+6 or area>max_width*max_depth:continue
        # A close pocket clipped by a side of the crop, with solid continuing on
        # only one vertical side, is the wedge beside a real convex corner. A true
        # side notch has solid both above and below its mouth and remains bridgeable.
        if (x==0 or x+w==width) and h>=8:
            edge_x=0 if x==0 else width-1
            above=bool(np.any(binary[max(0,y-2):y,edge_x]))
            below=bool(np.any(binary[y+h:min(height,y+h+2),edge_x]))
            if not (above and below):continue
        cx=stats[i,cv2.CC_STAT_LEFT]+w/2;cy=stats[i,cv2.CC_STAT_TOP]+h/2
        pockets.append((i,cx,cy,w,h))
    result=binary.copy()
    for i,cx,cy,w,h in pockets:
        neighbors=0
        for j,cx2,cy2,w2,h2 in pockets:
            if i==j:continue
            if (cx-cx2)**2+(cy-cy2)**2<=(max(48.,2.8*max(w,w2)))**2 and abs(h-h2)<=10 and abs(w-w2)<=14:
                neighbors+=1
        if neighbors>=2:continue
        if any(area>=180 and (cx-tip[0])**2+(cy-tip[1])**2<=25.**2 for tip in tips):continue
        result[labels==i]=255
    return result


def _protected_notch_boxes(mask,max_depth=24.,max_width=36.):
    """Pockets HEAD's auto-tip guard keeps but explicit protected_tips=[] bridges."""
    binary=np.ascontiguousarray(np.asarray(mask)>127,dtype=np.uint8)*255
    plain=_bridge_small_edge_notches(binary,max_depth,max_width,protected_tips=[])
    auto=_bridge_small_edge_notches(binary,max_depth,max_width)
    added=((plain>0)&(auto==0)&(binary==0)).astype(np.uint8)
    count,_,stats,_=cv2.connectedComponentsWithStats(added)
    boxes=[]
    for i in range(1,count):
        x=int(stats[i,cv2.CC_STAT_LEFT]);y=int(stats[i,cv2.CC_STAT_TOP])
        w=int(stats[i,cv2.CC_STAT_WIDTH]);h=int(stats[i,cv2.CC_STAT_HEIGHT])
        if int(stats[i,cv2.CC_STAT_AREA])<4:continue
        boxes.append((x-2,y-2,x+w+2,y+h+2))
    return boxes


def _outer_pixel_edges(contour,binary,amount=.5):
    """Move an external contour from boundary-pixel centers to its transparent edge."""
    points=np.asarray(contour,dtype=float).reshape(-1,2)
    height,width=binary.shape
    shifted=points.copy()
    for index,(x,y) in enumerate(points):
        ix=int(round(x));iy=int(round(y));direction=np.zeros(2,float)
        for dy,dx in ((-1,-1),(-1,0),(-1,1),(0,-1),(0,1),(1,-1),(1,0),(1,1)):
            nx=ix+dx;ny=iy+dy
            if nx<0 or nx>=width or ny<0 or ny>=height or binary[ny,nx]==0:
                direction+=(dx,dy)
        length=float(np.linalg.norm(direction))
        if length>1e-6:shifted[index]+=direction/length*amount
    return shifted.reshape(-1,1,2)


def _expanded_outer_mask(binary,amount):
    if amount<=0:return binary
    outside=cv2.distanceTransform(255-binary,cv2.DIST_L2,cv2.DIST_MASK_PRECISE)
    return np.asarray(outside<=amount,dtype=np.uint8)*255


def mask_paths(mask,tolerance=1.,bridge_notches=True,max_out=1.,align_outer_ink=False,outer_offset=0.,bridge_part_notches=False):
    """Return outer curves plus meaningful holes, excluding tiny alpha pinholes.

    By default small isolated edge notches are bridged so the pen skims past them
    (finished collar paths). Pass bridge_notches=False to keep opened notch geometry.
    Paths are constrained not to leave the solid by more than max_out pixels.
    """
    binary=np.ascontiguousarray(np.asarray(mask)>127,dtype=np.uint8)*255
    outer_pad=int(np.ceil(float(outer_offset)))+2 if outer_offset>0 else 0
    if outer_pad:
        binary=np.pad(binary,outer_pad,mode='constant')
    forced=()
    if bridge_notches:
        if bridge_part_notches:
            forced=_protected_notch_boxes(binary)
        binary=_bridge_small_edge_notches(binary)
    curves,hierarchy=cv2.findContours(binary,cv2.RETR_CCOMP,cv2.CHAIN_APPROX_NONE)
    if hierarchy is None:return []
    outer_binary=_expanded_outer_mask(binary,float(outer_offset))
    outer_curves=cv2.findContours(outer_binary,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE)[0]
    if not outer_curves:return []
    largest=max(cv2.contourArea(c) for c in outer_curves)
    minimum_outer=max(64.,largest*.0005)
    paths=[]
    for c in outer_curves:
        if cv2.contourArea(c)<minimum_outer:continue
        paths.append(contour_path(
            _outer_pixel_edges(c,outer_binary) if align_outer_ink and outer_offset<=0 else c,
            tolerance,mask=outer_binary,max_out=max_out,
            endpoint_guard=5 if bridge_notches else 0,
            drop_short_folds=bridge_notches,
            refine_err=(1. if outer_offset>0 else .25) if align_outer_ink or outer_offset>0 else None,
            forced_folds=forced,
        ))
    for child,c in enumerate(curves):
        parent=hierarchy[0,child,3]
        if parent<0:continue
        x,y,w,h=cv2.boundingRect(c)
        minimum=max(16.,cv2.contourArea(curves[parent])*.0005)
        if cv2.contourArea(c)>=minimum and min(w,h)>=6:
            paths.append(contour_path(c,tolerance,mask=binary,max_out=max_out))
    paths=[p for p in paths if len(p)>=2]
    if outer_pad:
        paths=[[[value-outer_pad for value in node] for node in path] for path in paths]
    return paths


def snap_outlying_anchors(paths,mask,max_gap=2.,pad=48):
    """Snap anchors that sit more than max_gap px off the outer alpha edge.

    The target boundary is the bridged white-piece exterior only: hole walls and
    notches that ``mask_paths`` deliberately bridges are not snap targets.  A
    moved knot keeps its position on the boundary and all handles facing that
    span are zeroed, so the span becomes a zero-handle chord instead of keeping
    an old control point that bows away from the piece.  No knot is removed or
    inserted; simple shapes therefore keep their four-corner topology.
    """
    paths=[p for p in paths if p]
    if not paths:return paths,[]
    binary=np.ascontiguousarray(np.asarray(mask)>127,dtype=np.uint8)*255
    bridged=_bridge_small_edge_notches(binary)
    padded=cv2.copyMakeBorder(bridged,pad,pad,pad,pad,cv2.BORDER_CONSTANT,value=0)
    contours=cv2.findContours(padded,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE)[0]
    if not contours:return paths,[]
    band=np.zeros_like(padded)
    cv2.drawContours(band,contours,-1,255,1)
    dist,labels=cv2.distanceTransformWithLabels(
        255-band,cv2.DIST_L2,cv2.DIST_MASK_PRECISE,labelType=cv2.DIST_LABEL_PIXEL)
    ys,xs=np.nonzero(band)
    if not len(xs):return paths,[]
    height,width=dist.shape
    # True corners from the bridged alpha, in this crop's own coordinates.
    # Near a rasterised V tip the outline keeps 3-4px sibling knots that are
    # not real corners; keeping them makes the visible pen appear to jump
    # across the tip. Merge those zero-handle pairs, but never a true corner.
    top_contours=cv2.findContours(bridged,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE)[0]
    true_corners=[]
    if top_contours:
        largest=max(top_contours,key=cv2.contourArea).reshape(-1,2)
        true_corners=[p for _,p in _sharp_corners(largest)]
    result=[];snapped=[]
    for path in paths:
        nodes=[np.asarray(node,dtype=float).copy() for node in path]
        # mask_paths emits outer loops and holes in the same list. OpenCV keeps
        # outer loops clockwise (negative oriented area) and holes counter-
        # clockwise, so only outer loops may be snapped to the outer boundary.
        ring=np.asarray(nodes,dtype=np.float32)[:,:2].copy().reshape(-1,1,2)
        if cv2.contourArea(ring,oriented=True)>0:
            result.append([[round(float(v),5) for v in node] for node in nodes])
            continue
        moved=[False]*len(nodes)
        for index,node in enumerate(nodes):
            x=int(np.clip(round(float(node[0]))+pad,0,width-1))
            y=int(np.clip(round(float(node[1]))+pad,0,height-1))
            if float(dist[y,x])<=max_gap:continue
            label=int(labels[y,x])
            if label<=0 or label>len(xs):continue
            shift=np.array([xs[label-1]-x,ys[label-1]-y],dtype=float)
            node[:2]+=shift
            node[2:4]=node[:2]
            node[4:6]=node[:2]
            moved[index]=True
            snapped.append([float(v) for v in node])
        for index,was_moved in enumerate(moved):
            if not was_moved:continue
            previous=nodes[index-1]
            following=nodes[(index+1)%len(nodes)]
            previous[4:6]=previous[:2]
            following[2:4]=following[:2]
        # Consolidate raster-sibling knots around real corners. Only a short
        # zero-handle pair whose shared knot is not a true corner is removed;
        # the replacement chord must stay within the alpha boundary band.
        if len(nodes)>4 and true_corners:
            merged=[]
            index=0
            while index<len(nodes):
                current=nodes[index]
                following=nodes[(index+1)%len(nodes)]
                after=nodes[(index+2)%len(nodes)]
                gap=float(np.linalg.norm(following[:2]-current[:2]))
                is_corner=any(np.linalg.norm(following[:2]-p)<=2. for p in true_corners)
                flat=(np.linalg.norm(current[4:6]-current[:2])<=1e-6 and
                      np.linalg.norm(following[2:4]-following[:2])<=1e-6)
                turn=float(_unit(following[:2]-current[:2])@
                           _unit(after[:2]-following[:2]))
                can_merge=(gap<=8. and not is_corner and flat and turn>=.5 and
                           index<len(nodes)-2)
                if can_merge:
                    # After the merge the rendered span is current -> after,
                    # so the escape test must sample that chord, not the span
                    # through the knot that is being removed.
                    for t in np.linspace(0,1,12,endpoint=False):
                        point=current[:2]*(1.-t)+after[:2]*t
                        px=int(np.clip(round(point[0])+pad,0,width-1))
                        py=int(np.clip(round(point[1])+pad,0,height-1))
                        if float(dist[py,px])>max_gap:
                            can_merge=False
                            break
                if can_merge:
                    current[4:6]=current[:2]
                    after[2:4]=after[:2]
                    merged.append(current)
                    index+=2
                else:
                    merged.append(current)
                    index+=1
            nodes=merged
        result.append([[round(float(v),5) for v in node] for node in nodes])
    return result,snapped


def path_outward_error(mask,paths,padding=24):
    """Max distance (px) that stroked cubics sit outside the solid mask."""
    binary=np.ascontiguousarray(np.asarray(mask)>127,dtype=np.uint8)*255
    outside=cv2.distanceTransform(255-binary,cv2.DIST_L2,cv2.DIST_MASK_PRECISE)
    worst=0.
    for path in paths:
        if len(path)<2:continue
        for i,node in enumerate(path):
            nxt=path[(i+1)%len(path)]
            if len(node)<6 or len(nxt)<6:continue
            p0=np.array(node[:2],float);p1=np.array(node[4:6],float);p2=np.array(nxt[2:4],float);p3=np.array(nxt[:2],float)
            for t in np.linspace(0,1,20,endpoint=False):
                u=1-t;p=u*u*u*p0+3*u*u*t*p1+3*u*t*t*p2+t*t*t*p3
                worst=max(worst,_sample_outside(outside,p) if _sample_outside(outside,p)<1e8 else 8.)
    return worst


def path_boundary_error(mask,paths,padding=24):
    """Max bidirectional distance (px) between mask contours and stroked cubic paths."""
    binary=np.ascontiguousarray(np.asarray(mask)>127,dtype=np.uint8)*255
    target=np.zeros((binary.shape[0]+padding*2,binary.shape[1]+padding*2),np.uint8)
    curves,hierarchy=cv2.findContours(binary,cv2.RETR_CCOMP,cv2.CHAIN_APPROX_NONE)
    if hierarchy is None:return 0.
    for i,c in enumerate(curves):
        parent=hierarchy[0,i,3]
        if parent<0:
            if cv2.contourArea(c)>=64:cv2.drawContours(target,[c+padding],-1,255,1)
        elif cv2.contourArea(c)>=max(16.,cv2.contourArea(curves[parent])*.0005) and min(cv2.boundingRect(c)[2:])>=6:
            cv2.drawContours(target,[c+padding],-1,255,1)
    traced=np.zeros_like(target)
    for path in paths:
        if len(path)<2:continue
        samples=[]
        for i,node in enumerate(path):
            nxt=path[(i+1)%len(path)]
            if len(node)>=6 and len(nxt)>=6:
                p0=np.array(node[:2],float);p1=np.array(node[4:6],float);p2=np.array(nxt[2:4],float);p3=np.array(nxt[:2],float)
                for t in np.linspace(0,1,12,endpoint=False):
                    u=1-t;samples.append(u*u*u*p0+3*u*u*t*p1+3*u*t*t*p2+t*t*t*p3)
            else:
                samples.append(node[:2])
        pts=np.rint(samples).astype(np.int32)+padding
        if len(pts)>=2:cv2.polylines(traced,[pts],True,255,1)
    if not target.any() or not traced.any():return 0.
    dt=cv2.distanceTransform(255-target,cv2.DIST_L2,cv2.DIST_MASK_PRECISE)
    dr=cv2.distanceTransform(255-traced,cv2.DIST_L2,cv2.DIST_MASK_PRECISE)
    return float(max(dt[traced>0].max(),dr[target>0].max()))


def _seg_samples(a,b):
    """Samples of the DRAWN curve between two path nodes at ~1.5 samples per
    px of chord (denser than 1/px so a handled neighbour's arc cannot slip a
    1-2px deviation peak between samples): cubic bezier when the nodes carry
    handles, the straight chord otherwise (zero-handle 6-tuples degenerate to
    their node positions). Node layout follows the rest of the module:
    node[2:4] is the incoming handle and node[4:6] the outgoing one, so the
    control points are a[4:6] and b[2:4] (same order as the sampled-path
    helper above and psd_import)."""
    p0=np.asarray(a[:2],float)
    p3=np.asarray(b[:2],float)
    p1=np.asarray(a[4:6],float) if len(a)>=6 else p0
    p2=np.asarray(b[2:4],float) if len(b)>=6 else p3
    m=int(math.ceil(1.5*float(np.linalg.norm(p3-p0))))+1
    t=np.linspace(0.,1.,max(2,m))[:,None]
    u=1.-t
    return u*u*u*p0+3*u*u*t*p1+3*u*t*t*p2+t*t*t*p3


def _point_seg_dist(center,a,b):
    """Distance from ``center`` to the straight segment a-b."""
    v=b-a;l2=float(v@v)
    t=0. if l2<1e-12 else float(np.clip((np.asarray(center,float)-a)@v/l2,0.,1.))
    return float(np.linalg.norm(a+t*v-np.asarray(center,float)))


def _local_edge_max(seq,center,edge_dist,pad,radius=40.):
    """Max distance from the mask EDGE over the drawn-curve samples within
    ``radius`` px of ``center`` (an (x,y) point in the path frame).

    ``edge_dist`` is distance-to-boundary: inside depth for solid pixels,
    outside distance for non-solid pixels. (``cv2`` distance transforms are
    pixel-centre distances, so a sample on the boundary pixel pair reads
    about 1.0, not 0.) Outside-only distance is NOT enough — a chord that
    shears straight through the piece has every sample INSIDE the solid
    (reading 0) while it visibly cuts a corner; measured on the shipped 5XL
    sample (see reviews/2026-12-06-anchor-tangle/critic.json, A-01) the
    outside-only version deleted the U-bottom left corner knot that way.
    Chords that cannot come within ``radius`` of the centre are skipped:
    their samples are all outside the neighbourhood by construction, so the
    skip is exact."""
    center=np.asarray(center,float)
    m=len(seq)
    best=0.
    for i in range(m):
        a=np.asarray(seq[i][:2],float)
        b=np.asarray(seq[(i+1)%m][:2],float)
        if _point_seg_dist(center,a,b)>radius:continue
        pts=_seg_samples(seq[i],seq[(i+1)%m])
        pts=pts[np.linalg.norm(pts-center,axis=1)<=radius]
        if not len(pts):continue
        ix=np.clip(np.rint(pts[:,0]).astype(int)+pad,0,edge_dist.shape[1]-1)
        iy=np.clip(np.rint(pts[:,1]).astype(int)+pad,0,edge_dist.shape[0]-1)
        best=max(best,float(edge_dist[iy,ix].max()))
    return best


def _chord_edge_max(a,b,edge_dist,pad):
    """Max edge distance along one drawn segment. Local on purpose: the
    neighbourhood maximum above can be pinned by an unrelated chord in the
    ball (on the shipped 5XL front piece the bridged-notch chord holds the
    neighbourhood max at ~3.2px, which would mask a much worse shear; see
    reviews/2026-12-06-anchor-tangle/critic.json, A-01), so a deletion must
    also keep the REPLACEMENT chord's own deviation within +0.1px of the
    worst of the two chords it replaces. Because deleting a knot only changes
    those two chords into the replacement one, this check also implies the
    neighbourhood one — the remaining samples are bit-identical."""
    pts=_seg_samples(a,b)
    ix=np.clip(np.rint(pts[:,0]).astype(int)+pad,0,edge_dist.shape[1]-1)
    iy=np.clip(np.rint(pts[:,1]).astype(int)+pad,0,edge_dist.shape[0]-1)
    return float(edge_dist[iy,ix].max())


def _untangle_foldbacks(nodes,edge_dist,pad):
    """Generic fold-back knot cleanup (Stage C), iterated to a fixed point.

    Rule (all must hold): the knot's incoming and outgoing chords fold back
    on each other (chord angle >= 120 deg, the same metrology as
    scan_anchor_tangles.py), BOTH chords are short (<= 40px), the knot
    carries no handles (a handled anchor shapes arcs that reach outside the
    ±40px ball), and deleting it does not worsen (a) the neighbourhood
    maximum edge distance within 40px (+0.1px tolerance) or (b) the
    replacement chord's own edge distance against the two chords it
    replaces (+0.1px). (b) exists because (a) alone can be pinned by an
    unrelated chord in the ball. Nothing here names a coordinate or an
    index: Stage A/B can emit a raster-chasing 2-7px zig-zag of knots on the
    boundary (they only guard against <1.5px duplicates), and this pass
    removes exactly that pattern wherever it appears.

    All fold-backs found in a round are deleted together. Deleting them one
    at a time creates intermediate paths where a genuine corner knot reads
    as a fold-back of two short chords and is removed (measured on the
    shipped 5XL collar U-bottom: one-at-a-time leaves 4 knots at that corner
    where the batch leaves 3; see reviews/2026-12-06-anchor-tangle/
    critic.json, A-02). Adjacent candidates are deferred because deleting a
    neighbour changes their chords; the geometry is re-tested, never
    assumed. The batch result is re-checked against the pre-round path (a
    per-candidate guard only certifies its own deletion); if the batch
    fails, only one candidate is committed and the round restarts, and if
    that fails too the cleanup stops.
    """
    guard=4*len(nodes)+16
    while guard>0:
        guard-=1
        n=len(nodes)
        # A closed path needs three nodes; below that the loop is degenerate
        # and %-based neighbours alias onto each other (a 3-node sliver would
        # otherwise be nibbled down to 1 node, silently emitting a zero-area
        # sub-path downstream).
        if n<=3:break
        cand=[]
        for k in range(n):
            node=nodes[k]
            if len(node)>=6 and (
                    float(np.hypot(node[2]-node[0],node[3]-node[1]))>=1e-6 or
                    float(np.hypot(node[4]-node[0],node[5]-node[1]))>=1e-6):
                continue                     # handled anchor: skip
            p0=np.asarray(nodes[(k-1)%n][:2],float)
            p1=np.asarray(node[:2],float)
            p2=np.asarray(nodes[(k+1)%n][:2],float)
            v1=p1-p0;v2=p2-p1
            l1=float(np.linalg.norm(v1));l2=float(np.linalg.norm(v2))
            if l1<1e-6 or l2<1e-6 or l1>40. or l2>40.:continue
            cosv=float(np.clip((v1@v2)/(l1*l2),-1.,1.))
            if float(np.degrees(np.arccos(cosv)))<120.:continue
            trial=nodes[:k]+nodes[k+1:]
            if _local_edge_max(trial,p1,edge_dist,pad)>\
                    _local_edge_max(nodes,p1,edge_dist,pad)+0.1:continue
            _old=max(_chord_edge_max(nodes[(k-1)%n],node,edge_dist,pad),
                     _chord_edge_max(node,nodes[(k+1)%n],edge_dist,pad))
            if _chord_edge_max(nodes[(k-1)%n],nodes[(k+1)%n],
                               edge_dist,pad)>_old+0.1:continue
            cand.append(k)
        if not cand:break
        pick=[];last=-2
        for k in cand:
            if k==last+1:continue
            pick.append(k);last=k
        # the closed loop makes 0 and n-1 adjacent as well
        if len(pick)>1 and pick[0]==0 and pick[-1]==n-1:pick.pop()
        _drop=set(pick)
        trial=[nd for i,nd in enumerate(nodes) if i not in _drop]
        if not all(
                _local_edge_max(trial,np.asarray(nodes[k][:2],float),
                                edge_dist,pad)
                <=_local_edge_max(nodes,np.asarray(nodes[k][:2],float),
                                  edge_dist,pad)+0.1 for k in pick):
            k0=pick[0]
            trial=[nd for i,nd in enumerate(nodes) if i!=k0]
            if _local_edge_max(trial,np.asarray(nodes[k0][:2],float),
                               edge_dist,pad)>\
                    _local_edge_max(nodes,np.asarray(nodes[k0][:2],float),
                                    edge_dist,pad)+0.1:break
        nodes=trial
    return nodes


def _untangle_paths(paths,edge_dist,pad):
    """Apply ``_untangle_foldbacks`` to every outer loop (holes, which the
    pen must not re-shape, are returned unchanged)."""
    out=[]
    for path in paths:
        nodes=[list(map(float,n)) for n in path]
        if (len(nodes)>=3 and cv2.contourArea(
                np.asarray(nodes,dtype=np.float32)[:,:2].copy().reshape(-1,1,2),
                oriented=True)<=0):
            nodes=_untangle_foldbacks(nodes,edge_dist,pad)
        out.append([[round(float(v),5) for v in n] for n in nodes])
    return out


def reinforce_corner_anchors(paths,white,corner_radius=28.,min_peak=1.5,max_peak=8.,
                             max_inserts=24,max_outward=1.,rounds=5,pad=8):
    """Reinforce corner-cut chords with white-alpha boundary knots.

    Stage A inserts a knot at the far end of each corner pocket where the white
    piece is exposed outside the pen. Stage B then inserts relay knots on short
    chords that bow outside the white piece, so a corner fix never leaves the
    pen further out than it started. Both stages only touch a neighbourhood of
    real corners; pockets deeper than ``max_peak`` are deliberate bridges over
    notches/ink caps and are left alone. A candidate is accepted only when the
    pocket actually shrinks (net-improvement check).

    Stage C (``_untangle_foldbacks``) then deletes fold-back knots: short
    chords (<= 40px) that reverse direction (>= 120 deg) without improving the
    outline's distance to the mask edge.

    ``white`` must be a boolean mask or a 0-255 alpha array in the same pixel
    frame as ``paths``. Boolean masks are used as-is; 0-255 alpha is thresholded
    at >127 so this agrees with ``mask_paths`` / ``snap_outlying_anchors``. The
    production caller passes the ``alpha>127`` boolean slice. Run this after
    ``_prune_redundant_anchors``; pruning first would delete the new knots.
    ``max_inserts`` is per path. Boundary targets come from a distance-transform
    label refined in a small window, with ~1.5px geometric tolerance.
    """
    def unchanged(p):
        return [[round(float(v),5) for v in n] for n in p]

    if not paths:return []
    raw=np.asarray(white)
    # Boolean masks (the production alpha>127 slice) are used as-is; a 0-255
    # alpha is thresholded at >127 to match mask_paths / snap_outlying_anchors.
    solid=raw if raw.dtype==np.bool_ else raw>127
    binary=np.ascontiguousarray(solid,np.uint8)*255
    if not np.any(binary):return [unchanged(p) for p in paths]
    pb=np.pad(binary,pad)
    ext=cv2.findContours(pb,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE)[0]
    if not ext:return [unchanged(p) for p in paths]
    ring=max(ext,key=cv2.contourArea).reshape(-1,2)
    corners=[np.asarray(p,float) for _,p in _sharp_corners(ring)]
    band=np.zeros_like(pb)
    cv2.drawContours(band,ext,-1,255,1)
    _,labels=cv2.distanceTransformWithLabels(
        255-band,cv2.DIST_L2,cv2.DIST_MASK_PRECISE,labelType=cv2.DIST_LABEL_PIXEL)
    eys,exs=np.nonzero(band)
    if not len(exs):return [unchanged(p) for p in paths]
    outside=cv2.distanceTransform(255-pb,cv2.DIST_L2,cv2.DIST_MASK_PRECISE)
    # Distance to the mask EDGE (pixel-centre distance, ~1.0 on the boundary
    # pixel pair): inside depth for solid pixels, outside distance for
    # non-solid pixels. Stage C's deletion guard reads this, so cutting a
    # chord through the piece counts as a deviation instead of reading 0
    # (see _local_edge_max). Built on first use: pieces that never reach
    # Stage C (no corners, no fold-back candidates) do not pay for it.
    _edge_cache=[None]

    def edge_map():
        if _edge_cache[0] is None:
            _edge_cache[0]=np.where(
                pb>0,
                cv2.distanceTransform(pb,cv2.DIST_L2,cv2.DIST_MASK_PRECISE),
                outside)
        return _edge_cache[0]

    def peak_out(a,b,point=False):
        best=(-1.,a.copy())
        for t in np.linspace(0.,1.,13):
            q=a+(b-a)*t
            d=_sample_outside(outside,q)
            if d>best[0]:best=(float(d),q)
        return best if point else best[0]

    def boundary_target(x,y):
        ix=int(np.clip(round(float(x)),0,pb.shape[1]-1))
        iy=int(np.clip(round(float(y)),0,pb.shape[0]-1))
        lab=int(labels[iy,ix])
        if not (0<lab<=len(exs)):return None
        bx,by=int(exs[lab-1]),int(eys[lab-1])
        # DIST_LABEL_PIXEL is DT-nearest, not always Euclidean-nearest.
        x0,y0=max(0,bx-3),max(0,by-3)
        wy,wx=np.nonzero(band[y0:by+4,x0:bx+4])
        if len(wx):
            px=wx+x0;py=wy+y0
            k=int(np.argmin((px-float(x))**2+(py-float(y))**2))
            return np.array([float(px[k]),float(py[k])],float)
        return np.array([float(bx),float(by)],float)

    def fill_of(nodes):
        fill=np.zeros_like(pb)
        pts=np.rint(np.asarray(nodes,float)[:,:2]+pad).astype(np.int32).reshape(-1,1,2)
        cv2.fillPoly(fill,[pts],255)
        return fill

    def zero_knot(xy):
        return [float(xy[0]),float(xy[1])]*3

    # ---- chord-cut corner candidates (2026-12-06 real-corner verdict) ----
    # The 60° _sharp_corners rule misses genuine boundary turns such as where
    # the armhole curve meets the straight side seam, so the pen shears
    # straight from the anchor above the corner to the one below it and the
    # corner never gets a knot. Detect them independently of _sharp_corners:
    # a corner-cutting chord dives INTO the solid (depth = distance to the
    # nearest solid edge, from dist_in). A depth in (min_peak, max_peak] marks
    # a real corner; project the deepest point back onto the boundary as a
    # corner candidate. Deeper dives are deliberate notch bridges, and a chord
    # spanning a 15-20px notch runs OUTSIDE the solid (depth 0 there), so the
    # notches the user wants the pen to keep crossing are excluded for free.
    # Stage A/B below are reused unchanged.
    if paths:
        dist_in=cv2.distanceTransform(pb,cv2.DIST_L2,cv2.DIST_MASK_PRECISE)
        for _p in paths:
            _arr=np.asarray([n[:2] for n in _p],float)+pad
            _n=len(_arr)
            if _n<3:continue
            for _k in range(_n):
                _a=_arr[_k];_b=_arr[(_k+1)%_n]
                _best=(-1.,None)
                for _t in np.linspace(0.,1.,41):
                    _q=_a+(_b-_a)*_t
                    _ix=int(round(_q[0]));_iy=int(round(_q[1]))
                    if not(0<=_iy<pb.shape[0] and 0<=_ix<pb.shape[1]):continue
                    _d=float(dist_in[_iy,_ix])
                    if _d>_best[0]:_best=(_d,_q)
                _peak,_q=_best
                if _q is None or not(min_peak<_peak<=max_peak):continue
                _m=boundary_target(_q[0],_q[1])
                if _m is not None:corners.append(_m)
        # dedupe candidates closer than 3px (one corner, several chords)
        _uniq=[]
        for _c in corners:
            if all(float(np.linalg.norm(_c-_u))>=3. for _u in _uniq):
                _uniq.append(_c)
        corners=_uniq
    if not corners:
        # No corner candidate: Stages A/B have nothing to do, but fold-back
        # knots are a path-quality defect independent of corner detection,
        # so Stage C still runs for every outer loop.
        return _untangle_paths(paths,edge_map(),pad)

    def convex_corner(c,arm=25):
        """Test whether the chord across the two 25px arms enters solid.

        A genuine concave corner and a notch mouth both return False when
        the chord midpoint is outside the solid. Stage A/B keep both kinds
        of corner candidates in the mask so they can reinforce concave
        corners. Stage A0 uses the actual bridged fill to guard snap targets.
        """
        _ring_np=np.asarray(ring,float)
        _idx=int(np.argmin(np.linalg.norm(_ring_np-np.asarray(c,float),axis=1)))
        _n=len(_ring_np)
        _lo=_ring_np[(_idx-arm)%_n];_hi=_ring_np[(_idx+arm)%_n]
        _mid=(_lo+_hi)*0.5
        _ix=int(round(_mid[0]));_iy=int(round(_mid[1]))
        if not(0<=_iy<pb.shape[0] and 0<=_ix<pb.shape[1]):return False
        return bool(pb[_iy,_ix]>0)

    corners_snap=[c for c in corners if convex_corner(c)]

    def path_samples_of(nodes,pad,step=41):
        _a=np.asarray([n[:2] for n in nodes],float)+pad
        _m=len(_a)
        _out=[]
        for _i in range(_m):
            _p0=_a[_i];_p1=_a[(_i+1)%_m]
            for _t in np.linspace(0.,1.,step,endpoint=False):
                _out.append(_p0+(_p1-_p0)*_t)
        return np.asarray(_out) if _out else np.zeros((0,2))

    corner_mask=np.zeros_like(pb)
    for c in corners:
        cv2.circle(corner_mask,(int(round(float(c[0]))),int(round(float(c[1])))),
                   int(corner_radius),255,-1)

    # A mouth can also pass convex_corner if its arm chord falls on solid.
    # Measure distance to the actual small gaps once, in the padded frame
    # used by Stage A0 snap targets.
    _fill=(_bridge_small_edge_notches(binary)>127)&~solid
    _dist_fill=cv2.distanceTransform(
        (~np.pad(_fill,pad,mode='constant')).astype(np.uint8),
        cv2.DIST_L2,cv2.DIST_MASK_PRECISE) if _fill.any() else None

    def near_notch_mouth(point):
        if _dist_fill is None:return False
        x,y=np.rint(point).astype(int)
        return (0<=y<_dist_fill.shape[0] and 0<=x<_dist_fill.shape[1]
                and float(_dist_fill[y,x])<=10.)

    result=[]
    for path in paths:
        nodes=[list(map(float,n)) for n in path]
        # OpenCV keeps outer loops clockwise (negative oriented area) and holes
        # counter-clockwise. Only an outer loop may be reinforced.
        if len(nodes)<3 or cv2.contourArea(
                np.asarray(nodes,dtype=np.float32)[:,:2].copy().reshape(-1,1,2),oriented=True)>0:
            result.append(unchanged(nodes))
            continue
        inserted=0
        # Distance-to-mask map for the snap geometric guard (see below).
        _dist_out=cv2.distanceTransform(
            (~np.pad(solid,pad,mode='constant')).astype(np.uint8),
            cv2.DIST_L2,cv2.DIST_MASK_PRECISE)
        # Stage A0: snap a zero-handle anchor that sits within 2.5px of a
        # corner onto the corner itself. Some real corners (e.g. the fly
        # plackets) already have the pen passing within ~1px — the boundary
        # turn is tiny, so Stage A finds no exposed pocket — but the knot
        # still sits 2px away from the turn. Relocating that knot puts the
        # corner on the path WITH a knot without inserting anything. Never
        # move handled anchors (they shape the curve), never move onto an
        # occupied point, and cap the number of snaps.
        _snapped=0
        for c in corners_snap:
            if _snapped>=8 or inserted>=max_inserts:break
            tgt=np.asarray(c,float)-pad
            n=len(nodes)
            best=None
            for j,node in enumerate(nodes):
                if len(node)>=6 and (
                        float(np.hypot(node[2]-node[0],node[3]-node[1]))>=1e-6 or
                        float(np.hypot(node[4]-node[0],node[5]-node[1]))>=1e-6):
                    continue                     # handled anchor: skip
                d=float(np.linalg.norm(np.asarray(node[:2],float)-tgt))
                if best is None or d<best[0]:best=(d,j)
            # Snap window (1.5, 2.5]px: below 1.5px the corner already counts
            # as anchored (this module's own acceptance threshold), so the
            # snap buys nothing — and it costs: a knot moved onto the
            # boundary MERGES its pocket with the neighbouring corner pocket
            # (Stage A keeps only the deepest point per connected component),
            # which silently drops the neighbouring corner fix (measured:
            # 4XL 后片1-16 lost its (3110,388) knot when a 1.41px snap fired
            # at (3144,390)). Above 2.5px the snap would move the outline too
            # far from where the pen was drawn.
            if best is None or not (1.5<best[0]<=2.5):continue
            _d0,_j=best
            # notch-mouth guard: never snap a knot onto a bridged gap mouth
            # (<=10px from the gap fill) — the pen must stay straight across
            # the gap, the corner there needs no knot (c4 ruling 2/3).
            if near_notch_mouth(c):continue
            # the pen must already trace the corner closely, otherwise this
            # is a shape problem for Stage A/B, not a missing knot
            _near=1e9
            _arr=np.asarray([nd[:2] for nd in nodes],float)+pad
            for _k in range(n):
                _a=_arr[_k];_b=_arr[(_k+1)%_n]
                _v=_b-_a;_l2=float(_v@_v)
                _t=float(np.clip(((c-_a)@_v/_l2),0.,1.)) if _l2>1e-9 else 0.
                _near=min(_near,float(np.linalg.norm(_a+_t*_v-c)))
            if _near>1.5:continue
            # Geometric snap guard (2026-12-06 verdict task 1b): a snap moves
            # the knot onto the corner by construction, so "outline must not
            # move" is self-contradictory. The invariant that actually
            # matters is: the drawn outline must keep hugging the white
            # mask. Accept the snap only when, afterwards, the drawn path
            # stays within 1.5px of the solid mask.
            #
            # Guard SCOPE (2026-12-06 P0): only the two chords adjacent to
            # the snapped knot. Justification, not a heuristic radius: nodes
            # carry zero handles here (handled anchors are skipped above), so
            # the pen is a polyline and moving knot j changes exactly segment
            # (j-1,j) and segment (j,j+1); every other sample is bit-identical.
            # A whole-path maximum is wrong: a single bridged notch chord
            # elsewhere on the piece sits 2.0-4.5px off the mask by design
            # (measured: front piece 3.162, right sleeve 3.606, left sleeve
            # 4.472), which used to veto EVERY snap on those pieces. The
            # effective radius is therefore the arc length of those two
            # chords (typically 30-120px) around the knot.
            #
            # 1.5px is the measured baseline: the placket chords already sit
            # 1.414px off the mask edge (raster tooth + chord quantisation
            # and the 1px mask diagonal), while the rejected right-hood
            # mis-snap candidate has its adjacent chord 2.00px off the mask
            # there — a shape problem that belongs to Stage A insertion, not
            # to snapping (diag_snap_guard_narrow.py re-measures both).
            _trial=[nd for nd in nodes]
            _trial[_j]=zero_knot(tgt)
            _m=len(_trial)
            _w=0.
            for _k in ((_j-1)%_m,_j):
                _a=np.asarray(_trial[_k][:2],float)+pad
                _b=np.asarray(_trial[(_k+1)%_m][:2],float)+pad
                for _t in np.linspace(0.,1.,13):
                    _q=_a+(_b-_a)*_t
                    _ix=int(round(_q[0]));_iy=int(round(_q[1]))
                    if not(0<=_iy<_dist_out.shape[0] and
                           0<=_ix<_dist_out.shape[1]):
                        _w=9e9;break
                    _w=max(_w,float(_dist_out[_iy,_ix]))
                if _w>1.5:break
            if _w>1.5:continue
            nodes[_j]=zero_knot(tgt)
            _snapped+=1
            inserted+=1
        # Stage A: corner pockets where the white piece is outside the pen.
        for _ in range(rounds):
            if inserted>=max_inserts:break
            fill=fill_of(nodes)
            exposed=np.asarray((pb>0)&(fill==0)&(corner_mask>0),np.uint8)
            if not exposed.any():break
            dt=cv2.distanceTransform(255-fill,cv2.DIST_L2,cv2.DIST_MASK_PRECISE)
            count,lab,stats,_=cv2.connectedComponentsWithStats(exposed,8)
            candidates=[]
            for i in range(1,count):
                if int(stats[i,cv2.CC_STAT_AREA])<3:continue
                comp=lab==i
                peak=float(dt[comp].max())
                if not (min_peak<peak<=max_peak):continue
                index=int(np.argmax(np.where(comp,dt,-1.)))
                py,px=np.unravel_index(index,dt.shape)
                target=boundary_target(px,py)
                if target is None:continue
                candidates.append((peak,target,comp))
            if not candidates:break
            candidates.sort(key=lambda item:-item[0])
            pending=[]
            seen=set()
            for peak,target,comp in candidates:
                n=len(nodes)
                best=None
                for k in range(n):
                    a=np.asarray(nodes[k][:2],float)+pad
                    b=np.asarray(nodes[(k+1)%n][:2],float)+pad
                    v=b-a;l2=float(v@v)
                    t=float(np.clip((target-a)@v/l2,0.,1.)) if l2>1e-9 else 0.
                    q=a+t*v
                    d=float(np.linalg.norm(target-q))
                    if best is None or d<best[0]:best=(d,k,t,a,b)
                if best is None or best[0]>peak+2.5:continue
                d,k,t,a,b=best
                # Several corners may share one long chord: dedupe by position
                # on the chord, not by the chord index.
                key=(k,round(t,2))
                if key in seen:continue
                if min(float(np.linalg.norm(target-a)),float(np.linalg.norm(target-b)))<=2.5:continue
                # Stage B below pulls any resulting outward bow back inside
                # max_outward; accept the corner knot on net inward improvement.
                xy=target-pad
                # Near-duplicate guard, 1.5px (same threshold as the "corner
                # is anchored" acceptance rule): a knot placed closer than
                # 1.5px to an existing knot adds no geometry, it only adds a
                # node (measured: 4XL 后片1-5 got a 1.14px duplicate knot).
                if any(float(np.linalg.norm(np.asarray(node[:2],float)-xy))<1.5 for node in nodes):continue
                # Net improvement: inserting this knot must shrink the pocket.
                trial=nodes[:k+1]+[zero_knot(xy)]+nodes[k+1:]
                trial_dt=cv2.distanceTransform(255-fill_of(trial),cv2.DIST_L2,cv2.DIST_MASK_PRECISE)
                if float(trial_dt[comp].max())>=peak-0.1:continue
                pending.append((k,t,xy))
                seen.add(key)
                if len(pending)>=max_inserts-inserted:break
            if not pending:break
            for k,t,xy in sorted(pending,key=lambda item:(item[0],item[1]),reverse=True):
                nodes.insert(k+1,zero_knot(xy))
            inserted+=len(pending)
        # Stage B: pull short outward bows back onto the alpha boundary.
        for _ in range(rounds):
            if inserted>=max_inserts:break
            relays=[]
            n=len(nodes)
            for k in range(n):
                a=np.asarray(nodes[k][:2],float)+pad
                b=np.asarray(nodes[(k+1)%n][:2],float)+pad
                v=b-a;length=float(np.linalg.norm(v))
                if length>80. or length<=2.5:continue
                peak,q=peak_out(a,b,point=True)
                if not (max_outward<peak<=max_peak):continue
                iy=int(np.clip(round(float(q[1])),0,pb.shape[0]-1))
                ix=int(np.clip(round(float(q[0])),0,pb.shape[1]-1))
                if corner_mask[iy,ix]==0:continue
                m=boundary_target(q[0],q[1])
                if m is None:continue
                if min(float(np.linalg.norm(m-a)),float(np.linalg.norm(m-b)))<=2.5:continue
                if any(float(np.linalg.norm(np.asarray(node[:2],float)-(m-pad)))<1.5 for node in nodes):continue
                if max(peak_out(a,m),peak_out(m,b))>=peak-0.1:continue
                t=float(np.clip((m-a)@v/(length*length),0.,1.))
                relays.append((k,t,m-pad))
                if len(relays)>=4:break
            if not relays:break
            for k,t,xy in sorted(relays,key=lambda item:(item[0],item[1]),reverse=True):
                nodes.insert(k+1,zero_knot(xy))
            inserted+=len(relays)
        # Stage C: untangle fold-back knots (2026-12-06 front-piece collar
        # U-bottom left corner). Generic geometric rule in
        # _untangle_foldbacks — no coordinate or index is special-cased.
        nodes=_untangle_foldbacks(nodes,edge_map(),pad)
        result.append(unchanged(nodes))
    return result


def _chord_pixels(a, b):
    """Cover every nearest-pixel cell, including both sides of exact half ties."""
    cuts = [np.array([0., 1.])]
    for lo, hi in zip(a, b):
        if lo != hi:
            lines = np.arange(np.floor(min(lo, hi)) + .5, max(lo, hi))
            t = (lines - lo) / (hi - lo)
            cuts.append(t[(t > 0) & (t < 1)])
    cuts = np.sort(np.concatenate(cuts))
    t = np.r_[cuts, (cuts[1:] + cuts[:-1]) / 2]
    points = a + t[:, None] * (b - a)
    # Cropping can change round-to-even tie breaking at a grid corner.
    return np.floor(points[:, None] + .5 + np.array(
        [[-1,-1], [-1,1], [1,-1], [1,1]]) * 1e-8).astype(int).reshape(-1, 2)


def simplify_diagonal_stairs(paths, white):
    """Simplify oscillating straight runs in a single merged island, in source pixels."""
    if len(paths) != 1 or len(paths[0]) < 8:
        return paths
    nodes = np.asarray(paths[0], float)
    p = nodes[:, :2]
    if not np.isfinite(nodes).all() or not np.array_equal(nodes[:, 2:], np.tile(p, (1, 2))):
        return paths  # No shortcuts across curved segments or other loops.
    if (p < 0).any() or (p > np.asarray(white.shape[::-1]) - 1).any():
        return paths
    n = len(p)
    edges = np.roll(p, -1, axis=0) - p
    lengths = np.linalg.norm(edges, axis=1)
    if lengths.min() < 1e-6:
        return paths
    unit = edges / lengths[:, None]
    turns = (np.roll(unit, 1, axis=0) * unit).sum(axis=1)
    prev = np.roll(lengths, 1)
    protected = (turns < .5) & (prev >= 3) & (lengths >= 3)
    # A short raster tooth can look like a vertex. Verify its longer tangents.
    for i in np.flatnonzero(protected & (prev < 4) & (lengths < 4)):
        points = []
        for sign in (-1, 1):
            seq = p[(i + sign * np.arange(n+1)) % n]
            dist = np.r_[0., np.linalg.norm(np.diff(seq, axis=0), axis=1).cumsum()]
            points.append(np.array([np.interp(16., dist, col) for col in seq.T]))
        a, b = p[i] - points[0], points[1] - p[i]
        norm = np.linalg.norm(a) * np.linalg.norm(b)
        if norm > 0 and a @ b >= .95 * norm:
            protected[i] = False

    candidates = []
    for count in range(3, min(32, n-5)+1):
        idx = (np.arange(n)[:, None] + np.arange(count+1)) % n
        delta = p[idx] - p[:, None]
        chord = delta[:, -1]
        size = np.linalg.norm(chord, axis=1)
        ok = (size >= 30) & (np.abs(chord).min(axis=1) >= .25 * size)
        ok &= ~protected[idx[:, 1:-1]].any(axis=1)
        for i in np.flatnonzero(ok):
            u = chord[i] / size[i]
            normal = np.array([-u[1], u[0]])
            h = delta[i] @ normal
            if np.abs(h).max() > 2.5 or np.any(np.diff(delta[i] @ u) <= 0):
                continue
            dh = np.diff(h)
            signs = np.sign(dh[np.abs(dh) > 1e-7])
            variation = np.abs(dh).sum()
            if variation >= 3 and np.count_nonzero(np.diff(signs)) >= 2:
                candidates.append((variation, i, count, normal))
    if not candidates:
        return paths
    solid = np.asarray(white, bool)
    outside = cv2.distanceTransform((~solid).astype(np.uint8), cv2.DIST_L2, cv2.DIST_MASK_PRECISE)

    follows_boundary, touches = _diagonal_guards(solid, outside)
    removed = np.zeros(n, bool)
    used = np.zeros(n, bool)
    for _, i, count, normal in sorted(candidates, key=lambda x: -x[0]):
        ring = (i + np.arange(n)) % n
        if used[ring[:count]].any() or n - removed.sum() - count + 1 < 6:
            continue
        run = p[ring[:count+1]]
        if not follows_boundary(run, normal):
            continue
        rest = ring[count+1:]
        if any(touches(run[0], run[-1], p[r]) for r in (rest, rest[~removed[rest]])):
            continue
        used[ring[:count]] = True
        removed[ring[1:count]] = True
    return [nodes[~removed].tolist()] if removed.any() else paths


def _diagonal_guards(solid, outside):
    def samples(a, b, density=2):
        return np.linspace(a, b, int(np.ceil(density*np.linalg.norm(b-a)))+1)

    def follows_boundary(run, normal, mid=None):
        a,b = run[0],run[-1]
        if mid is None:
            chord = samples(a, b)
            strip = chord[:, None] + np.linspace(-3, 3, 13)[:, None] * normal
            spans = [(a, b, run)]
        else:
            # Keep the entire joint in the white-boundary and trend checks.
            # Split the pre-existing line at the same projected position.
            d = b-a
            t = (run-mid) @ d
            k = np.argmax(t >= 0)
            c = run[k-1] + (run[k]-run[k-1]) * (-t[k-1]/(t[k]-t[k-1]))
            spans = [(a, mid, np.vstack([run[:k], c])), (mid, b, np.vstack([c, run[k:]]))]
            strips = []
            for x,y,_ in spans:
                v = y-x
                side = np.array([-v[1],v[0]]) / np.linalg.norm(v)
                strips.append(samples(x,y)[:,None] + np.linspace(-3,3,13)[:,None]*side)
            strip = np.vstack(strips)
        strip = strip[6:-6]
        xy = np.rint(strip).astype(int)
        if (xy < 0).any() or (xy >= solid.shape[::-1]).any():
            return False
        white_strip = solid[xy[..., 1], xy[..., 0]]
        if not (white_strip[:, 0].all() and not white_strip[:, -1].any() or
                white_strip[:, -1].all() and not white_strip[:, 0].any()):
            return False
        # Compare averaged edge offsets with their endpoint trend to retain shallow arcs.
        # A sustained offset from the chord can also cut into a gently bending edge.
        offsets = (white_strip.sum(axis=1) - white_strip.shape[1] / 2) * .5
        # On long chords a local ledge can disappear in a whole-block mean.
        # Limit the mean offset over every 30 source pixels (60 half-pixel samples).
        if len(offsets) >= 60:
            total = np.r_[0., offsets.cumsum()]
            if np.max(np.abs(total[60:] - total[:-60])) / 60 > 1:
                return False
        means = np.array([block.mean() for block in np.array_split(offsets, 10)])
        if (np.max(np.abs(means)) > 1 or
                np.max(np.abs(means - np.linspace(means[0], means[-1], 10))) > 1):
            return False
        for start,end,original in spans:
            x, y = _chord_pixels(start,end).T
            if (x < 0).any() or (y < 0).any() or x.max() >= solid.shape[1] or y.max() >= solid.shape[0]:
                return False
            escape = outside[y, x].max()
            if escape > 2:
                return False
            if escape > .35:
                old = np.vstack([samples(a, b, 4) for a, b in zip(original, original[1:])])
                x, y = np.rint(old).astype(int).T
                if escape > outside[y, x].max() + .35:
                    return False
        return True

    def touches(a, b, rest):
        # In chord coordinates, reject even tangencies and collinear overlaps.
        v = b - a
        t = (rest - a) @ v / (v @ v)
        h = (rest - a) @ np.array([-v[1], v[0]])
        on = np.abs(h) < 1e-7
        if (on & (t >= 0) & (t <= 1)).any():
            return True
        if (on[:-1] & on[1:] & (np.minimum(t[:-1], t[1:]) < 0) &
                (np.maximum(t[:-1], t[1:]) > 1)).any():
            return True
        cross = h[:-1] * h[1:] < 0
        hit = t[:-1][cross] - h[:-1][cross] * np.diff(t)[cross] / np.diff(h)[cross]
        return ((hit >= 0) & (hit <= 1)).any()

    return follows_boundary, touches


def smooth_pixel_steps(paths, white, layer_edges=None, source_alpha=None):
    """Bridge alternating raster turns between two supported tangents, in source pixels."""
    if len(paths) != 1 or len(paths[0]) < 8:
        return paths
    nodes = np.asarray(paths[0], float)
    solid = np.asarray(white, bool)
    if nodes.ndim != 2 or nodes.shape[1] != 6 or solid.ndim != 2:
        return paths
    p = nodes[:, :2]
    if (not np.isfinite(nodes).all() or not np.array_equal(nodes[:, 2:], np.tile(p, (1, 2)))
            or (p < 0).any() or (p > np.asarray(solid.shape[::-1])-1).any()):
        return paths
    if layer_edges is not None:
        # Only beyond the actual raster layer is transparency known.
        pad = np.asarray(layer_edges, int)*4
        solid = np.pad(solid, pad)
        p = p + pad[::-1, 0]
    n = len(p)
    edges = np.roll(p, -1, axis=0) - p
    lengths = np.linalg.norm(edges, axis=1)
    if lengths.min() < 1e-6:
        return paths
    unit = edges / lengths[:, None]
    prev = np.roll(unit, 1, axis=0)
    turns = np.arctan2(prev[:, 0]*unit[:, 1] - prev[:, 1]*unit[:, 0], (prev*unit).sum(1))
    hot = (np.abs(turns) > np.deg2rad(9)) & (np.minimum(lengths, np.roll(lengths, 1)) <= 12)
    if not hot.any():
        return paths
    outside = cv2.distanceTransform((~solid).astype(np.uint8), cv2.DIST_L2, cv2.DIST_MASK_PRECISE)
    follows_boundary, touches = _diagonal_guards(solid, outside)

    def cuts(length, fine=False):
        return range(0, min(49, int(length-1.5)+1), 1 if fine else 2)

    def monotone_coverage(a, b):
        # A threshold island can look like a spike even though the integrated
        # opacity moves monotonically along the surrounding sloped edge.
        if source_alpha is None or source_alpha.shape != white.shape:
            return False
        if layer_edges is not None:
            a,b = a-pad[::-1,0], b-pad[::-1,0]
        raster = source_alpha
        if abs(b[0]-a[0]) > abs(b[1]-a[1]):
            raster = raster.T
            a,b = a[::-1],b[::-1]
        lo,hi = sorted(np.rint([a[1],b[1]]).astype(int))
        x = round((a[0]+b[0])/2)
        if lo < 8 or hi+8 >= len(raster) or x < 20 or x+20 >= raster.shape[1]:
            return False
        rows = raster[lo-8:hi+9,x-20:x+21]
        if not ((rows[:,0]==0).all() and (rows[:,-1]==255).all() or
                (rows[:,0]==255).all() and (rows[:,-1]==0).all()):
            return False
        local = rows[8:-8]
        if not ((local>0)&(local<255)).any():
            return False
        edge = rows.sum(axis=1)/255.
        t = np.arange(len(edge))
        sides = (t<8)|(t>=len(edge)-8)
        slope,intercept = np.polyfit(t[sides],edge[sides],1)
        return (abs(slope) > .25 and (np.diff(edge[8:-8])*slope >= 0).all()
                and np.max(abs(edge-intercept-slope*t))/np.hypot(1,slope) < 1)

    def unsupported_or_repeated(i, j, h):
        # A single excursion on the support line is protected unless the
        # raster itself repeats the short pulse and recovers on both sides.
        d = p[j]-p[i]
        length = np.linalg.norm(d)
        if length > 10 or length < 1:
            return False
        if monotone_coverage(p[i],p[j]):
            return True
        u = d/length
        normal = np.array([-u[1],u[0]])
        t = np.arange(-48, length+48, .5)
        profile = p[i] + t[:,None]*u
        xy = np.rint(profile[:,None] + np.arange(-4,4.1,.25)[:,None]*normal).astype(int)
        if (xy < 0).any() or (xy >= solid.shape[::-1]).any():
            return False
        strip = solid[xy[:,:,1],xy[:,:,0]]
        if not (strip[:,0].all() and not strip[:,-1].any() or
                strip[:,-1].all() and not strip[:,0].any()):
            return False
        side = 1 if strip[0,0] else -1
        offset = (strip.sum(1)-strip.shape[1]/2)*.25*side*np.sign(h[np.argmax(abs(h))])
        if np.max(abs(offset[(t>=0) & (t<=length)])) < .75:
            return True  # No corresponding peak in the raster.
        peaks = np.flatnonzero(offset >= 1.25)
        pulses = np.split(peaks, np.flatnonzero(np.diff(peaks)>1)+1)
        centers = [t[g].mean() for g in pulses if 2 <= len(g) <= 7 and g[0] > 1
                   and g[-1]+2 < len(t) and min(offset[g[0]-2:g[0]]) < 1
                   and min(offset[g[-1]+1:g[-1]+3]) < 1]
        return any(0 <= c <= length for c in centers) and any(c < 0 or c > length for c in centers)

    # Classify both walls before looking for bridges. A nearby sloping edge
    # can disguise the return from a notch, so also look past it along the arc.
    def support(k, sign):
        order = p[(k+sign*np.arange(n))%n]-p[k]
        arc = np.r_[0.,np.linalg.norm(np.diff(order,axis=0),axis=1).cumsum()]
        v = sign*np.array([np.interp(24,arc,col) for col in order.T])
        return v/max(np.linalg.norm(v),1e-8)

    preserve = np.zeros(n, bool)
    for i in np.flatnonzero(hot):
        for count in range(2,min(n-2,24)):
            idx = (i+np.arange(count+1))%n
            if lengths[idx[:-1]].sum() > 30:
                break
            j = idx[-1]
            if not hot[j] or turns[i]*turns[j] <= 0:
                continue
            v = p[j]-p[i]
            v /= max(np.linalg.norm(v),1e-8)
            h = (p[idx]-p[i]) @ np.array([-v[1],v[0]])
            slopes = np.diff(h)
            if (np.max(abs(h)) < 1 or
                    np.count_nonzero(np.diff(np.sign(slopes[abs(slopes)>1e-6]))) != 1):
                continue
            aligned = min(unit[i-1]@v,unit[j]@v)
            walls = min(abs(h[1])/lengths[i],abs(h[-2])/lengths[j-1])
            if walls < .25 or aligned < .98:
                continue
            if aligned < .997 and min(support(i,-1)@v,support(j,1)@v) < .997:
                continue
            if not unsupported_or_repeated(i,j,h):
                preserve[idx] = True

    # Work in the original cyclic ordering. Adjacent repairs may use disjoint
    # parts of the same long edge, but never borrow each other's error budget.
    candidates = []
    for i in range(n):
        # A short flank next to a true tip stays fixed, including both ends.
        fixed_left = 2 <= lengths[i-1] < 4 and abs(turns[i-1]) > np.deg2rad(120)
        if lengths[i-1] < 4 and not fixed_left:
            continue
        for count in range(1, min(n-3, 24)):
            j = (i+count) % n
            idx = (i+np.arange(count+1)) % n
            if lengths[idx[:-1]].sum() > 80:
                break
            fixed_right = 2 <= lengths[j] < 4 and abs(turns[(j+1)%n]) > np.deg2rad(120)
            if (lengths[j] < 4 and not fixed_right) or (fixed_left and fixed_right):
                continue
            if not (fixed_left or fixed_right) and unit[i-1] @ unit[j] < .94:
                continue
            noise = turns[idx][hot[idx]]
            if len(noise) < 2 or noise.min() >= 0 or noise.max() <= 0:
                continue
            if (fixed_left or fixed_right) and len(noise)<4:
                continue
            # A local reversal of the contour is not a raster stair.
            if preserve[idx].any() or np.any(np.abs(turns[idx]) > np.deg2rad(130)):
                continue
            for left in [0] if fixed_left else cuts(lengths[i-1], fixed_right):
                a = p[i]-left*unit[i-1]
                for right in [0] if fixed_right else cuts(lengths[j], fixed_left):
                    b = p[j]+right*unit[j]
                    length = np.linalg.norm(b-a)
                    if length < 12:
                        continue
                    u = (b-a)/length
                    if ((fixed_left and u@unit[i-1] < np.cos(turns[i])) or
                            (fixed_right and u@unit[j] < np.cos(turns[j]))):
                        continue
                    join = min(1 if fixed_left else u @ unit[i-1], 1 if fixed_right else u @ unit[j])
                    if join < .97:
                        continue
                    normal = np.array([-u[1], u[0]])
                    delta = p[idx]-a
                    projection = delta @ u
                    # The bend may depart by up to 2 px from this temporary
                    # chord. The actual replacement is checked against 2.5.
                    if (np.max(abs(delta @ normal)) > 4.5 or np.min(np.diff(projection)) < -1
                            or projection.min() < -1e-6 or projection.max() > length+1e-6):
                        continue
                    score = (-len(noise), 1-join + length*.00002, tuple(a), tuple(b))
                    candidates.append((score, idx, left, right, a, b, normal))
    def bends(a, b, normal, idx):
        length = np.linalg.norm(b-a)
        if length < 22:
            return
        s = (p[idx]-a) @ (b-a) / length**2
        h = (p[idx]-a) @ normal
        options = []
        for t in (.5,.4,.6,.33,.67,.3,.7):
            if min(t,1-t)*length < 11:
                continue
            for offset in (-.5,.5,-1,1,-1.5,1.5,-2,2):
                mid = a+t*(b-a)+offset*normal
                v = (mid-a)/np.linalg.norm(mid-a)
                w = (b-mid)/np.linalg.norm(b-mid)
                continuity = min(v@w,v@unit[idx[0]-1],w@unit[idx[-1]])
                if continuity < .97:
                    continue
                if np.max(abs(h-np.interp(s,[0,t,1],[0,offset,0]))) <= 2.5:
                    options.append((continuity,mid))
        for _,mid in sorted(options,key=lambda pair: -pair[0]):
            yield mid

    choices = sorted(candidates, key=lambda c: c[0])
    taken = np.zeros(n, bool)
    bridges = []
    for bend in (False,True):
        for _, idx, left, right, a, b, normal in choices:
            i, j = idx[0], idx[-1]
            if not bend and taken[idx].any():
                continue
            if bend and not (hot[idx] & ~taken[idx]).any():
                continue
            # A bend may replace whole previously chosen bridges only. Always
            # check it against the original contour, never the first pass.
            hit = np.zeros(n, bool)
            hit[idx] = True
            retain = [r for r in bridges if not hit[r[0]].any()]
            if any(hit[r[0]].any() and not hit[r[0]].all() for r in bridges):
                continue
            if any((ids[-1]==(i-1)%n and dr+left>lengths[i-1]-1.5) or
                   (ids[0]==(j+1)%n and dl+right>lengths[j]-1.5)
                   for ids,dl,dr,line in retain):
                continue
            nout = n + sum(len(line)-len(ids) for ids,dl,dr,line in retain)
            if nout-len(idx)+2+int(bend) < 6:
                continue
            run = np.vstack([a, p[idx], b])
            if not bend and np.max(abs((p[idx]-a)@normal)) > 2.5:
                continue
            rest = p[(j+1+np.arange(n-len(idx))) % n]
            for mid in bends(a,b,normal,idx) if bend else [None]:
                if not follows_boundary(run, normal, mid):
                    continue
                line = np.array([a,b] if mid is None else [a,mid,b])
                if any(touches(x,y,rest) or any(touches(x,y,r[3]) for r in retain)
                       for x,y in zip(line,line[1:])):
                    continue
                bridges = retain + [(idx,left,right,line)]
                taken[idx] = True
                break
    if not bridges:
        return paths
    output = [[point] for point in p]
    for idx,_,_,line in bridges:
        for k in idx:
            output[k] = []
        output[idx[0]] = line
    result = np.vstack([part for part in output if len(part)])
    if layer_edges is not None:
        result -= pad[::-1, 0]
    return [np.tile(result, (1, 3)).tolist()]


def merge_short_stair_anchors(paths,white,max_leg=4.0,min_collinear=0.90,
                              max_sharp=0.05,cap_fraction=0.15,min_anchors=6,
                              escape_slack=0.35,pad=8,max_passes=8):
    """删除 reinforce_corner_anchors 在 alpha 台阶斜边上插入的密集短拐锚点。

    当且仅当同时满足下列判据才删除某个锚点（判据来源见 Q54 / 方案文档
    ``output/tests/documents/replies/2026-12-15-钢笔线斜边锯齿-提议者方案.md`` 第 2 节）：
      1. 零 handle：in/out handle 均与锚点重合（<=1e-4），带 Bezier handle 的跳过；
      2. 两边都短：max(|vin|,|vout|) < max_leg（alpha/部署像素帧，_scale_paths 之前）；
      3. 落入两个伪影角区间之一：cos(turn) > min_collinear（近共线抖动）或
         cos(turn) < max_sharp（锯齿尖角）；cos∈[max_sharp,min_collinear] 的锚点全保留；
      4. 白 Alpha 外扩护栏：escape(a,b) <= max(escape(a,v),escape(v,b)) + escape_slack，
         escape 沿弦 13 点采样 distanceTransform(255-pad(white))，+pad 外扩；
      5. 排序键分支分离：近共线支按 -abs(cos)（最共线优先），尖角支按 abs(cos) 升序
         （cos~0 优先）；尖角支先处理，避免被每片删除上限截断；
      6. 塌陷防护：每 pass 最多删 cap_fraction×原锚点数，保留 >=min_anchors，
         同 pass 不删环上相邻候选（双向 (i-s)%n / (s-i)%n 均判）。

    运行顺序：紧接 reinforce_corner_anchors 之后、offset_paths_to_visible_outline
    与 _scale_paths 之前，锚点与 white 同处 alpha/部署像素帧。返回同结构的新 paths，
    不改 white、不改 handle；通过还原调用点包装与 import 回退。
    """
    def round5(p):
        return [[round(float(v),5) for v in n] for n in p]

    if not paths:
        return []
    raw=np.asarray(white)
    solid=raw if raw.dtype==np.bool_ else raw>127
    binary=np.ascontiguousarray(solid,np.uint8)*255
    outside=None
    if binary.any():
        pb=np.pad(binary,pad)
        outside=cv2.distanceTransform(255-pb,cv2.DIST_L2,cv2.DIST_MASK_PRECISE)

    def escape(a,b):
        if outside is None:return 0.
        s=np.linspace(np.asarray(a,float),np.asarray(b,float),13)+pad
        xs=np.clip(np.rint(s[:,0]).astype(int),0,outside.shape[1]-1)
        ys=np.clip(np.rint(s[:,1]).astype(int),0,outside.shape[0]-1)
        return float(outside[ys,xs].max())

    result=[]
    for path in paths:
        p=np.asarray(path,float).copy()
        n0=len(p)
        if n0<min_anchors:
            result.append(round5(p));continue
        pts=p[:,:2]
        flat=((np.linalg.norm(p[:,2:4]-pts,axis=1)<=1e-4)&
              (np.linalg.norm(p[:,4:6]-pts,axis=1)<=1e-4))
        cap=max(1,int(n0*cap_fraction));deleted=0
        for _ in range(max_passes):
            n=len(p)
            if n<min_anchors:break
            vin=pts-np.roll(pts,1,axis=0)
            vout=np.roll(pts,-1,axis=0)-pts
            with np.errstate(divide='ignore',invalid='ignore'):
                cos=np.sum(vin*vout,axis=1)/(np.linalg.norm(vin,axis=1)*np.linalg.norm(vout,axis=1)+1e-12)
            Lmax=np.maximum(np.linalg.norm(vin,axis=1),np.linalg.norm(vout,axis=1))
            col=[int(i) for i in np.where((Lmax<max_leg)&flat&(cos>min_collinear))[0]]
            shp=[int(i) for i in np.where((Lmax<max_leg)&flat&(cos<max_sharp))[0]]
            col.sort(key=lambda i:-abs(cos[i]))   # 近共线支：最共线优先
            shp.sort(key=lambda i: abs(cos[i]))   # 尖角支：cos~0 优先（返工5）
            order=shp+col                          # 尖角支先处理，避免被 cap 截断
            sel=[]
            for i in order:
                if n-len(sel)<=min_anchors:break
                if len(sel)>=cap-deleted:break
                # 双向相邻判断：环上 i=0,s=n-1 也判为相邻（返工7）
                if not all((i-s)%n not in(0,1) and (s-i)%n not in(0,1) for s in sel):continue
                a=p[(i-1)%n,:2];b=p[(i+1)%n,:2];v=p[i,:2]
                if escape(a,b)<=max(escape(a,v),escape(v,b))+escape_slack:
                    sel.append(i)
            if not sel:break
            p=np.delete(p,sel,axis=0);deleted+=len(sel)
            pts=p[:,:2]
            flat=((np.linalg.norm(p[:,2:4]-pts,axis=1)<=1e-4)&
                  (np.linalg.norm(p[:,4:6]-pts,axis=1)<=1e-4))
        result.append(round5(p))
    return result


# --------------------------------------------------------------------------
# Visible-outline offset stage (v2 plan §1.2, reviewed 2026-12-05 R1-R3).
# The visible dark stroke band inner edge (d == inner_offset isosurface of the
# RAW layer alpha) is the pen target; all work stays in the alpha frame.
# --------------------------------------------------------------------------

def _angle_diff(b,a):
    d=(b-a)%(2*math.pi)
    if d>math.pi:d-=2*math.pi
    return d


def _corner_normal(d_out,corner):
    """Outward gradient normal of the raw-alpha distance field at a corner."""
    cx=float(corner[0]);cy=float(corner[1])
    gx=_sample_outside(d_out,(cx+3.,cy))-_sample_outside(d_out,(cx-3.,cy))
    gy=_sample_outside(d_out,(cx,cy+3.))-_sample_outside(d_out,(cx,cy-3.))
    return _unit(np.array([gx,gy]))


def visible_outline_reference(white,inner_offset,exclude=None):
    """Build the visible-outline reference for a piece crop.

    Returns (band, band_dt, labels, band_xy, d_out, P) where band/d_out are in
    the padded frame (+P) and band_xy are (x, y) crop-frame band pixels.

    No array-border kill: with P = ceil(inner)+2 the d==inner isosurface is
    always fully contained in the padded array, so a band touching the array
    border is the legitimate visible outline around an alpha that reaches the
    layer-raster edge. The band is stripped of the 1px exclusion neighbourhood
    so no artificial band forms along the exclusion boundary.
    """
    arr=np.asarray(white)
    raw=arr>127 if arr.dtype!=bool else arr
    inner=float(inner_offset)
    pad=max(2,int(math.ceil(inner))+2)
    padded=np.pad(raw.astype(np.uint8)*255,pad,mode='constant')
    d_out=cv2.distanceTransform(255-padded,cv2.DIST_L2,cv2.DIST_MASK_PRECISE)
    ref=d_out<=inner
    excl_adj=None
    if exclude is not None:
        excl=np.pad(np.asarray(exclude,bool),pad,mode='constant')
        ref=ref&~excl
        excl_adj=cv2.dilate(excl.astype(np.uint8),np.ones((3,3),np.uint8),1)>0
    band=ref&(cv2.dilate((~ref).astype(np.uint8),np.ones((3,3),np.uint8),1)>0)
    if excl_adj is not None:
        band&=~excl_adj
    band_dt,labels=cv2.distanceTransformWithLabels(
        (255-band.astype(np.uint8)*255),cv2.DIST_L2,cv2.DIST_MASK_PRECISE,
        labelType=cv2.DIST_LABEL_PIXEL)
    by,bx=np.nonzero(band)
    band_xy=np.stack([bx,by],1)
    # label -> band pixel index, derived from the labels the band pixels
    # carry themselves (cv2 label numbering is not row-major)
    band_label_ids=labels[by,bx]
    label_map=np.zeros(int(band_label_ids.max())+1,np.int32)
    label_map[band_label_ids]=np.arange(len(band_xy))
    return band,band_dt,labels,label_map,band_xy,d_out,pad


class _Emitter:
    """Point emitter with duplicate suppression and fold-back detection."""

    def __init__(self):
        self.pts=[]
        self._dir=None

    def emit(self,p,project,force=False):
        pr=project(p)
        q=p if pr is None else pr
        if self.pts:
            if float(np.linalg.norm(q-self.pts[-1]))<0.5:
                return True
            if not force and self._dir is not None and len(self.pts)>=2:
                v=q-self.pts[-1]
                if len(v)==2 and float(v@self._dir)<0.:
                    return False
        self.pts.append(q)
        if len(self.pts)>=2:
            self._dir=_unit(self.pts[-1]-self.pts[-2])
        return True

    def truncate(self,mark):
        del self.pts[mark:]


def _emit_corner_join(emit,a,d_in,d_out,n_in,n_out,r,project):
    """Offset one corner anchor: arc at convex corners, miter at concave,
    single shifted point when near-collinear. Falls back to the corner
    gradient point when the emitted sequence would fold back on itself."""
    start=len(emit.pts)
    cross=float(d_in[0]*d_out[1]-d_in[1]*d_out[0])
    if abs(cross)<1e-3:
        emit.emit(a+_unit(n_in+n_out)*r,project,force=True)
        return
    p1=a+n_in*r;p2=a+n_out*r
    mat=np.array([[d_in[0],-d_out[0]],[d_in[1],-d_out[1]]])
    try:
        ts=np.linalg.solve(mat,p2-p1)
    except np.linalg.LinAlgError:
        emit.emit(a+_unit(n_in+n_out)*r,project,force=True)
        return
    q=p1+ts[0]*d_in
    m=q-a
    if float(np.linalg.norm(m))>r+0.5:
        # convex corner: round join arc through the miter direction
        a1=math.atan2(n_in[1],n_in[0]);a2=math.atan2(n_out[1],n_out[0])
        am=math.atan2(m[1],m[0])
        sweep=_angle_diff(a2,a1)
        if _angle_diff(am,a1)*sweep<=0.:
            sweep=sweep-math.copysign(2*math.pi,sweep)
        max_step=2*math.acos(max(0.,1.-0.4/r))
        nseg=max(2,int(math.ceil(abs(sweep)/max_step)))
        for k in range(nseg+1):
            ang=a1+sweep*k/nseg
            p=a+r*np.array([math.cos(ang),math.sin(ang)])
            if not emit.emit(p,project):
                break
        if len(emit.pts)==start:
            emit.emit(a+r*np.asarray(n_out,float),project,force=True)
        return
    # concave corner: miter with cap
    if float(np.linalg.norm(m))<=3*r+2:
        emit.emit(q,project,force=True)
    else:
        emit.emit(a+_unit(n_in+n_out)*r,project,force=True)


def _flood_chord_voids(paths,raw_b,d_out,pad,zone):
    """Bridge zones for path-level fold/valley bridges the mask XOR misses:
    flood raw-transparent pockets that input chords cross (8831-type V
    pockets). Flood runs inside the chord bbox +/- (observed crossing depth
    + 8px, capped at 96px) to bound the cost; leaking background pixels are
    bounded by the same window."""
    K3=np.ones((3,3),np.uint8)
    height,width=zone.shape
    void=np.pad((~raw_b).astype(np.uint8),pad,mode='constant')>0
    for path in paths:
        pts=np.asarray([n[:2] for n in path],float)
        n=len(pts)
        if n<2:continue
        for i in range(n):
            a=pts[i];b=pts[(i+1)%n]
            length=float(np.linalg.norm(b-a))
            if length<2.:continue
            steps=int(length)+1
            ts=np.linspace(0.,1.,steps)[:,None]
            samples=a+(b-a)[None,:]*ts
            sp=samples+pad
            ok=((sp[:,0]>=0)&(sp[:,1]>=0)&(sp[:,0]<width)&(sp[:,1]<height))
            if not ok.any():continue
            si=np.rint(sp[ok]).astype(int)
            dvals=d_out[si[:,1],si[:,0]]
            if float(dvals.max())<=2.0:continue
            depth=float(dvals.max())
            rad=min(depth+8.,96.)
            x0=int(max(0,np.floor(si[:,0].min())-rad))
            y0=int(max(0,np.floor(si[:,1].min())-rad))
            x1=int(min(width,np.ceil(si[:,0].max())+rad))
            y1=int(min(height,np.ceil(si[:,1].max())+rad))
            if x1<=x0 or y1<=y0:continue
            seed=np.zeros((y1-y0,x1-x0),np.uint8)
            over=si[(si[:,0]>=x0)&(si[:,0]<x1)&(si[:,1]>=y0)&(si[:,1]<y1)]
            for xx,yy in over[(d_out[over[:,1],over[:,0]]>0.5)]:
                seed[yy-y0,xx-x0]=1
            if not seed.any():continue
            flood=cv2.dilate(seed,K3,1)
            win_void=void[y0:y1,x0:x1]
            for _ in range(100):
                grown=cv2.dilate(flood,K3,1)&win_void
                if bool((grown==flood).all()):break
                flood=grown
            zone[y0:y1,x0:x1]|=flood>0
    return zone


def offset_paths_to_visible_outline(paths,white_raw,inner_offset,prepared=None,
                                    exclude=None,outside_doc=None):
    """End-stage outward offset of fitted paths onto the visible dark stroke
    band inner edge (alpha frame). inner_offset <= 0 returns paths unchanged
    without any computation."""
    if not paths or not inner_offset or inner_offset<=0:
        return paths
    r=float(inner_offset)
    arr=np.asarray(white_raw)
    raw=arr>127 if arr.dtype!=bool else arr
    band,band_dt,labels,label_map,band_xy,d_out,pad=visible_outline_reference(raw,r,exclude)
    K3=np.ones((3,3),np.uint8)

    fit_src=prepared if prepared is not None else white_raw
    fit=_bridge_small_edge_notches(
        (np.asarray(fit_src)>127).astype(np.uint8)*255)>0
    # plan §4.1(2): zone dilation ">= 2 px". The offset crossing of a bridged
    # notch rides inner px outward of the fit boundary, so the dilation must
    # cover the crossing anchors and the band pixels adjacent to the filled
    # notch: ceil(inner)+2.
    zone=cv2.dilate(np.pad((fit^raw).astype(np.uint8),pad,mode='constant'),
                    K3,int(math.ceil(r))+2)>0
    zone=_flood_chord_voids(paths,raw,d_out,pad,zone)

    zone_p=zone
    doc_dil=None
    if outside_doc is not None:
        doc_dil=cv2.dilate(np.pad(np.asarray(outside_doc,bool),pad,
                                  mode='constant').astype(np.uint8),K3,3)>0

    def in_zone(p):
        x=int(np.clip(round(float(p[0]))+pad,0,zone_p.shape[1]-1))
        y=int(np.clip(round(float(p[1]))+pad,0,zone_p.shape[0]-1))
        return bool(zone_p[y,x])

    def dt_at(p):
        x=int(np.clip(round(float(p[0]))+pad,0,band_dt.shape[1]-1))
        y=int(np.clip(round(float(p[1]))+pad,0,band_dt.shape[0]-1))
        return float(band_dt[y,x])

    def project(p):
        if in_zone(p):
            return None
        x=int(np.clip(round(float(p[0]))+pad,0,band_dt.shape[1]-1))
        y=int(np.clip(round(float(p[1]))+pad,0,band_dt.shape[0]-1))
        dt=float(band_dt[y,x])
        if dt<=0.5:
            return np.asarray(p,float)   # already on the band
        if dt>r+3.:
            return None
        lab=int(labels[y,x])
        if not (0<lab<len(label_map)):
            return None
        bx,by=band_xy[label_map[lab]]
        best=None;target=None
        for dy in range(-3,4):
            for dx in range(-3,4):
                xx=int(bx)+dx;yy=int(by)+dy
                if 0<=xx<band_dt.shape[1] and 0<=yy<band_dt.shape[0] and band[yy,xx]:
                    d=(xx-pad-float(p[0]))**2+(yy-pad-float(p[1]))**2
                    if best is None or d<best:
                        best=d;target=np.array([xx-pad,yy-pad],float)
        if target is None or in_zone(target):
            return None
        return target

    # raw-alpha external contour corners (corner set per plan §1.2, not taken
    # from the expanded reference)
    ext=cv2.findContours(np.pad(raw.astype(np.uint8),pad,mode='constant'),
                         cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE)[0]
    raw_corners=[]
    for ctr in ext:
        ring=ctr.reshape(-1,2)
        for _idx,c in _sharp_corners(ring):
            raw_corners.append(np.array([float(c[0])-pad,float(c[1])-pad]))

    loops=[]
    for path in paths:
        nodes=[list(map(float,node)) for node in path]
        if len(nodes)<3:
            loops.append({'orig':nodes,'pts':None})
            continue
        pts=np.asarray([n[:2] for n in nodes],float)
        loops.append({'orig':nodes,'pts':pts})
    # map raw corners to nearest loop anchor (<=3px)
    corner_map={}
    for ci,c in enumerate(raw_corners):
        best=None
        for li,loop in enumerate(loops):
            if loop['pts'] is None:continue
            d=np.linalg.norm(loop['pts']-c,axis=1)
            k=int(np.argmin(d))
            if d[k]<=3.0 and (best is None or d[k]<best[0]):
                best=(float(d[k]),li,k)
        if best is not None:
            corner_map[ci]=(best[1],best[2])

    new_loops=[]
    for li,loop in enumerate(loops):
        if loop['pts'] is None:
            new_loops.append(loop['orig'])
            continue
        pts=loop['pts']
        n=len(pts)
        area=cv2.contourArea(pts.astype(np.float32).reshape(-1,1,2),oriented=True)
        normals=[]
        for i in range(n):
            a=pts[i];b=pts[(i+1)%n]
            dv=b-a;length=float(np.linalg.norm(dv))
            if length<1e-6:
                normals.append(None);continue
            dv=dv/length
            perp=np.array([dv[1],-dv[0]])
            mid=(a+b)/2+pad
            s_plus=_sample_outside(d_out,mid+perp*1.5)
            s_minus=_sample_outside(d_out,mid-perp*1.5)
            if s_plus>s_minus+1e-9:
                normals.append(perp)
            elif s_minus>s_plus+1e-9:
                normals.append(-perp)
            else:
                normals.append(perp if area<0 else -perp)
        loop_corners={k:v for k,v in corner_map.items() if v[0]==li}
        # one anchor may host several corners: keep the closest per anchor
        anchor_corner={}
        for ci,(l,k) in loop_corners.items():
            d=float(np.linalg.norm(pts[k]-raw_corners[ci]))
            if k not in anchor_corner or d<anchor_corner[k][1]:
                anchor_corner[k]=(ci,d)
        emit=_Emitter()
        for i in range(n):
            a=pts[i]
            n_in=normals[(i-1)%n];n_out=normals[i]
            if n_in is None:n_in=n_out
            if n_out is None:n_out=n_in
            if n_in is None or n_out is None:
                emit.emit(a,project,force=True);continue
            d_in=_unit(pts[i]-pts[(i-1)%n]);d_out_dir=_unit(pts[(i+1)%n]-pts[i])
            if i in anchor_corner:
                _emit_corner_join(emit,a,d_in,d_out_dir,n_in,n_out,r,project)
            else:
                n_avg=_unit(n_in+n_out) if float(n_in@n_out)>-0.9 else n_out
                emit.emit(a+n_avg*r,project,force=True)
        if len(emit.pts)<3:
            new_loops.append(loop['orig']);continue
        new_loops.append(emit.pts)

    # chord refinement: insert band anchors where straight chords deviate >1px
    def refine(point_lists,rounds=2):
        for _ in range(rounds):
            inserted=0
            out=[]
            for lst in point_lists:
                m=len(lst)
                res=[]
                for i in range(m):
                    a=lst[i];b=lst[(i+1)%m]
                    res.append(a)
                    length=float(np.linalg.norm(b-a))
                    if length<4.:continue
                    steps=max(4,int(length))
                    ts=np.linspace(0.,1.,steps+1)[1:-1]
                    worst_t=None;worst_d=1.0
                    for t in ts:
                        p=a+(b-a)*float(t)
                        if in_zone(p):continue
                        d=dt_at(p)
                        if d>worst_d:
                            worst_d=d;worst_t=float(t)
                    if worst_t is None:continue
                    p=a+(b-a)*worst_t
                    pr=project(p)
                    if pr is None:continue
                    if min(float(np.linalg.norm(pr-a)),float(np.linalg.norm(pr-b)))<=1.0:
                        continue
                    # F-10: an insert closer than 1px to ANY existing anchor
                    # (round-start list + inserts made earlier in this round,
                    # not just this chord's endpoints) is a duplicate.
                    if float(np.linalg.norm(
                            np.asarray(list(lst)+list(res),float)[:,:2]-pr,
                            axis=1).min())<=1.0:
                        continue
                    res.append(pr);inserted+=1
                out.append(res)
            point_lists=out
            if not inserted:break
        return point_lists

    point_lists=refine(new_loops)

    # ---- band alignment pass (2026-12-06 fix round). The offset of the fit
    # path can leave the visible band where the fit crosses a narrow slit the
    # band skips (pen dives into the slit while the band bridges its mouth:
    # 门襟 29px class) or where the fit bridges the valleys flanking a cloth
    # finger the band wraps (pen cuts the finger base: 帽/袖 18-22px class).
    # Re-align every maximal run of anchors farther than 2px from the band and
    # outside bridge zones: shortcut with the endpoint chord when the chord
    # hugs the band, else walk the band between the endpoints and insert
    # anchors along the walk.
    band_index={}
    for kpx,(bpx,bpy) in enumerate(band_xy):
        band_index[(int(bpx),int(bpy))]=kpx

    def nearest_band_px(p):
        x=int(np.clip(round(float(p[0]))+pad,0,band_dt.shape[1]-1))
        y=int(np.clip(round(float(p[1]))+pad,0,band_dt.shape[0]-1))
        lab=int(labels[y,x])
        if not (0<lab<len(label_map)):
            return None
        kidx=label_map[lab]
        bpx,bpy=band_xy[kidx]
        if not band[int(bpy),int(bpx)]:
            return None
        return (bpx,bpy)

    def band_walk(pa,pb,max_hops=600):
        from collections import deque
        ka=band_index.get((int(pa[0]),int(pa[1])))
        kb=band_index.get((int(pb[0]),int(pb[1])))
        if ka is None or kb is None:
            return None
        prev={ka:None}
        dq=deque([ka])
        found=ka==kb
        while dq and not found:
            cur=dq.popleft()
            cx,cy=band_xy[cur]
            for ddx in (-1,0,1):
                for ddy in (-1,0,1):
                    if ddx==0 and ddy==0:
                        continue
                    nk=band_index.get((int(cx)+ddx,int(cy)+ddy))
                    if nk is not None and nk not in prev:
                        prev[nk]=cur
                        if nk==kb:
                            found=True
                            break
                        dq.append(nk)
                if found:
                    break
        if not found:
            return None
        seq=[]
        cur=kb
        while cur is not None:
            seq.append(cur)
            cur=prev[cur]
        seq.reverse()
        if len(seq)>max_hops:
            return None
        return seq

    def chord_hugs_band(a,b):
        L=float(np.linalg.norm(b-a))
        steps=max(8,int(L))
        for t in np.linspace(0.,1.,steps+1)[1:-1]:
            p=a+(b-a)*float(t)
            if in_zone(p):
                continue
            if dt_at(p)>2.0:
                return False
        return True

    from collections import deque as _deque

    def pen_raster_dt(lists):
        # rasterize the pen POLYLINE (not just anchors): anchor spacing is
        # 3-4px, so a vertex-only raster marks most band pixels >2px away and
        # fakes far-band detection.
        msk=np.zeros(band.shape,np.uint8)
        for l2 in lists:
            pl=np.rint(np.asarray(l2,float)+pad).astype(np.int32)
            pl=pl[(pl[:,0]>=0)&(pl[:,1]>=0)&
                  (pl[:,0]<msk.shape[1])&(pl[:,1]<msk.shape[0])]
            if len(pl)>=2:
                cv2.polylines(msk,[pl.reshape(-1,1,2)],True,255,1)
            elif len(pl)==1:
                msk[pl[0,1],pl[0,0]]=255
        return cv2.distanceTransform(255-msk,cv2.DIST_L2,cv2.DIST_MASK_PRECISE)

    # far-band wrap components (2026-12-06): band pixels the pen polyline
    # does not hug (>2px) and outside bridge zones, grouped into connected
    # components. A cloth finger between bridged valleys leaves the band
    # wrap as one such component (often severed from the main ring at the
    # finger base by the sibling exclusion), so chords that cut across it
    # are reconnected through the component's own pixels.
    _pl_dt=pen_raster_dt(point_lists)
    _fby,_fbx=np.nonzero(band)
    _fmk=(_pl_dt[_fby,_fbx]>2.0)&(~zone[_fby,_fbx])
    far_comps=[]
    if _fmk.any():
        _fimg=np.zeros(band.shape,np.uint8)
        _fimg[_fby,_fbx]=255
        _nf,_flab,_,_=cv2.connectedComponentsWithStats(_fimg,8)
        for _ci in range(1,_nf):
            _sel=np.nonzero(_flab[_fby,_fbx]==_ci)[0]
            if not len(_sel) or len(_sel)>1200:
                continue
            _pts=np.asarray([(int(_fbx[t]),int(_fby[t])) for t in _sel],float)
            _cmask=np.zeros(band.shape,np.uint8)
            _cmask[_pts[:,1].astype(int),_pts[:,0].astype(int)]=255
            far_comps.append({
                'pts':_pts,
                'set':set((int(x),int(y)) for x,y in _pts),
                'idx':{(int(x),int(y)):t2 for t2,(x,y) in enumerate(_pts)},
                'dt':cv2.distanceTransform((255-_cmask).astype(np.uint8),
                                           cv2.DIST_L2,cv2.DIST_MASK_PRECISE),
            })

    def _comp_chain(c2,pa,pb):
        # ordered band chain through the component from the pixel nearest pa
        # to the pixel nearest pb (BFS tree over the component)
        pts=c2['pts']
        i1=int(np.argmin(np.linalg.norm(pts-pa,axis=1)))
        i2=int(np.argmin(np.linalg.norm(pts-pb,axis=1)))
        if i1==i2 or len(pts)<4:
            return None
        st=c2['set']
        idxm=c2['idx']
        tree={i1:None}
        dq=_deque([i1])
        while dq:
            cur=dq.popleft()
            cx,cy=pts[cur]
            for ddx in (-1,0,1):
                for ddy in (-1,0,1):
                    if ddx==0 and ddy==0:
                        continue
                    idx=idxm.get((int(cx)+ddx,int(cy)+ddy))
                    if idx is None or idx in tree:
                        continue
                    tree[idx]=cur
                    dq.append(idx)
        if i2 not in tree:
            return None
        seq2=[]
        cur=i2
        while cur is not None:
            seq2.append(cur)
            cur=tree[cur]
        seq2.reverse()
        return [pts[t2] for t2 in seq2] if len(seq2)>=4 else None

    for li,lst in enumerate(point_lists):
        m=len(lst)
        if m<4:
            continue
        # runs of anchors off-band regardless of zone: a slit the band skips
        # may sit inside the bridge zone while the pen dives into it, which
        # violates ruling 2 (the path must not enter the gap) just the same.
        # The chord test below still requires the replacement chord to hug
        # the band, so genuinely bridged wide notches (band rim under the
        # crossing) are never shortcut.
        far=[dt_at(p)>2.0 for p in lst]
        if not any(far):
            continue
        k=0
        while k<m:
            if not far[k]:
                k+=1
                continue
            j=k
            while j<m and far[j]:
                j+=1
            if k==0 and j==m:
                break  # whole loop off-band: leave untouched
            A=np.asarray(lst[k-1],float)
            B=np.asarray(lst[j%m],float)
            ins=[]
            if chord_hugs_band(A,B):
                # The chord hugs the band while the run's anchors dive off
                # it (a slit the band skips): drop the run and re-fill the
                # chord by projecting chord samples onto the band, keeping
                # the same spacing/duplication guards as the walk branch.
                last=A
                steps3=max(6,int(np.linalg.norm(B-A)))
                for t in np.linspace(0.,1.,steps3+1)[1:-1]:
                    p=A+(B-A)*float(t)
                    if in_zone(p):
                        continue
                    pr=project(p)
                    if pr is None:
                        continue
                    p2=np.asarray(pr,float)
                    if float(np.linalg.norm(p2-last))<2.0:
                        continue
                    if float(np.linalg.norm(np.asarray(lst,float)-p2,axis=1).min())<=1.0:
                        continue
                    ins.append(p2)
                    last=p2
            else:
                pts_walk=None
                # prefer a severed wrap component near the chord (finger
                # between bridged valleys): connect A..B around the finger
                # through the component's own pixels
                steps2=max(6,int(np.linalg.norm(B-A)))
                for c2 in far_comps:
                    cd=c2['dt']
                    near=False
                    for t in np.linspace(0.,1.,steps2+1):
                        p=A+(B-A)*float(t)
                        x=int(np.clip(round(p[0])+pad,0,cd.shape[1]-1))
                        y=int(np.clip(round(p[1])+pad,0,cd.shape[0]-1))
                        if cd[y,x]<=8.0:
                            near=True
                            break
                    if not near:
                        continue
                    chain2=_comp_chain(c2,A+pad,B+pad)
                    if chain2:
                        pts_walk=chain2
                        break
                if pts_walk is None:
                    pa=nearest_band_px(A)
                    pb=nearest_band_px(B)
                    seq=band_walk(pa,pb) if pa is not None and pb is not None else None
                    if seq:
                        pts_walk=[np.asarray(band_xy[t],float) for t in seq]
                if pts_walk:
                    # keep only anchors outside bridge zones; the chords across
                    # zone gaps stay straight (fit crossing preserved) because
                    # refine skips zone chords
                    keep=[]
                    last=A
                    for p in pts_walk:
                        p2=np.asarray(p,float)-pad
                        if in_zone(p2):
                            continue
                        if float(np.linalg.norm(p2-last))<2.0:
                            continue
                        if float(np.linalg.norm(np.asarray(lst,float)-p2,axis=1).min())<=1.0:
                            continue
                        keep.append(p2)
                        last=p2
                    if keep and float(np.linalg.norm(keep[-1]-B))<2.0:
                        keep.pop()
                    ins=keep
            if ins:
                lst[k:j]=ins
                m=len(lst)
                far=[dt_at(p)>2.0 for p in lst]
                k=k+len(ins)+1
            else:
                k=j

    # ---- band detour insertion (2026-12-06 fix round): where the pen cuts
    # across a cloth finger the band wraps (the finger sits between valleys
    # the fit stage bridged), insert anchors along the band wrap. Zone band
    # pixels are skipped, so the chords across bridged pockets stay straight
    # (ruling 2). The wrap is often an ISOLATED band component (the ring is
    # severed at the finger base by the sibling exclusion), so the connection
    # points are the wrap chain's two ends mapped to their nearest pen anchors.

    def _detour_fix(lists):
        pl_dt=pen_raster_dt(lists)
        by2,bx2=np.nonzero(band)
        fmk=(pl_dt[by2,bx2]>2.0)&(~zone[by2,bx2])
        if not fmk.any():
            return lists
        fimg=np.zeros(band.shape,np.uint8)
        # component seeds = FAR band pixels only (pen polyline >2px away and
        # outside bridge zones); building components from ALL band pixels
        # makes every wrap merge into the main ring and the pass a no-op.
        fimg[by2[fmk],bx2[fmk]]=255
        nf2,flab2,_,_=cv2.connectedComponentsWithStats(fimg,8)
        bidx={}
        for k2,(bpx,bpy) in enumerate(zip(bx2,by2)):
            bidx[(int(bpx),int(bpy))]=k2

        def up_path(k2,tree):
            seq2=[]
            cur=k2
            while cur is not None and cur in tree:
                seq2.append(cur)
                cur=tree[cur]
            return seq2

        for ci in range(1,nf2):
            srcs=[k2 for k2 in range(len(by2)) if flab2[by2[k2],bx2[k2]]==ci]
            prev={k2:None for k2 in srcs}
            dq2=_deque(srcs)
            while dq2:
                cur=dq2.popleft()
                cx,cy=band_xy[cur]
                for ddx in (-1,0,1):
                    for ddy in (-1,0,1):
                        if ddx==0 and ddy==0:
                            continue
                        nk=bidx.get((int(cx)+ddx,int(cy)+ddy))
                        if nk is None or nk in prev:
                            continue
                        if float(pl_dt[band_xy[nk][1],band_xy[nk][0]])<=1.8:
                            continue  # pen-hugged band: a connection side
                        prev[nk]=cur
                        dq2.append(nk)
            if not srcs or len(prev)>1200:
                continue
            # connect: the two ADJACENT pen anchors closest to the wrap
            # component flank the cut; insert the component's band chain
            # between them.
            arr_all=[np.asarray(l2,float) for l2 in lists]
            comp=np.asarray([band_xy[k2] for k2 in prev],float)-pad
            na=nb=None
            for li2,larr in enumerate(arr_all):
                if len(larr)<3:
                    continue
                d=np.linalg.norm(larr[:,None,:]-comp[None,:,:],axis=2).min(axis=1)
                n3=len(larr)
                for k3 in range(n3):
                    k4=(k3+1) % n3
                    cost=float(d[k3])+float(d[k4])
                    if na is None or cost<na[0]:
                        na=(cost,li2,k3)
                        nb=(cost,li2,k4)
            if na is not None and na[0]>120.0:
                na=None
            if na is None or na[1]!=nb[1] or na[2]==nb[2]:
                continue
            lst=lists[na[1]]
            i_a,i_b=sorted((na[2],nb[2]))
            if i_b-i_a>max(8,len(lst)//3):
                continue
            larr=arr_all[na[1]]
            p1=comp[int(np.argmin(np.linalg.norm(comp-larr[i_a],axis=1)))]
            p2=comp[int(np.argmin(np.linalg.norm(comp-larr[i_b],axis=1)))]
            # component pixel indices nearest to the two anchors
            k1=k2=None
            for k5 in prev:
                if np.allclose(band_xy[k5]-pad,p1):
                    k1=k5
                if np.allclose(band_xy[k5]-pad,p2):
                    k2=k5
            if k1 is None or k2 is None or k1==k2:
                continue
            seq=up_path(k1,prev)
            seq2=up_path(k2,prev)
            seq2.reverse()
            chain=seq+seq2
            if len(chain)<4:
                continue
            ins=[]
            last=np.asarray(lst[i_a],float)
            for t3 in chain:
                p3=np.asarray(band_xy[t3],float)-pad
                if in_zone(p3):
                    continue
                if float(np.linalg.norm(p3-last))<2.5:
                    continue
                if float(np.linalg.norm(np.asarray(lst,float)-p3,axis=1).min())<=1.0:
                    continue
                ins.append(p3)
                last=p3
            if ins and float(np.linalg.norm(ins[-1]-np.asarray(lst[i_b],float)))<2.5:
                ins.pop()
            if ins:
                # the straight connection chords anchor->chain and
                # chain->anchor must hug the band too; a jump to a far
                # chain end would leave the pen hanging off the band
                # (regression guard: 左袖-5XL p2v 11px sample)
                hug=True
                for ca,cb in ((larr[i_a],ins[0]),(ins[-1],larr[i_b])):
                    L=float(np.linalg.norm(cb-ca))
                    for t in np.linspace(0.,1.,max(4,int(L))+1)[1:-1]:
                        p=ca+(cb-ca)*float(t)
                        if in_zone(p):
                            continue
                        if dt_at(p)>2.0:
                            hug=False
                            break
                    if not hug:
                        break
                if hug:
                    lst[i_a+1:i_b]=ins
                    pl_dt=pen_raster_dt(lists)
        return lists

    point_lists=_detour_fix(point_lists)

    # corner self-check: push each raw corner to the visible outline and make
    # sure an anchor exists within 1.5px, unless the pushed target lies in a
    # bridged zone or no band is reachable there
    for ci,c in enumerate(raw_corners):
        if doc_dil is not None:
            x=int(np.clip(round(float(c[0]))+pad,0,doc_dil.shape[1]-1))
            y=int(np.clip(round(float(c[1]))+pad,0,doc_dil.shape[0]-1))
            if doc_dil[y,x]:
                continue
        # d_out lives in the padded frame; c is in the crop frame — sample
        # the gradient at the padded coordinates (same +pad as doc_dil above)
        gnorm=_corner_normal(d_out,(float(c[0])+pad,float(c[1])+pad))
        raw_t=c+gnorm*r
        pr=project(raw_t)
        if pr is None:
            continue
        best=None
        for li,lst in enumerate(point_lists):
            if not lst:continue
            arr2=np.asarray(lst,float)
            d=np.linalg.norm(arr2-pr,axis=1)
            k=int(np.argmin(d))
            if best is None or d[k]<best[0]:
                best=(float(d[k]),li,k,float(np.linalg.norm(arr2[k]-c)))
        if best is None or best[0]<=1.5:
            continue
        _d,li,k,dc=best
        if dc>6.0:
            continue
        point_lists[li].insert(k+1,pr)

    point_lists=refine(point_lists,rounds=1)

    out=[]
    for li,lst in enumerate(point_lists):
        if not lst or len(lst)<3:
            out.append(loops[li]['orig']);continue
        nodes=[[float(p[0]),float(p[1]),float(p[0]),float(p[1]),float(p[0]),float(p[1])]
               for p in lst]
        out.append(nodes)
    return out

