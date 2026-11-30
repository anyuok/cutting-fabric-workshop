import io, unittest
import cv2
import numpy as np
from PIL import Image
from psd_tools import PSDImage
from app.curve_fit import mask_paths,path_boundary_error
from app.psd_import import read_regions
from app.psd_export import build_psd


class AutoPSDTests(unittest.TestCase):
    def test_rectangle_keeps_corners_and_hole_has_curves(self):
        mask=np.zeros((200,240),np.uint8)
        cv2.rectangle(mask,(15,20),(220,180),255,-1)
        cv2.circle(mask,(110,100),28,0,-1)
        paths=mask_paths(mask,1,bridge_notches=False)
        self.assertEqual(len(paths),2)
        self.assertEqual(len(paths[0]),4)
        for node in paths[0]:
            self.assertTrue(any(np.linalg.norm(np.array(node[:2])-p)<1 for p in [(15,20),(220,20),(220,180),(15,180)]))
        # Finished pens are zero-handle polylines. A hole must follow the circle, not collapse to a diamond.
        self.assertGreaterEqual(len(paths[1]),12)
        self.assertLessEqual(path_boundary_error(mask,paths),1.5)

    def test_large_ellipse_does_not_produce_excessive_anchors(self):
        mask=np.zeros((800,600),np.uint8)
        cv2.ellipse(mask,(300,400),(240,360),0,0,360,255,-1)
        outer=mask_paths(mask,1.)
        self.assertLessEqual(len(outer[0]),500)
        # Alpha fringe jitter on a circle must not become hard corners.
        cv2.circle(mask,(300,400),130,0,-1)
        paths=mask_paths(mask,1.)
        self.assertEqual(len(paths),2)
        self.assertLessEqual(len(paths[1]),250)

    def test_white_export_roundtrip_does_not_duplicate_background(self):
        image=np.full((200,240,3),255,np.uint8)
        mask=np.zeros((200,240),np.uint8)
        cv2.rectangle(mask,(15,20),(220,180),255,-1)
        cv2.circle(mask,(110,100),28,0,-1)
        paths=mask_paths(mask,1.)
        data=build_psd(image,mask,[{'name':'piece','mask_array':mask,'paths':paths}])
        result=read_regions(io.BytesIO(data))
        self.assertEqual(len(result['regions']),1)
        self.assertEqual(result['auto_count'],0)
        self.assertEqual(len(result['regions'][0]['paths']),2)
        np.testing.assert_allclose(result['regions'][0]['paths'][0],paths[0],atol=.001)

    def test_rectangular_layer_uses_transparent_layer_bounds(self):
        psd=PSDImage.new('RGB',(500,500),depth=8)
        psd.create_pixel_layer(Image.new('RGBA',(200,50),'white'),name='cuff',left=100,top=120)
        out=io.BytesIO();psd.save(out);out.seek(0)
        result=read_regions(out)
        self.assertEqual(len(result['regions']),1)
        # Sparse rectangle: four corners, maybe one extra break per long edge after raster roundtrip.
        self.assertGreaterEqual(len(result['regions'][0]['paths'][0]),4)
        self.assertLessEqual(len(result['regions'][0]['paths'][0]),6)

    def test_layer_fallback_ignores_hidden_text_and_qr(self):
        psd=PSDImage.new('RGB',(400,300),depth=8)
        rgba=Image.new('RGBA',(180,180),(255,255,255,0))
        arr=np.array(rgba); arr[10:170,10:170]=[255,255,255,255]
        cv2.circle(arr,(90,90),25,(0,0,0,0),-1)
        psd.create_pixel_layer(Image.fromarray(arr),name='前片',left=10,top=20)
        sleeve=psd.create_pixel_layer(Image.fromarray(arr),name='袖子',left=200,top=20)
        hidden=psd.create_pixel_layer(Image.fromarray(arr),name='隐藏裁片',left=10,top=30);hidden.visible=False
        psd.create_pixel_layer(Image.new('RGBA',(35,35),(0,0,0,255)),name='二维码',left=300,top=230)
        for layer in psd.descendants():layer.name=layer.name
        out=io.BytesIO();psd.save(out);out.seek(0)
        result=read_regions(out)
        self.assertEqual(len(result['regions']),2)
        self.assertEqual(result['auto_count'],2)
        self.assertEqual({r['name'] for r in result['regions']},{'前片','袖子'})
        self.assertTrue(all(len(r['paths'])==2 for r in result['regions']))
        self.assertTrue(all(r['source']=='alpha' for r in result['regions']))
        self.assertTrue(result['image'].startswith('data:image/png;base64,'))

    def test_merged_nest_layer_splits_into_separate_regions(self):
        psd=PSDImage.new('RGB',(500,400),depth=8)
        canvas=np.zeros((360,460,4),np.uint8)
        cv2.rectangle(canvas,(10,10),(150,160),(255,255,255,255),-1)
        cv2.circle(canvas,(80,85),28,(0,0,0,0),-1)
        cv2.rectangle(canvas,(220,20),(380,140),(255,255,255,255),-1)
        cv2.rectangle(canvas,(40,200),(160,320),(255,255,255,255),-1)
        psd.create_pixel_layer(Image.fromarray(canvas),name='panel',left=20,top=20)
        out=io.BytesIO();psd.save(out);out.seek(0)
        result=read_regions(out)
        self.assertEqual(result['auto_count'],3)
        self.assertEqual(len(result['regions']),3)
        self.assertEqual([r['name'] for r in result['regions']],['panel-1','panel-2','panel-3'])
        self.assertEqual({r['layer_index'] for r in result['regions']},{0})
        self.assertTrue(any('合并拼版' in w for w in result['warnings']))
        self.assertTrue(any(len(r['paths'])==2 for r in result['regions']))
        self.assertTrue(all(len(r['paths'][0])>=3 for r in result['regions']))


if __name__=='__main__':unittest.main()
