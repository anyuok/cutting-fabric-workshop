import unittest
import numpy as np
from app.evaluation import mask_metrics
class EvaluationTests(unittest.TestCase):
    def test_identical_masks_score_one(self):
        m=np.zeros((50,50),np.uint8);m[10:40,10:40]=255
        self.assertEqual(mask_metrics(m,m),{'iou':1.,'boundary_f1_2px':1.})
    def test_separated_masks_score_zero(self):
        a=np.zeros((100,100),np.uint8);a[10:30,10:30]=255
        b=np.zeros_like(a);b[60:80,60:80]=255
        self.assertEqual(mask_metrics(a,b)['iou'],0.)
