import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
from app.engine import segment, polygon_mask, contours

class EngineTests(unittest.TestCase):
    def test_region_does_not_cross_contrasting_boundary(self):
        image=np.full((100,100,3),255,np.uint8)
        image[20:80,20:80]=[30,60,90]
        mask=segment(image,[[50,50]],[],25)
        self.assertEqual(int(mask[50,50]),255)
        self.assertEqual(int(mask[0,0]),0)
        self.assertGreater(np.count_nonzero(mask),3000)
    def test_polygon_and_vector_boundary(self):
        mask=polygon_mask(100,100,[[20,20],[80,20],[80,80],[20,80]])
        self.assertEqual(int(mask[50,50]),255)
        self.assertEqual(int(mask[0,0]),0)
        self.assertEqual(len(contours(mask,2)[0]),4)
    def test_negative_point_excludes_background(self):
        image=np.full((100,100,3),255,np.uint8)
        image[25:75,25:75]=0
        mask=segment(image,[[50,50]],[[5,5]],25)
        self.assertEqual(int(mask[5,5]),0)
        self.assertEqual(int(mask[50,50]),255)

if __name__=='__main__': unittest.main()
