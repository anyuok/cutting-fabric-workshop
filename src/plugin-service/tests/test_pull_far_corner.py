"""Far outside anchors must snap to polygon vertices, not the adjacent slant.

Fitted flat-top hexagon corners often land a few px past the real corner onto
empty canvas. Euclidean-nearest boundary then hits the slant ~8px below the
flat edge and insets the whole top/bottom. Prefer approxPolyDP vertices when
the nearest-band move exceeds far_pull_cap.
"""
import unittest

import cv2
import numpy as np

from app.curve_fit import mask_paths, snap_outlying_anchors, reinforce_corner_anchors
from app.psd_import import _pull_anchors_to_white_alpha, _prune_redundant_anchors


def _flat_top_hexagon(width=629, height=290, top_left=108, top_right=520,
                      left_y0=90, left_y1=199):
    """Raster matching 斜纹布拼版 S.psd 领袢 silhouette (approx)."""
    pts=np.array([
        [top_left,0],[top_right,0],
        [width-1,left_y0],[width-1,left_y1],
        [top_right,height-1],[top_left,height-1],
        [0,left_y1],[0,left_y0],
    ],np.int32)
    mask=np.zeros((height,width),np.uint8)
    cv2.fillPoly(mask,[pts],255)
    # V notches on left/right mid flanks
    for x0,x1 in ((0,45),(width-1,width-46)):
        mid=(left_y0+left_y1)//2
        notch=np.array([[x0,mid-12],[x1,mid],[x0,mid+12]],np.int32)
        cv2.fillPoly(mask,[notch],0)
    return mask


class FarCornerPullTests(unittest.TestCase):
    def test_synthetic_hexagon_keeps_flat_extrema(self):
        mask=_flat_top_hexagon()
        white=mask>127
        paths,_=snap_outlying_anchors(mask_paths(mask,1.),mask)
        # Precondition: fitted path parks phantom corners outside the flat top.
        before=np.asarray([n[:2] for n in paths[0]],float)
        self.assertTrue(np.any(before[:,1]<=0.5) or np.any(~white[
            np.clip(np.rint(before[:,1]).astype(int),0,mask.shape[0]-1),
            np.clip(np.rint(before[:,0]).astype(int),0,mask.shape[1]-1)]))
        pulled=_pull_anchors_to_white_alpha(paths,white)
        pruned=_prune_redundant_anchors(pulled,white)
        fixed=reinforce_corner_anchors(pruned,white)
        anchors=np.asarray([n[:2] for c in fixed for n in c],float)
        self.assertLessEqual(float(anchors[:,1].min()),0.5,
                             'top edge inset after far-corner pull')
        self.assertGreaterEqual(float(anchors[:,1].max()),mask.shape[0]-1.5,
                                'bottom edge inset after far-corner pull')
        # Flat-top corners themselves should be present (within 2px).
        for want in ((108.,0.),(520.,0.),(108.,mask.shape[0]-1.),(520.,mask.shape[0]-1.)):
            d=np.linalg.norm(anchors-want,axis=1).min()
            self.assertLessEqual(d,2.5,f'missing corner {want}, nearest {d:.2f}px')

    def test_near_outside_still_uses_nearest_band(self):
        """A 2px outside miss on a straight edge must not jump to a far vertex."""
        mask=np.zeros((80,120),np.uint8)
        mask[10:70,20:100]=255
        # Rectangle vertices at (20,10)/(100,10)/(100,70)/(20,70).
        paths=[[[50.,8.,50.,8.,50.,8.],
                [100.,10.,100.,10.,100.,10.],
                [100.,70.,100.,70.,100.,70.],
                [20.,70.,20.,70.,20.,70.],
                [20.,10.,20.,10.,20.,10.]]]
        out=_pull_anchors_to_white_alpha(paths,mask>127,refine=False)
        top=out[0][0]
        self.assertAlmostEqual(top[0],50.,delta=1.5)
        self.assertAlmostEqual(top[1],10.,delta=1.5)


if __name__=='__main__':
    unittest.main()
