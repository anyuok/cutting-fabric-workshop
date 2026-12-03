import unittest
import cv2,numpy as np
from app.curve_fit import prepare_pattern_alpha,mask_paths,path_boundary_error,path_outward_error,_bridge_small_edge_notches,_span_segments,_outward_dt,_segment_escapes,snap_outlying_anchors

class NotchTests(unittest.TestCase):
    def test_ink_cap_opens_edge_notch_without_filling_internal_holes(self):
        alpha=np.zeros((1000,1200),np.uint8)
        cv2.rectangle(alpha,(20,20),(1180,980),255,-1)
        cv2.rectangle(alpha,(594,22),(606,42),0,-1)
        cv2.circle(alpha,(600,500),35,0,-1)
        rgb=np.full((*alpha.shape,3),255,np.uint8);rgb[20:22,594:607]=110
        repaired,count=prepare_pattern_alpha(alpha,rgb)
        self.assertEqual(count,1)
        self.assertEqual(repaired[20,600],0)
        self.assertEqual(repaired[37,600],0)
        self.assertEqual(repaired[20,590],255)
        self.assertEqual(repaired[500,600],0)
        self.assertEqual(alpha[20,600],255,'Source alpha must remain unchanged')
        curves=mask_paths(repaired,1.,bridge_notches=False)
        self.assertEqual(len(curves),2,'One outer curve plus the production hole')
        outer=np.array([n[:2] for n in curves[0]],np.float32)
        self.assertLess(cv2.pointPolygonTest(outer,(600.,37.),False),0)
        # Default pens skim past the small notch like finished collar paths.
        skim=mask_paths(repaired,1.5)
        self.assertGreaterEqual(cv2.pointPolygonTest(np.array([n[:2] for n in skim[0]],np.float32),(600.,37.),False),0)

    def test_white_material_bridge_keeps_a_near_edge_hole_closed(self):
        alpha=np.zeros((120,160),np.uint8)
        cv2.rectangle(alpha,(10,10),(150,110),255,-1)
        cv2.rectangle(alpha,(65,13),(75,30),0,-1)
        rgb=np.full((*alpha.shape,3),255,np.uint8)
        repaired,count=prepare_pattern_alpha(alpha,rgb)
        self.assertEqual(count,0)
        np.testing.assert_array_equal(repaired,alpha)

    def test_missing_color_context_does_not_open_ink_cap(self):
        alpha=np.full((60,90),255,np.uint8);alpha[2:15,35:42]=0
        result,count=prepare_pattern_alpha(alpha)
        self.assertEqual(count,0)
        self.assertEqual(result[0,38],255,'Without RGB, grey ink caps stay closed')
        self.assertEqual(result[8,38],0)

    def test_narrow_ink_cap_in_four_orientations(self):
        alpha=np.full((60,90),255,np.uint8);alpha[2:15,35:42]=0
        rgb=np.full((60,90,3),255,np.uint8);rgb[:2,35:42]=80
        for rotation in range(4):
            result,count=prepare_pattern_alpha(np.rot90(alpha,rotation),np.rot90(rgb,rotation))
            self.assertEqual(count,1,'Narrow cap rotation '+str(rotation))

    def test_rotated_notch_and_regular_external_notch(self):
        alpha=np.zeros((150,150),np.uint8)
        cv2.rectangle(alpha,(25,25),(125,125),255,-1)
        cv2.rectangle(alpha,(70,27),(80,45),0,-1)
        rgb=np.full((150,150,3),255,np.uint8);rgb[25:27,70:81]=80
        transform=cv2.getRotationMatrix2D((75,75),35,1.)
        rotated=cv2.warpAffine(alpha,transform,(150,150),flags=cv2.INTER_NEAREST)
        colors=cv2.warpAffine(rgb,transform,(150,150),flags=cv2.INTER_NEAREST,borderValue=(255,255,255))
        result,count=prepare_pattern_alpha(rotated,colors)
        self.assertEqual(count,1)
        result2,count2=prepare_pattern_alpha(result,colors)
        self.assertEqual(count2,0)
        np.testing.assert_array_equal(result,result2)

    def test_open_notch_stays_outside_path(self):
        alpha=np.zeros((200,200),np.uint8)
        cv2.rectangle(alpha,(20,20),(180,180),255,-1)
        cv2.rectangle(alpha,(95,20),(105,40),0,-1)
        repaired,count=prepare_pattern_alpha(alpha,np.full((*alpha.shape,3),255,np.uint8))
        self.assertEqual(count,0)
        np.testing.assert_array_equal(repaired,alpha)
        paths=mask_paths(repaired,1.,bridge_notches=False)
        self.assertLess(cv2.pointPolygonTest(np.array([n[:2] for n in paths[0]],np.float32),(100.,30.),False),0)

    def test_jagged_ink_cap_opens_and_stays_connected(self):
        alpha=np.zeros((240,240),np.uint8)
        cv2.rectangle(alpha,(20,20),(220,220),255,-1)
        for y,x0,x1 in [(22,112,118),(23,111,119),(24,112,118),(25,111,119),(26,112,120),
                        (27,111,119),(28,112,118),(29,111,119),(30,112,118),(31,111,119),
                        (32,112,118),(33,111,119),(34,112,118),(35,111,119),(36,112,118)]:
            alpha[y,x0:x1]=0
        rgb=np.full((*alpha.shape,3),255,np.uint8);rgb[20:22,111:120]=90
        repaired,count=prepare_pattern_alpha(alpha,rgb)
        self.assertEqual(count,1)
        paths=mask_paths(repaired,1.,bridge_notches=False)
        outer=np.array([n[:2] for n in paths[0]],np.float32)
        self.assertLess(cv2.pointPolygonTest(outer,(115.,28.),False),0)
        self.assertLessEqual(path_boundary_error(repaired,paths),3.0)

    def test_isolated_rectangular_edge_bite_is_bridged(self):
        """8831 5XL hood/sleeve bite: an isolated near-rectangular notch with
        four sharp corners on a long straight edge.  Auto tip detection used to
        protect its close pocket, so the pen walked down the notch wall.
        """
        mask=_hood_like_bite()
        binary=np.ascontiguousarray(mask>127,dtype=np.uint8)*255
        bridged=_bridge_small_edge_notches(binary)
        window=(185,15,245,55)
        x0,y0,x1,y1=window
        filled=int(np.count_nonzero((bridged[y0:y1,x0:x1]>0)&
                                    (binary[y0:y1,x0:x1]==0)))
        self.assertGreater(filled,0,'isolated bite was protected instead of bridged')
        plain=_bridge_small_edge_notches(binary,protected_tips=[])
        paths=mask_paths(mask,1.)
        self.assertLessEqual(_deviation_to_boundary(paths,plain,window),1.5,
                             'pen still walks into the notch wall')

    def test_real_tip_scallop_and_narrow_tab_are_preserved(self):
        """Reverse cases: a genuine convex tip, periodic scallops and a narrow
        outward tab must not be bridged away by the A-round fix.
        """
        tip=np.zeros((400,300),np.uint8)
        pts=np.array([[40,60],[150,40],[260,60],[270,200],[150,360],[30,200]],np.int32)
        cv2.fillConvexPoly(tip,pts,255)
        rgb=np.full((*tip.shape,3),255,np.uint8)
        before=int(np.count_nonzero(tip[340:380,130:170]==0))
        repaired,count=prepare_pattern_alpha(tip,rgb)
        self.assertEqual(count,0)
        self.assertEqual(int(np.count_nonzero(repaired[340:380,130:170]==0)),before,
                         'genuine convex tip was squared into a fake notch')
        scallop=np.zeros((140,400),np.uint8)
        cv2.rectangle(scallop,(10,20),(390,120),255,-1)
        for x in range(30,380,28):
            cv2.ellipse(scallop,(x,20),(11,16),0,0,180,0,-1)
        filled=int(((_bridge_small_edge_notches(scallop)>0)&(scallop==0)).sum())
        self.assertLessEqual(filled,30,'periodic scallops were bridged away')
        tab=np.zeros((220,420),np.uint8)
        cv2.rectangle(tab,(20,50),(400,200),255,-1)
        cv2.rectangle(tab,(150,30),(160,50),255,-1)
        paths=mask_paths(tab,1.)
        anchors=np.asarray(paths[0],float)[:,:2]
        self.assertTrue(np.any(anchors[:,1]<=30),'narrow outward tab was removed')


