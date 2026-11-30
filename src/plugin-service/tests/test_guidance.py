import unittest
import numpy as np
from app.guidance import part_boxes

class GuidanceTests(unittest.TestCase):
    def test_stray_pants_pixels_do_not_stretch_upper_body_box(self):
        mask=np.zeros((1000,1000),np.uint8);mask[20:440,300:680]=1;mask[700:740,350:370]=1
        boxes=part_boxes(mask)
        self.assertLess(boxes['前片'][3],450)
        self.assertGreater(boxes['前片'][0],300)
    def test_empty_mask_has_no_guessed_boxes(self):
        self.assertEqual(part_boxes(np.zeros((100,100),np.uint8)),{})
