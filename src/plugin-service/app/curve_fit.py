"""Fit editable cubic paths to pixel outlines without rounding detected corners."""
import cv2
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
    if not corners:return [unchanged(p) for p in paths]
    corner_mask=np.zeros_like(pb)
    for c in corners:
        cv2.circle(corner_mask,(int(round(float(c[0]))),int(round(float(c[1])))),
                   int(corner_radius),255,-1)
    band=np.zeros_like(pb)
    cv2.drawContours(band,ext,-1,255,1)
    _,labels=cv2.distanceTransformWithLabels(
        255-band,cv2.DIST_L2,cv2.DIST_MASK_PRECISE,labelType=cv2.DIST_LABEL_PIXEL)
    eys,exs=np.nonzero(band)
    if not len(exs):return [unchanged(p) for p in paths]
    outside=cv2.distanceTransform(255-pb,cv2.DIST_L2,cv2.DIST_MASK_PRECISE)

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
                if any(float(np.linalg.norm(np.asarray(node[:2],float)-xy))<1. for node in nodes):continue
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
                if any(float(np.linalg.norm(np.asarray(node[:2],float)-(m-pad)))<1. for node in nodes):continue
                if max(peak_out(a,m),peak_out(m,b))>=peak-0.1:continue
                t=float(np.clip((m-a)@v/(length*length),0.,1.))
                relays.append((k,t,m-pad))
                if len(relays)>=4:break
            if not relays:break
            for k,t,xy in sorted(relays,key=lambda item:(item[0],item[1]),reverse=True):
                nodes.insert(k+1,zero_knot(xy))
            inserted+=len(relays)
        result.append(unchanged(nodes))
    return result
