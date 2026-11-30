import io,unittest
import numpy as np
from unittest.mock import patch
from PIL import Image
import base64
from app.psd_export import build_psd
from app.psd_import import read_regions
class PSDImportTests(unittest.TestCase):
    def test_reads_names_and_editable_geometry_without_preset(self):
        image=np.full((40,50,3),180,np.uint8);mask=np.full((40,50),255,np.uint8)
        data=build_psd(image,mask,[{'name':'领左','mask_array':mask,'paths':[[[5,5],[30,5],[25,30]]]}])
        result=read_regions(io.BytesIO(data))
        self.assertEqual(result['width'],50)
        self.assertEqual(len(result['regions']),1)
        self.assertEqual(result['regions'][0]['name'],'领左')
        self.assertAlmostEqual(result['regions'][0]['paths'][0][0][0],5,places=4)

    def test_large_import_scales_image_anchors_and_handles_together(self):
        image=np.full((40,50,3),180,np.uint8);mask=np.full((40,50),255,np.uint8)
        path=[[[5,5,4,3,7,8],[30,5,29,4,31,6],[25,30,24,29,26,31]]]
        data=build_psd(image,mask,[{'name':'前片','mask_array':mask,'paths':path}])
        with patch('app.psd_import.MAX_WORK_PIXELS',500):
            result=read_regions(io.BytesIO(data))
        self.assertEqual((result['width'],result['height']),(25,20))
        self.assertEqual(result['original_size'],[50,40])
        self.assertTrue(result['resized'])
        np.testing.assert_allclose(result['regions'][0]['paths'][0][0],np.array(path[0][0])*.5,atol=.001)
        png=Image.open(io.BytesIO(base64.b64decode(result['image'].split(',')[1])))
        self.assertEqual(png.size,(25,20))
