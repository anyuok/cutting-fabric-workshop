"""Optional real-PSD regression: notch open + outer contour fidelity.

Skip when the production 2XL source is not on this machine.
"""
import os,unittest
from pathlib import Path
import cv2,numpy as np
from app.psd_import import open_psd,_merged_piece_alphas,_layer_outer_stroke_width,FIT_PAD
from app.curve_fit import prepare_pattern_alpha,mask_paths,path_boundary_error,_bridge_small_edge_notches
from app.psd_import import read_regions

DEFAULT_2XL=Path(r'e:\Nine_Cats_document\11.13 生产文件画路径\11.13 生产文件画路径\未制作\拼版\2XL.psd')
SOURCE=Path(os.environ.get('PSD_AUTO_SOURCE',DEFAULT_2XL))
SOURCE_3XL=Path(r'e:\Nine_Cats_document\11.27 生产文件画路径\11.27 生产文件画路径\1. 8010\款式1-1791516351893508766\未制作\3XL.psd')
SOURCE_XS=Path(r'e:\Nine_Cats_document\11.27 生产文件画路径\11.27 生产文件画路径\4. 8831\款式1-1792648484524466607\未制作\XS.psd')


def _local_mask_and_paths(layer):
    rgba=np.asarray(layer.topil().convert('RGBA'))
    repaired,_=prepare_pattern_alpha(rgba[:,:,3],rgba[:,:,:3])
    return repaired,mask_paths(repaired,1.)


def _filled_outer_path(mask,loop):
    samples=[]
    for index,node in enumerate(loop):
        nxt=loop[(index+1)%len(loop)]
        p0=np.asarray(node[:2],float);p1=np.asarray(node[4:6],float)
        p2=np.asarray(nxt[2:4],float);p3=np.asarray(nxt[:2],float)
        for t in np.linspace(0,1,32,endpoint=False):
            u=1-t
            samples.append(u*u*u*p0+3*u*u*t*p1+3*u*t*t*p2+t*t*t*p3)
    fitted=np.zeros_like(mask)
    cv2.fillPoly(fitted,[np.rint(samples).astype(np.int32)],255)
    return fitted


def _back_piece_3xl_page_path():
    psd=open_psd(SOURCE_3XL)
    layer=next(layer for layer in psd.descendants() if layer.kind=='pixel' and layer.name=='前片')
    rgba=np.asarray(layer.topil().convert('RGBA'))
    raw=rgba[:,:,3]
    repaired,_=prepare_pattern_alpha(raw,rgba[:,:,:3])
    min_piece=max(256,int(psd.width*psd.height*.0008))
    candidates=[]
    for crop,x0,y0 in _merged_piece_alphas(repaired,min_piece):
        ys,xs=np.nonzero(crop>127)
        if len(xs) and x0+int(xs.min())<100 and y0+int(ys.min())<200:
            candidates.append((len(xs),crop,x0,y0))
    _,crop,x0,y0=max(candidates,key=lambda item:item[0])
    loop=max(mask_paths(crop,1.),key=len)
    raw_crop=raw[y0:y0+crop.shape[0],x0:x0+crop.shape[1]]
    return raw_crop,crop,loop


def _back_corner_exposed_pixels_3xl():
    raw,crop,loop=_back_piece_3xl_page_path()
    fitted=_filled_outer_path(crop,loop)
    exposed=[]
    for cx in (0,6166):
        window=np.zeros_like(raw,dtype=bool)
        window[max(0,2772-16):2772+17,max(0,cx-20):min(raw.shape[1],cx+21)]=True
        exposed.append(int(np.count_nonzero((raw>127)&(fitted==0)&window)))
    return tuple(exposed)


