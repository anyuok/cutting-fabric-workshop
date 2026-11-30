import unittest
import numpy as np
from app.panel_annotations import visible_panels

class PanelAnnotationsTests(unittest.TestCase):
    def test_top_panel_owns_overlap_and_inputs_stay_unchanged(self):
        body=np.zeros((12,12),np.uint8);body[1:11,1:11]=255
        collar=np.zeros_like(body);collar[1:5,3:9]=255
        before=body.copy();parts=visible_panels([body,collar])
        self.assertTrue(np.array_equal(parts[1],collar))
        self.assertEqual(np.count_nonzero(parts[0]&parts[1]),0)
        self.assertEqual(np.count_nonzero(parts[0]),76)
        self.assertTrue(np.array_equal(body,before))

    def test_duplicate_lower_panel_is_fully_occluded(self):
        mask=np.full((4,4),255,np.uint8)
        a,b=visible_panels([mask,mask])
        self.assertFalse(a.any());self.assertTrue(np.array_equal(b,mask))

    def test_shape_mismatch_is_rejected(self):
        with self.assertRaises(ValueError):visible_panels([np.zeros((4,4)),np.zeros((3,3))])

    def test_empty_sequence(self):self.assertEqual(visible_panels([]),[])
