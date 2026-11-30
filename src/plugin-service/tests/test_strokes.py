import unittest
import numpy as np
from app.strokes import merge_region
class StrokeTests(unittest.TestCase):
    def test_seam_removal_does_not_change_pixels_outside_the_selected_region(self):
        before=np.full((100,100),255,np.uint8);target=np.zeros_like(before);target[20:80,40:60]=255
        out=merge_region(before,target,'remove',clean=False)
        np.testing.assert_array_equal(out,np.where(target>127,0,before))
    def test_removal_clears_holes_and_local_slivers_but_keeps_remote_small_piece(self):
        before=np.zeros((400,400),np.uint8);before[40:350,80:320]=255;before[10:13,10:13]=255
        target=np.zeros_like(before);target[40:180,80:320]=255
        target[80:85,150:156]=0 # enclosed missed patch
        target[40:130,80:82]=0 # thin ragged outside edge
        out=merge_region(before,target,'remove')
        self.assertFalse(np.any(out[80:85,150:156]))
        self.assertFalse(np.any(out[45:125,80:82]))
        self.assertTrue(np.all(out[220:330,90:310]==255))
        self.assertTrue(np.all(out[10:13,10:13]==255))
    def test_removal_preserves_large_hole_and_noop(self):
        before=np.full((200,200),255,np.uint8);target=np.zeros_like(before)
        np.testing.assert_array_equal(merge_region(before,target,'remove'),before)
        target[20:180,20:180]=255;target[60:140,60:140]=0
        self.assertEqual(merge_region(before,target,'remove')[100,100],255)
    def test_removal_only_removes_target_not_other_clothing(self):
        before=np.full((20,30),255,np.uint8);target=np.zeros_like(before);target[:,20:]=255
        out=merge_region(before,target,'remove')
        self.assertEqual(out[10,25],0);self.assertEqual(out[10,5],255)
    def test_keep_adds_region_without_losing_existing_selection(self):
        before=np.zeros((20,30),np.uint8);before[:,:5]=255
        target=np.zeros_like(before);target[:,20:]=255
        out=merge_region(before,target,'keep')
        self.assertEqual(out[10,2],255);self.assertEqual(out[10,25],255);self.assertEqual(out[10,10],0)
