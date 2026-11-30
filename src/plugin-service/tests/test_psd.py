import io,unittest
import numpy as np
from psd_tools import PSDImage
from app.psd_export import build_psd

class PSDTests(unittest.TestCase):
    def test_keeps_original_cutout_and_each_slice_with_editable_masks(self):
        image=np.full((40,50,3),180,np.uint8)
        fg=np.full((40,50),255,np.uint8);fg[:5]=0
        mask=np.zeros((40,50),np.uint8);mask[10:30,10:30]=255
        result=build_psd(image,fg,[{'name':'后背','mask_array':mask},{'name':'左袖','mask_array':mask}])
        psd=PSDImage.open(io.BytesIO(result))
        self.assertEqual([x.name for x in psd],['原图','去背景图','裁片'])
        self.assertTrue(psd[0].visible)
        self.assertEqual([x.name for x in psd[2]],['后背','左袖'])
        for group in psd[2]:
            layer=group[0]
            self.assertIsNotNone(layer.vector_mask)
            self.assertFalse(layer.vector_mask.disabled)
            self.assertIsNone(layer.mask)
            self.assertEqual(layer.offset,(0,0))
        self.assertEqual(psd.size,(50,40))

    def test_vector_mask_keeps_pen_handles(self):
        image=np.full((40,50,3),180,np.uint8);mask=np.full((40,50),255,np.uint8)
        nodes=[[5,5,4,5,8,6],[35,5,30,4,36,10],[30,30,35,25,20,32]]
        p=PSDImage.open(io.BytesIO(build_psd(image,mask,[{'name':'曲线','mask_array':mask,'paths':[nodes]}])))
        layer=p[2][0][0]
        self.assertIsNotNone(layer.vector_mask)
        self.assertFalse(layer.vector_mask.disabled)
        self.assertEqual(len(layer.vector_mask.paths[0]),3)
        self.assertAlmostEqual(layer.vector_mask.paths[0][0].leaving[1],8/50,places=5)

    def test_vector_can_expand_beyond_original_pixel_selection(self):
        image=np.full((40,50,3),180,np.uint8);mask=np.zeros((40,50),np.uint8);mask[10:20,10:20]=255
        p=PSDImage.open(io.BytesIO(build_psd(image,np.full_like(mask,255),[{'name':'可扩大','mask_array':mask,'paths':[[[10,10],[35,10],[35,30],[10,30]]]}])))
        layer=p[2][0][0]
        rendered=layer.composite(force=True)
        self.assertGreater(rendered.getpixel((28,15))[3],200)
