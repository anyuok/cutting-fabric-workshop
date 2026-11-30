import unittest
import numpy as np
from app.smart import choose_candidate, clean_mask

class CandidateTests(unittest.TestCase):
    def test_prefers_local_part_over_whole_person(self):
        masks=np.zeros((3,100,100),np.float32)
        masks[0,40:60,40:60]=1;masks[1,10:90,10:90]=1;masks[2,20:80,20:80]=1
        self.assertEqual(choose_candidate(masks,[.86,.95,.90],[[50,50]],[]),0)
    def test_rejects_mask_containing_excluded_point(self):
        masks=np.zeros((2,100,100),np.float32);masks[0,40:60,40:60]=1;masks[1,10:90,10:90]=1
        self.assertEqual(choose_candidate(masks,[.9,.95],[[50,50]],[[20,20]]),0)
    def test_removes_unconnected_fragments_and_fills_tiny_holes(self):
        m=np.zeros((100,100),np.uint8);m[20:80,20:80]=255;m[45:47,45:47]=0;m[90:95,90:95]=255
        out=clean_mask(m,[[30,30]])
        self.assertEqual(int(out[46,46]),255)
        self.assertEqual(int(out[92,92]),0)