def _hood_like_bite():
    """Hermetic simplified 8831 5XL hood bite (no production files needed).

    A 14px-wide, 20px-deep notch cut into a long straight top edge.  Its left
    wall shifts one pixel every six rows, and a short white cap crosses the
    mouth, giving the close pocket four sharp corners and a sub-unit fill
    ratio -- exactly the shape auto tip detection used to mislabel.
    """
    mask=np.zeros((240,420),np.uint8)
    cv2.rectangle(mask,(20,20),(400,220),255,-1)
    cx,width,depth=205,14,20
    for y in range(20,20+depth):
        shift=(y-20)//6
        left=cx-width//2-shift
        mask[y,left:left+width]=0
    mask[20,cx-width//2-4:cx+width//2+4]=0
    mask[21,cx-3:cx+3]=255
    return mask


def _deviation_to_boundary(paths,bridged,window):
    """Max distance of sampled pen points to the should-be-bridged boundary."""
    pad=4
    padded=cv2.copyMakeBorder(bridged,pad,pad,pad,pad,cv2.BORDER_CONSTANT,value=0)
    contours=cv2.findContours(padded,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE)[0]
    band=np.zeros_like(padded)
    cv2.drawContours(band,contours,-1,255,1)
    dist=cv2.distanceTransform(255-band,cv2.DIST_L2,cv2.DIST_MASK_PRECISE)
    x0,y0,x1,y1=window
    samples=[]
    for path in paths:
        for i,node in enumerate(path):
            nxt=path[(i+1)%len(path)]
            p0=np.asarray(node[:2],float)
            p1=np.asarray(node[4:6],float) if len(node)>=6 else p0
            p2=np.asarray(nxt[2:4],float) if len(nxt)>=6 else np.asarray(nxt[:2],float)
            p3=np.asarray(nxt[:2],float)
            for t in np.linspace(0.,1.,32,endpoint=False):
                u=1.-t
                samples.append(u**3*p0+3*u*u*t*p1+3*u*t*t*p2+t**3*p3)
    pts=np.asarray(samples,float)
    local=pts[(pts[:,0]>=x0)&(pts[:,0]<x1)&(pts[:,1]>=y0)&(pts[:,1]<y1)]
    if not len(local):return float('inf')
    xs=np.clip(np.rint(local[:,0]).astype(int)+pad,0,dist.shape[1]-1)
    ys=np.clip(np.rint(local[:,1]).astype(int)+pad,0,dist.shape[0]-1)
    return float(dist[ys,xs].max())


def _curve_kinks(path,min_dot=0.94):
    """True when a long join turns harder than about 20°. Tight tips may be sharper."""
    pts=np.array([n[:2] for n in path],float)
    for i in range(len(pts)):
        a=pts[i]-pts[i-1];b=pts[(i+1)%len(pts)]-pts[i]
        la=float(np.linalg.norm(a));lb=float(np.linalg.norm(b))
        if la<10 or lb<10:continue
        if float(np.dot(a/la,b/lb))<min_dot:return True
    return False


def _midedge_kinks(path,min_dot=0.94):
    """True when two long-enough spans meet at a shallow but visible kink."""
    pts=np.array([n[:2] for n in path],float)
    for i in range(len(pts)):
        a=pts[i]-pts[i-1];b=pts[(i+1)%len(pts)]-pts[i]
        la=float(np.linalg.norm(a));lb=float(np.linalg.norm(b))
        if la<6 or lb<6:continue
        dot=float(np.dot(a/la,b/lb))
        if min_dot<=dot<0.999:return True
    return False


class ContourRegressionTests(unittest.TestCase):
    """Guardrails: notch fixes must not invent false notches or pull off the outer edge."""

    def _sleeve_like(self):
        """Pointed tip + smooth sides (no ink-cap). Used to catch false tip carving."""
        alpha=np.zeros((400,300),np.uint8)
        pts=np.array([[40,60],[150,40],[260,60],[270,200],[150,360],[30,200]],np.int32)
        cv2.fillConvexPoly(alpha,pts,255)
        rgb=np.full((*alpha.shape,3),255,np.uint8)
        return alpha,rgb

    def test_pointed_tip_is_not_turned_into_rectangular_notch(self):
        alpha,rgb=self._sleeve_like()
        before=int(np.count_nonzero(alpha[340:380,130:170]==0))
        repaired,count=prepare_pattern_alpha(alpha,rgb)
        self.assertEqual(count,0)
        tip_void=int(np.count_nonzero(repaired[340:380,130:170]==0))
        self.assertEqual(tip_void,before,'Tip must not be squared into a fake notch')

    def test_outer_path_stays_close_to_mask(self):
        alpha,rgb=self._sleeve_like()
        repaired,_=prepare_pattern_alpha(alpha,rgb)
        paths=mask_paths(repaired,1.)
        self.assertLessEqual(path_boundary_error(repaired,paths),2.5)

    def test_smooth_ellipse_keeps_moderate_anchor_count(self):
        mask=np.zeros((800,600),np.uint8)
        cv2.ellipse(mask,(300,400),(240,360),0,0,360,255,-1)
        paths=mask_paths(mask,1.)
        self.assertEqual(len(paths),1)
        self.assertGreaterEqual(len(paths[0]),12)
        self.assertLessEqual(len(paths[0]),500)
        self.assertFalse(_curve_kinks(paths[0]))

    def test_stair_edge_collapses_instead_of_dense_jogs(self):
        mask=np.zeros((240,80),np.uint8)
        for y in range(20,220):
            mask[y,40+(y//4)%2:]=255
        paths=mask_paths(mask,1.)
        self.assertEqual(len(paths),1)
        self.assertLessEqual(len(paths[0]),8)
        self.assertLessEqual(path_boundary_error(mask,paths),2.5)
        self.assertLessEqual(path_outward_error(mask,paths),1.0)
        self.assertFalse(_midedge_kinks(paths[0]),'stair edge must not keep shallow corner anchors')

    def test_tall_raster_stair_stays_one_straight_edge(self):
        mask=np.zeros((900,400),np.uint8)
        cv2.rectangle(mask,(40,30),(360,860),255,-1)
        for y in range(30,860):
            if (y//3)%2==0:mask[y,40]=0
        paths=mask_paths(mask,1.)
        self.assertLessEqual(len(paths[0]),8)
        self.assertLessEqual(path_outward_error(mask,paths),1.0)
        self.assertFalse(_midedge_kinks(paths[0]))

    def test_narrow_outward_tab_keeps_its_true_corners(self):
        mask=np.zeros((220,420),np.uint8)
        cv2.rectangle(mask,(20,50),(400,200),255,-1)
        cv2.rectangle(mask,(150,30),(160,50),255,-1)
        paths=mask_paths(mask,1.)
        anchors=np.asarray(paths[0],float)[:,:2]
        self.assertTrue(np.any(anchors[:,1]<=30),'narrow outward tab was removed')
        self.assertLessEqual(path_boundary_error(mask,paths),2.5)
        self.assertLessEqual(path_outward_error(mask,paths),1.0)

    def test_shallow_parabola_above_straight_gate_keeps_multiple_segments(self):
        x=np.linspace(0.,360.,600)
        bulge=.9
        y=4*bulge*x*(360.-x)/(360.*360.)
        span=np.column_stack([x,y])
        segments=_span_segments(span,outside=None,max_out=1.,closed=False)
        self.assertGreater(
            len(segments),1,
            'A bow above the 0.85 straight-edge gate must not collapse to one chord',
        )

    def test_straight_candidate_rejected_for_escape_is_not_recreated(self):
        mask=np.zeros((100,420),np.uint8)
        mask[30:70,10:400]=255
        outside,_=_outward_dt(mask)
        x=np.linspace(40.,360.,500)
        y=27.2+.4*np.sin(np.linspace(0.,np.pi,500))
        span=np.column_stack([x,y])
        rejected=(span[0],span[0],span[-1],span[-1])
        self.assertTrue(_segment_escapes(outside,*rejected,max_out=1.))
        segments=_span_segments(span,outside,1.,closed=False)
        self.assertTrue(segments)
        self.assertFalse(
            any(_segment_escapes(outside,*segment,max_out=1.) for segment in segments),
            'Fallback simplification must not recreate the same escaping endpoint chord',
        )

    def test_gentle_curve_stays_sparse_within_pixel(self):
        mask=np.zeros((400,200),np.uint8)
        cv2.ellipse(mask,(100,200),(60,170),0,0,360,255,-1)
        paths=mask_paths(mask,1.)
        self.assertEqual(len(paths),1)
        self.assertGreaterEqual(len(paths[0]),8)
        self.assertLessEqual(len(paths[0]),400)
        self.assertFalse(_curve_kinks(paths[0]))
        self.assertLessEqual(path_boundary_error(mask,paths),2.5)
        self.assertLessEqual(path_outward_error(mask,paths),1.0)

    def test_sharp_corner_path_does_not_overshoot_outside(self):
        mask=np.zeros((200,200),np.uint8)
        cv2.fillPoly(mask,[np.array([[40,30],[160,30],[140,170],[30,160]],np.int32)],255)
        # Add shallow stair noise on the left edge that used to tempt long outside chords.
        for y in range(40,150):
            mask[y,30+(y//5)%2]=255;mask[y,29+(y//5)%2]=0
        paths=mask_paths(mask,1.)
        self.assertEqual(len(paths),1)
        self.assertLessEqual(path_outward_error(mask,paths),1.05)
        # Corner near (40,30) must stay close — no multi-pixel flyout.
        corner=min(paths[0],key=lambda n:(n[0]-40)**2+(n[1]-30)**2)
        self.assertLess(np.linalg.norm(np.array(corner[:2])-[40,30]),2.5)

    def test_scalloped_edge_is_not_bridged_away(self):
        mask=np.zeros((140,400),np.uint8)
        cv2.rectangle(mask,(10,20),(390,120),255,-1)
        for x in range(30,380,28):
            cv2.ellipse(mask,(x,20),(11,16),0,0,180,0,-1)  # bite downward into the panel
        # Bridging must keep decorative scallops; only isolated notches are filled.
        filled=int(((_bridge_small_edge_notches(mask)>0)&(mask==0)).sum())
        self.assertLessEqual(filled,30,'Scallop valleys must not be filled')
        paths=mask_paths(mask,1.)
        top=[n[1] for n in paths[0] if 40<=n[0]<=360]
        self.assertTrue(top)
        self.assertGreater(max(top)-min(top),10)

    def test_prepare_without_candidates_does_not_mutate_mask(self):
        alpha=np.zeros((200,200),np.uint8)
        cv2.ellipse(alpha,(100,100),(70,90),0,0,360,255,-1)
        rgb=np.full((*alpha.shape,3),255,np.uint8)
        repaired,count=prepare_pattern_alpha(alpha,rgb)
        self.assertEqual(count,0)
        np.testing.assert_array_equal(repaired,(alpha>127).astype(np.uint8)*255)


if __name__=='__main__':unittest.main()


class SnapOutlyingAnchorsTests(unittest.TestCase):
    def test_snap_keeps_six_float_nodes(self):
        mask=np.zeros((80,80),np.uint8)
        cv2.rectangle(mask,(20,20),(59,59),255,-1)
        path=[[10.,10.,8.,8.,12.,12.],[10.,70.,8.,70.,10.,72.],
              [70.,70.,72.,70.,70.,68.],[70.,10.,70.,8.,68.,12.]]
        snapped,points=snap_outlying_anchors([path],mask,pad=16)
        self.assertEqual(len(snapped),1)
        self.assertEqual(len(snapped[0]),4)
        for node in snapped[0]:
            self.assertEqual(len(node),6)
            self.assertTrue(all(isinstance(v,float) and np.isfinite(v) for v in node))
        self.assertEqual(len(points),4)

    def test_snap_does_not_move_anchors_already_on_edge(self):
        mask=np.zeros((80,80),np.uint8)
        cv2.rectangle(mask,(20,20),(59,59),255,-1)
        path=[[20.,20.,20.,20.,20.,20.],[20.,59.,20.,59.,20.,59.],
              [59.,59.,59.,59.,59.,59.],[59.,20.,59.,20.,59.,20.]]
        snapped,points=snap_outlying_anchors([path],mask,pad=16)
        self.assertEqual(points,[])
        self.assertEqual(snapped[0],path)

    def test_snapped_span_does_not_bow_out(self):
        mask=np.zeros((120,120),np.uint8)
        cv2.rectangle(mask,(30,30),(89,89),255,-1)
        path=[[10.,10.,8.,8.,12.,12.],[10.,110.,8.,110.,10.,112.],
              [110.,110.,112.,110.,110.,108.],[110.,10.,110.,8.,108.,12.]]
        snapped,points=snap_outlying_anchors([path],mask,pad=16)
        for node in snapped[0]:
            self.assertTrue(np.allclose(node[2:4],node[:2]))
            self.assertTrue(np.allclose(node[4:6],node[:2]))

    def test_snap_leaves_hole_paths_untouched(self):
        mask=np.zeros((300,400),np.uint8)
        cv2.rectangle(mask,(30,30),(369,269),255,-1)
        cv2.circle(mask,(200,150),40,0,-1)
        paths=mask_paths(mask,1.)
        self.assertEqual(len(paths),2)
        def signed_area(path):
            points=np.asarray(path,dtype=np.float32)[:,:2].copy().reshape(-1,1,2)
            return cv2.contourArea(points,oriented=True)
        outer=[p for p in paths if signed_area(p)<0]
        holes=[p for p in paths if signed_area(p)>0]
        self.assertEqual(len(outer),1)
        self.assertEqual(len(holes),1)
        before=[list(node) for node in holes[0]]
        snapped,points=snap_outlying_anchors(paths,mask,pad=16)
        after=[p for p in snapped if signed_area(p)>0]
        self.assertEqual(len(after),1)
        self.assertEqual(after[0],before)
        self.assertTrue(all(any(abs(point[0]-node[0])<1e-6 and abs(point[1]-node[1])<1e-6
                                for node in before) for point in points))