def _back_piece_3xl():
    psd=open_psd(SOURCE_3XL)
    layer=next(layer for layer in psd.descendants() if layer.kind=='pixel' and layer.name=='前片')
    rgba=np.asarray(layer.topil().convert('RGBA'))
    alpha=rgba[:,:,3]
    count,labels,stats,_=cv2.connectedComponentsWithStats((alpha>127).astype(np.uint8),8)
    candidates=[index for index in range(1,count)
                if int(stats[index,cv2.CC_STAT_LEFT])<100 and int(stats[index,cv2.CC_STAT_TOP])<200]
    component=max(candidates,key=lambda index:int(stats[index,cv2.CC_STAT_AREA]))
    x,y,w,h,_=map(int,stats[component])
    mask=np.zeros((h,w),np.uint8);rgb=np.full((h,w,3),255,np.uint8)
    selected=labels[y:y+h,x:x+w]==component
    mask[selected]=alpha[y:y+h,x:x+w][selected]
    rgb[selected]=rgba[y:y+h,x:x+w,:3][selected]
    repaired,_=prepare_pattern_alpha(mask,rgb)
    loop=max(mask_paths(repaired,1.),key=len)
    return repaired,np.asarray(loop,float)[:,:2]


def _boundary_to_centerline_peak(mask,anchors,cx,cy=2735,radius=70):
    pen=np.zeros_like(mask)
    cv2.polylines(pen,[np.rint(anchors).astype(np.int32).reshape(-1,1,2)],True,255,1)
    distance=cv2.distanceTransform(255-pen,cv2.DIST_L2,cv2.DIST_MASK_PRECISE)
    boundary=np.zeros_like(mask)
    contours=cv2.findContours((mask>127).astype(np.uint8),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE)[0]
    cv2.drawContours(boundary,contours,-1,255,1)
    yy,xx=np.indices(mask.shape)
    window=(boundary>0)&((xx-cx)**2+(yy-cy)**2<=radius**2)
    return float(distance[window].max())


def _dense_pen_points(path):
    samples=[]
    for index,node in enumerate(path):
        nxt=path[(index+1)%len(path)]
        p0=np.asarray(node[:2],float);p1=np.asarray(node[4:6],float)
        p2=np.asarray(nxt[2:4],float);p3=np.asarray(nxt[:2],float)
        count=max(2,int(np.linalg.norm(p3-p0)*4)+1)
        for t in np.linspace(0,1,count,endpoint=False):
            u=1-t
            samples.append(u*u*u*p0+3*u*u*t*p1+3*u*t*t*p2+t*t*t*p3)
    return np.asarray(samples,np.float32).reshape(-1,1,2)


def _xs_outer_edge_distances(layer):
    rgba=np.asarray(layer.topil().convert('RGBA'))
    raw=rgba[:,:,3]
    repaired,_=prepare_pattern_alpha(raw,rgba[:,:,:3])
    paths=mask_paths(repaired,1.,align_outer_ink=True)
    pen=_dense_pen_points(paths[0])
    opaque=raw>127;transparent=~opaque
    black=(rgba[:,:,:3].min(axis=2)<180)&opaque
    vectors=np.zeros((*raw.shape,2),np.float32);touches=np.zeros(raw.shape,np.uint8)
    for dy,dx in ((-1,-1),(-1,0),(-1,1),(0,-1),(0,1),(1,-1),(1,0),(1,1)):
        shifted=np.zeros_like(transparent)
        ys=slice(max(0,-dy),min(raw.shape[0],raw.shape[0]-dy))
        xs=slice(max(0,-dx),min(raw.shape[1],raw.shape[1]-dx))
        shifted[ys,xs]=transparent[ys.start+dy:ys.stop+dy,xs.start+dx:xs.stop+dx]
        vectors[:,:,0]+=shifted*dx;vectors[:,:,1]+=shifted*dy;touches+=shifted
    selected=black&(touches>0)
    # Bridged knife notches are intentionally not part of this outside-edge check.
    binary=np.ascontiguousarray(raw>127,dtype=np.uint8)*255
    bridged=_bridge_small_edge_notches(binary)
    changed=((bridged>0)&(binary==0)).astype(np.uint8)
    selected&=cv2.dilate(changed,np.ones((49,49),np.uint8))==0
    ys,xs=np.nonzero(selected)
    direction=vectors[ys,xs]
    lengths=np.linalg.norm(direction,axis=1)
    valid=lengths>.25
    ys=ys[valid];xs=xs[valid];direction=direction[valid];lengths=lengths[valid]
    direction/=lengths[:,None]
    inward_x=np.clip(np.rint(xs-direction[:,0]).astype(int),0,raw.shape[1]-1)
    inward_y=np.clip(np.rint(ys-direction[:,1]).astype(int),0,raw.shape[0]-1)
    inner_rgb=rgba[inward_y,inward_x,:3]
    one_pixel=(raw[inward_y,inward_x]>127)&(inner_rgb.min(axis=1)>=235)
    ys=ys[one_pixel];xs=xs[one_pixel];direction=direction[one_pixel]
    edge=np.column_stack((xs,ys))+direction*.5
    outside=edge+direction
    def sample(points):
        return np.asarray([abs(cv2.pointPolygonTest(pen,(float(x),float(y)),True)) for x,y in points])
    return sample(edge),sample(np.column_stack((xs,ys))),sample(outside),paths,repaired


