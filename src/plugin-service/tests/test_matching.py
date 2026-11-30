import unittest
import cv2,numpy as np
from app.matching import shape_similarity, rank_masks
class MatchingTests(unittest.TestCase):
    def test_rotation_and_scale_match_better_than_wrong_shape(self):
        a=np.zeros((200,200),np.uint8);cv2.fillPoly(a,[np.array([[20,20],[80,20],[80,130],[170,130],[170,180],[20,180]])],255)
        wrong=np.zeros_like(a);cv2.circle(wrong,(100,100),65,255,-1)
        rotated=np.rot90(a).copy()
        self.assertGreater(shape_similarity(a,rotated),shape_similarity(a,wrong)+.1)
        self.assertEqual(rank_masks(a,[(wrong,.9),(rotated,.8)])[0]['candidate'],1)
