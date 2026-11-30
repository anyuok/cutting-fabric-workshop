import unittest
import cv2,numpy as np
from app.reference import extract_pattern_regions, layer_paths

class ReferenceTests(unittest.TestCase):
    def test_extracts_two_closed_patterns_not_white_page(self):
        im=np.full((400,600,3),255,np.uint8)
        cv2.rectangle(im,(20,30),(200,350),(0,0,0),3)
        cv2.rectangle(im,(260,60),(540,300),(0,0,0),3)
        regions=extract_pattern_regions(im)
        self.assertEqual(len(regions),2)
        self.assertTrue(all(r['area']>10000 for r in regions))