@unittest.skipUnless(SOURCE_XS.is_file(),'XS production PSD not available')
class RealXSOuterInkEdgeRegression(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.psd=open_psd(SOURCE_XS)
        cls.layers={layer.name:layer for layer in cls.psd.descendants() if layer.kind=='pixel'}

    def test_front_v_is_sparse_and_pen_hugs_white_alpha_edge(self):
        with SOURCE_XS.open('rb') as stream:
            imported=read_regions(stream)
        front=next(region for region in imported['regions'] if region['name']=='前片-XS')
        self.assertEqual(len(front['paths']),1,'front keeps detached anchors above the neckline')
        nodes=np.asarray(front['paths'][0],float)
        anchors=nodes[:,:2]
        scale=4096/self.psd.width

        neckline=np.flatnonzero(
            (anchors[:,0]>=3200)&(anchors[:,0]<=3500)&
            (anchors[:,1]>=1900)&(anchors[:,1]<=2250)
        )
        self.assertTrue(len(neckline),'front neckline V was not found')
        deepest=float(anchors[neckline,1].max())
        bottom=neckline[anchors[neckline,1]>=deepest-2*scale]
        tip_xy=anchors[bottom].mean(axis=0)
        near_tip=np.linalg.norm(anchors-tip_xy,axis=1)<=20*scale
        self.assertLessEqual(int(np.count_nonzero(near_tip)),3,'V tip retains more than three anchors within 20px')
        tip=int(bottom[np.argmin(np.linalg.norm(anchors[bottom]-tip_xy,axis=1))])
        self.assertTrue(np.allclose(nodes[tip,2:4],nodes[tip,:2]),'V tip incoming handle is not on its anchor')
        self.assertTrue(np.allclose(nodes[tip,4:6],nodes[tip,:2]),'V tip outgoing handle is not on its anchor')

        side_mask=(anchors[:,1]>=1310)&(anchors[:,1]<=deepest-20*scale)
        side_mask&=(anchors[:,0]>=3050)&(anchors[:,0]<=3650)
        close_pairs=0
        side_means=[]
        for side in (anchors[side_mask&(anchors[:,0]<tip_xy[0])],anchors[side_mask&(anchors[:,0]>tip_xy[0])]):
            side=side[np.argsort(side[:,1])]
            distances=np.linalg.norm(np.diff(side,axis=0),axis=1)/scale
            self.assertTrue(len(distances),'V side has no measurable anchor spacing')
            side_means.append(float(distances.mean()))
            close_pairs+=int(np.count_nonzero(distances<15))
        self.assertTrue(all(value>=40 for value in side_means),'V side mean spacing is '+repr(side_means))
        # 2026-12-01 user decision: prefer exact tip fidelity over anchor sparsity.
        # Restoring the five real tips adds sibling anchors beside them.
        self.assertLessEqual(close_pairs,16,'V sides retain too many anchor pairs closer than 15px')

        layer=self.layers['前片-XS']
        rgba=np.asarray(layer.topil().convert('RGBA'))
        white,_=prepare_pattern_alpha(rgba[:,:,3],rgba[:,:,:3])
        # User decision 2026-11-30: the pen follows the white alpha edge. The
        # Photoshop stroke effect is a render effect and must not be added to
        # the vector path. Keep the old stroke measurement only as a diagnostic
        # that documents why the historical target was retired.
        stroke=_layer_outer_stroke_width(layer)
        self.assertAlmostEqual(stroke,11.111109415690104,places=4)
        pad=FIT_PAD
        binary=np.ascontiguousarray(white>127,dtype=np.uint8)*255
        # 2026-12-01 user decision: pen hugs the real (unbridged) white alpha.
        # The bridge is only a notch filter, not the visible piece boundary.
        padded=np.pad(binary,pad,mode='constant')
        boundary=np.zeros_like(padded)
        contours=cv2.findContours(padded,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE)[0]
        cv2.drawContours(boundary,contours,-1,255,1)
        boundary_distance=cv2.distanceTransform(255-boundary,cv2.DIST_L2,cv2.DIST_MASK_PRECISE)

        local=nodes.copy()
        for column in (0,2,4): local[:,column]=(local[:,column]/scale)-layer.left
        for column in (1,3,5): local[:,column]=(local[:,column]/scale)-layer.top
        count,labels,stats,_=cv2.connectedComponentsWithStats((white>127).astype(np.uint8),8)
        main=1+int(np.argmax(stats[1:,cv2.CC_STAT_AREA]))
        x,y,w,h=map(int,stats[main,:4])
        self.assertGreaterEqual(float(local[:,0].min()),x-2,'white edge was clipped at the main piece left edge')
        self.assertLessEqual(float(local[:,0].max()),x+w+1,'white edge was clipped at the main piece right edge')
        self.assertGreaterEqual(float(local[:,1].min()),y-2,'white edge was clipped at the main piece top edge')
        self.assertLessEqual(float(local[:,1].max()),y+h+1,'white edge was clipped at the main piece bottom edge')
        shifted=local.copy()
        for column in (0,2,4): shifted[:,column]+=pad
        for column in (1,3,5): shifted[:,column]+=pad
        pen=_dense_pen_points(shifted)
        pen_mask=np.zeros_like(padded)
        cv2.polylines(pen_mask,[np.rint(pen).astype(np.int32)],True,255,1)
        pen_distance=cv2.distanceTransform(255-pen_mask,cv2.DIST_L2,cv2.DIST_MASK_PRECISE)
        white_distances=pen_distance[boundary>0]
        self.assertLessEqual(float(np.percentile(white_distances,95)),2.,'front outer round edge misses the white alpha edge')
        anchor_pixels=np.rint(shifted[:,:2]).astype(int)
        deviations=boundary_distance[anchor_pixels[:,1],anchor_pixels[:,0]]
        self.assertEqual(int(np.count_nonzero(deviations>3)),0,'front has anchors more than 3px from the white boundary')

    def test_exported_layer_paths_hug_white_alpha_edge(self):
        """Paths must follow each layer's own white alpha, not the render stroke."""
        with SOURCE_XS.open('rb') as stream:
            imported=read_regions(stream)
        by_name={r['name']:r for r in imported['regions']}
        for name in ('前片-XS','贴布-XS','左袖-XS','后片-XS'):
            region=by_name[name]
            layer=self.layers[name]
            rgba=np.asarray(layer.topil().convert('RGBA'))
            # Judge the exported pen against the user-visible white piece, i.e.
            # the layer's own alpha, not the bridged/opened working mask. Include
            # hole walls (RETR_LIST) so an anchor cannot hide on the outside
            # render stroke. Same 3px threshold as before; measured p95 is 1.0.
            binary=np.ascontiguousarray(rgba[:,:,3]>127,dtype=np.uint8)*255
            padded=np.pad(binary,FIT_PAD,mode='constant')
            contours=cv2.findContours(padded,cv2.RETR_LIST,cv2.CHAIN_APPROX_NONE)[0]
            band=np.zeros_like(padded)
            cv2.drawContours(band,contours,-1,255,1)
            boundary_distance=cv2.distanceTransform(255-band,cv2.DIST_L2,cv2.DIST_MASK_PRECISE)
            nodes=np.asarray(region['paths'][0],float)
            height,width=binary.shape
            scale_x=imported['width']/imported['original_size'][0]
            scale_y=imported['height']/imported['original_size'][1]
            points=np.column_stack((
                np.clip(np.rint(nodes[:,0]/scale_x)-layer.left,0,width-1),
                np.clip(np.rint(nodes[:,1]/scale_y)-layer.top,0,height-1),
            )).astype(int)
            distances=boundary_distance[points[:,1]+FIT_PAD,points[:,0]+FIT_PAD]
            self.assertLessEqual(float(np.percentile(distances,95)),3.,
                                 name+' pen left the white alpha edge')

    def test_outer_pens_follow_transparent_side_of_one_pixel_ink(self):
        groups={
            'back':('后片-XS',),
            'sleeves':('左袖-XS','右袖-XS'),
            'hoods':('左帽-XS','右帽-XS'),
            'front':('前片-XS',),
            'plackets':('门襟外-XS','门襟里-XS','门襟垫-XS'),
        }
        checked=set()
        for group,names in groups.items():
            group_count=0
            for name in names:
                edge,centers,outside,paths,repaired=_xs_outer_edge_distances(self.layers[name])
                if len(edge)<200:continue
                self.assertLessEqual(float(np.percentile(edge,50)),.25,name+' pen still sits on the ink pixel center')
                self.assertLess(float(np.percentile(edge,50)),float(np.percentile(centers,50)),name+' pen is closer to the white side than the transparent edge')
                self.assertLessEqual(float(np.percentile(edge,95)),.48,name+' pen misses transparent-side ink edge')
                self.assertLess(float(np.percentile(edge,95)),float(np.percentile(centers,95)),name+' pen still favors white-side pixel centers')
                self.assertGreater(float(np.percentile(outside,5)),.35,name+' pen crossed into transparent pixels')
                checked.add(name);group_count+=1
            self.assertGreater(group_count,0,group+' has no sufficiently large outer-ink sample')
        self.assertIn('后片-XS',checked)


@unittest.skipUnless(SOURCE_3XL.is_file(),'3XL production PSD not available')
class Real3XLBackCornerRegression(unittest.TestCase):
    def test_back_corner_pen_fill_covers_raw_alpha(self):
        self.assertEqual(_back_corner_exposed_pixels_3xl(),(0,0))

    def test_back_side_to_diagonal_corners_follow_mask(self):
        mask,anchors=_back_piece_3xl()
        width=mask.shape[1]
        self.assertEqual(mask.shape[::-1],(6167,3635))
        for side,cx in (('left',0),('right',width-1)):
            peak=_boundary_to_centerline_peak(mask,anchors,cx)
            self.assertLessEqual(peak,1.5,f'{side} mask boundary is {peak}px from pen centerline')

        steps=np.roll(anchors,-1,axis=0)-anchors
        left_cut=(np.minimum(anchors[:,0],np.roll(anchors,-1,axis=0)[:,0])<=25)&(np.abs(anchors[:,1]-2735)<=20)
        left_cut&=(np.abs(steps[:,0])>=8)&(np.abs(steps[:,1])<=6)
        self.assertFalse(np.any(left_cut),'left corner retains a near-horizontal inward cut: '+repr(anchors[left_cut].tolist()))

        turns=[]
        for index in range(len(anchors)):
            incoming=anchors[index]-anchors[index-1]
            outgoing=anchors[(index+1)%len(anchors)]-anchors[index]
            turns.append(float(incoming@outgoing/(np.linalg.norm(incoming)*np.linalg.norm(outgoing))))
        lengths=np.linalg.norm(steps,axis=1)
        right_stub=(anchors[:,0]>=width-25)&(np.abs(anchors[:,1]-2735)<=20)&(lengths<=8)&(np.roll(turns,-1)<0)
        self.assertFalse(np.any(right_stub),'right corner retains a short negative-turn stub: '+repr(anchors[right_stub].tolist()))

        for side,target_x in (('left',0),('right',width-1)):
            local=np.flatnonzero((np.abs(anchors[:,0]-target_x)<=25)&(np.abs(anchors[:,1]-2735)<=30))
            self.assertTrue(len(local),side+' true corner is missing')
            corner=int(local[np.argmin(np.asarray(turns)[local])])
            self.assertLess(turns[corner],.5,side+' true side-to-diagonal corner was rounded away')
        self.assertGreaterEqual(np.count_nonzero((anchors[:,0]<700)&(anchors[:,1]<2735)&(anchors[:,1]>1700)),4,'left long diagonal collapsed to one chord')
        self.assertGreaterEqual(np.count_nonzero((anchors[:,0]>width-700)&(anchors[:,1]<2735)&(anchors[:,1]>1700)),4,'right long diagonal collapsed to one chord')


@unittest.skipUnless(SOURCE.is_file(),'2XL production PSD not available')
class RealPsdContourRegression(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(SOURCE,'rb') as f:
            cls.imported=read_regions(f)
        cls.psd=open_psd(SOURCE)
        cls.pixel_layers={
            layer.name:layer for layer in cls.psd.descendants()
            if layer.kind=='pixel'
        }

    def test_sleeve_outer_paths_do_not_cut_inside_mask(self):
        for name in ('左袖-2XL','右袖-2XL'):
            mask,paths=_local_mask_and_paths(self.pixel_layers[name])
            fitted=_filled_outer_path(mask,paths[0])
            solid=np.zeros_like(mask)
            contours=cv2.findContours((mask>127).astype(np.uint8),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)[0]
            cv2.drawContours(solid,contours,-1,255,-1)
            exposed=(solid>0)&(fitted==0)
            distance=cv2.distanceTransform(255-fitted,cv2.DIST_L2,cv2.DIST_MASK_PRECISE)
            peak=float(distance[exposed].max()) if np.any(exposed) else 0.
            self.assertLessEqual(peak,1.5,name+' mask exposed outside pen by '+str(peak)+'px')

    def test_front_left_edge_has_no_short_hook_into_long_vertical(self):
        _,paths=_local_mask_and_paths(self.pixel_layers['前片-2XL'])
        anchors=np.asarray(paths[0],float)[:,:2]
        hook=anchors[(anchors[:,0]>=8)&(anchors[:,0]<=15)&(np.abs(anchors[:,1]-1293)<=3)]
        self.assertEqual(hook.tolist(),[],'front left edge retains 8-15px short hook '+repr(hook.tolist()))
        left=anchors[(np.abs(anchors[:,0])<=.5)&(anchors[:,1]>=1290)]
        self.assertGreaterEqual(len(left),2,'front true left corners were lost')
        self.assertLessEqual(float(np.ptp(left[:,0])),.5,'front left outer edge is no longer straight')

    def test_front_hem_has_no_eight_pixel_folds(self):
        _,paths=_local_mask_and_paths(self.pixel_layers['前片-2XL'])
        anchors=np.asarray(paths[0],float)[:,:2]
        for station in (642.,2158.):
            fold=anchors[(np.abs(anchors[:,0]-station)<=10)&(anchors[:,1]<=3040)]
            self.assertEqual(fold.tolist(),[],f'front hem retains short fold near x={station}: {fold.tolist()!r}')
        hem_indices=np.flatnonzero(anchors[:,1]>=3040)
        self.assertGreaterEqual(len(hem_indices),3,'front straight hem was lost')
        hem=anchors[hem_indices]
        chord=hem[-1]-hem[0]
        bulge=np.abs(chord[0]*(hem[:,1]-hem[0,1])-chord[1]*(hem[:,0]-hem[0,0]))/np.linalg.norm(chord)
        self.assertLessEqual(float(bulge.max()),25.,'front hem is no longer straight')
        for index in (hem_indices[0],hem_indices[-1]):
            prev=anchors[index]-anchors[(index-1)%len(anchors)]
            nxt=anchors[(index+1)%len(anchors)]-anchors[index]
            turn=float(prev@nxt/(np.linalg.norm(prev)*np.linalg.norm(nxt)))
            self.assertLess(turn,.5,'front hem true corner was rounded away')

    def test_import_keeps_fourteen_notches_and_fourteen_regions(self):
        self.assertEqual(self.imported['notch_count'],14)
        self.assertEqual(len(self.imported['regions']),14)

    def test_main_panel_outer_path_iou(self):
        # Outer-curve IoU (ignore inner holes). Sample cubics — anchor chords under-count smooth pens.
        main={'前片-2XL','后片-2XL','左袖-2XL','右袖-2XL','袋布中-2XL','袋布里-2XL','下摆-2XL','袋-2XL'}
        psd=open_psd(SOURCE)
        layers=list(psd.descendants())
        checked=0
        for region in self.imported['regions']:
            if region.get('source')!='alpha' or region['name'] not in main:continue
            layer=layers[region['layer_index']]
            rgba=np.asarray(layer.topil().convert('RGBA'))
            repaired,_=prepare_pattern_alpha(rgba[:,:,3],rgba[:,:,:3])
            paths=mask_paths(repaired,1.)
            self.assertTrue(paths,region['name'])
            solid=np.zeros_like(repaired)
            cv2.drawContours(solid,cv2.findContours((repaired>127).astype(np.uint8),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)[0],-1,255,-1)
            fitted=np.zeros_like(repaired)
            loop=paths[0];samples=[]
            for i,node in enumerate(loop):
                nxt=loop[(i+1)%len(loop)]
                p0=np.array(node[:2],float);p1=np.array(node[4:6],float);p2=np.array(nxt[2:4],float);p3=np.array(nxt[:2],float)
                for t in np.linspace(0,1,12,endpoint=False):
                    u=1-t;samples.append(u*u*u*p0+3*u*u*t*p1+3*u*t*t*p2+t*t*t*p3)
            cv2.fillPoly(fitted,[np.rint(samples).astype(np.int32)],255)
            inter=np.count_nonzero((fitted>0)&(solid>0));union=np.count_nonzero((fitted>0)|(solid>0))
            iou=inter/max(union,1)
            # 袋布里 historically under-anchored; still forbid collapse below 0.90.
            floor=0.90 if '袋布里' in region['name'] else 0.985
            self.assertGreaterEqual(iou,floor,region['name']+' outer IoU '+str(iou))
            checked+=1
        self.assertGreaterEqual(checked,6)

    def test_sleeve_tip_not_falsely_squared(self):
        psd=open_psd(SOURCE)
        for layer in psd.descendants():
            if layer.name not in ('左袖-2XL','右袖-2XL'):continue
            rgba=np.asarray(layer.topil().convert('RGBA'))
            before=(rgba[:,:,3]>127).astype(np.uint8)*255
            after,_=prepare_pattern_alpha(rgba[:,:,3],rgba[:,:,:3])
            # Deep tip / armhole zones: prepare must not carve large new rectangles there.
            changed=((before>0)&(after==0)).astype(np.uint8)
            # Ink-cap opens are tiny; reject large new voids away from edges of small notches.
            num,labels,stats,_=cv2.connectedComponentsWithStats(changed)
            for i in range(1,num):
                area=int(stats[i,cv2.CC_STAT_AREA])
                w=int(stats[i,cv2.CC_STAT_WIDTH]);h=int(stats[i,cv2.CC_STAT_HEIGHT])
                self.assertTrue(area<400 or max(w,h)<=30,layer.name+' unexpected large void area='+str(area))

    def test_bag_straight_edge_does_not_keep_raster_stair_anchors(self):
        bag=next(region for region in self.imported['regions'] if region['name']=='袋-2XL')
        nodes=np.asarray(bag['paths'][0],dtype=float)
        anchors=nodes[:,:2]
        # Locate the complete lower edge from corner to corner. Its real bow is
        # about 4.92px, so it must remain multi-segment rather than one long chord.
        edge_indices=np.flatnonzero(anchors[:,1]>=690)
        self.assertGreaterEqual(len(edge_indices),3,'袋-2XL lower edge was not found')
        self.assertTrue(np.all(np.diff(edge_indices)==1),'袋-2XL lower edge must stay connected')
        edge=anchors[edge_indices]
        chord=edge[-1]-edge[0]
        bulges=np.abs(chord[0]*(edge[:,1]-edge[0,1])-chord[1]*(edge[:,0]-edge[0,0]))/np.linalg.norm(chord)
        self.assertGreater(float(bulges.max()),.85,'袋-2XL real lower-edge bow was flattened')
        dy=np.abs(np.diff(edge[:,1]))
        self.assertFalse(
            np.any((dy>=.45)&(dy<=.55)),
            '袋-2XL lower-edge anchors still retain a ~0.49px raster stair: '+repr(edge.tolist()),
        )
        for index in edge_indices:
            self.assertTrue(np.allclose(nodes[index,2:4],nodes[index,:2]),'straight-edge incoming handle moved')
            self.assertTrue(np.allclose(nodes[index,4:6],nodes[index,:2]),'straight-edge outgoing handle moved')
        for index in (edge_indices[0],edge_indices[-1]):
            prev=anchors[index]-anchors[(index-1)%len(anchors)]
            nxt=anchors[(index+1)%len(anchors)]-anchors[index]
            turn=float(prev@nxt/(np.linalg.norm(prev)*np.linalg.norm(nxt)))
            self.assertLess(turn,.5,'袋-2XL lower-edge corner was rounded away')

        # Same production piece, left outer side: find the complete curved run
        # between adjacent real corners that contains the piece's leftmost point.
        turns=[]
        for index in range(len(anchors)):
            prev=anchors[index]-anchors[index-1]
            nxt=anchors[(index+1)%len(anchors)]-anchors[index]
            turns.append(float(prev@nxt/(np.linalg.norm(prev)*np.linalg.norm(nxt))))
        corners=np.flatnonzero(np.asarray(turns)<.5)
        leftmost=int(np.argmin(anchors[:,0]))
        position=int(np.searchsorted(corners,leftmost))
        before=int(corners[position-1])
        after=int(corners[position%len(corners)])
        if after==leftmost:
            following=int(corners[(position+1)%len(corners)])
            before_indices=np.arange(before,leftmost+1) if before<leftmost else np.r_[np.arange(before,len(anchors)),np.arange(leftmost+1)]
            after_indices=np.arange(leftmost,following+1) if leftmost<following else np.r_[np.arange(leftmost,len(anchors)),np.arange(following+1)]
            arc_indices=before_indices if len(before_indices)>=len(after_indices) else after_indices
        else:
            arc_indices=np.arange(before,after+1) if before<after else np.r_[np.arange(before,len(anchors)),np.arange(after+1)]
        arc=anchors[arc_indices]
        self.assertIn(leftmost,arc_indices.tolist(),'left outer curve must contain the whole-piece leftmost anchor')
        self.assertLess(turns[int(arc_indices[0])],.5,'left outer curve start is not a corner')
        self.assertLess(turns[int(arc_indices[-1])],.5,'left outer curve end is not a corner')
        self.assertTrue(np.all((np.diff(arc_indices)%len(anchors))==1),'left outer curve must stay connected')
        arc_chord=arc[-1]-arc[0]
        arc_bulges=np.abs(arc_chord[0]*(arc[:,1]-arc[0,1])-arc_chord[1]*(arc[:,0]-arc[0,0]))/np.linalg.norm(arc_chord)
        self.assertGreaterEqual(len(arc),3,'袋-2XL complete left outer curve lost its interior anchors')
        self.assertGreater(float(arc_bulges.max()),20.,'袋-2XL complete left outer curve was flattened')


if __name__=='__main__':unittest.main()
