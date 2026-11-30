import io, unittest
from types import SimpleNamespace
import cv2
import numpy as np
from PIL import Image
from psd_tools import PSDImage
from app.curve_fit import mask_paths,path_boundary_error
from app.psd_import import _layer_outer_stroke_width,_merged_piece_alphas,_offset_paths,_unmatte_white,read_regions
from app.psd_export import build_psd


class AutoPSDTests(unittest.TestCase):
    def test_layer_outer_stroke_width_honors_switch_and_positions(self):
        class FakeEffects:
            def __init__(self,strokes,scale=100.,master=True):
                self.strokes=strokes;self.scale=scale;self.master=master
            def __iter__(self):
                return iter(self.strokes)
            def find(self,name,enabled=True):
                if name!='Stroke' or enabled and not self.master:return iter(())
                return (stroke for stroke in self.strokes if not enabled or stroke.enabled)
        def stroke(size,position,enabled=True):
            value=None if position is None else SimpleNamespace(name=position)
            return SimpleNamespace(size=size,position=value,enabled=enabled)
        def layer(effects):
            return SimpleNamespace(effects=effects,parent=None)

        disabled=FakeEffects([stroke(12,'OUTSIDE')],scale=150.,master=False)
        self.assertEqual(_layer_outer_stroke_width(layer(disabled)),0.)
        individually_disabled=FakeEffects([stroke(12,'OUTSIDE',enabled=False)],scale=150.)
        self.assertEqual(_layer_outer_stroke_width(layer(individually_disabled)),0.)
        centered=FakeEffects([stroke(10,'CENTER')],scale=200.)
        self.assertEqual(_layer_outer_stroke_width(layer(centered)),10.)
        missing=FakeEffects([stroke(10,None)],scale=200.)
        self.assertEqual(_layer_outer_stroke_width(layer(missing)),20.)
        inside=FakeEffects([stroke(10,'INSIDE')],scale=200.)
        self.assertEqual(_layer_outer_stroke_width(layer(inside)),0.)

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

    def test_applique_layer_is_traced_and_qr_sticker_is_not(self):
        psd=PSDImage.new('RGB',(500,400),depth=8)
        def piece(gray_rows):
            arr=np.zeros((140,180,4),np.uint8)
            arr[8:132,8:172]=(255,255,255,255)
            for top in gray_rows:
                arr[top:top+3,16:164]=(150,150,150,255)
            return Image.fromarray(arr)
        psd.create_pixel_layer(piece((24,48,72)),name='贴布-XS',left=20,top=20)
        psd.create_pixel_layer(piece((24,48,72)),name='贴二维码',left=240,top=20)
        psd.create_pixel_layer(Image.new('RGBA',(80,80),(0,0,0,255)),name='二维码',left=380,top=280)
        for layer in psd.descendants():layer.name=layer.name
        out=io.BytesIO();psd.save(out);out.seek(0)
        result=read_regions(out)
        self.assertEqual([region['name'] for region in result['regions']],['贴布-XS'])
        self.assertEqual(result['auto_count'],1)
        self.assertGreaterEqual(len(result['regions'][0]['paths'][0]),4)
        self.assertIn('贴二维码',result['skipped_layers'])
        self.assertIn('二维码',result['skipped_layers'])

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

    def test_cropped_island_matches_full_canvas_paths(self):
        alpha=np.zeros((400,600),np.uint8)
        cv2.rectangle(alpha,(20,30),(180,220),255,-1)
        cv2.circle(alpha,(100,120),25,0,-1)
        cv2.rectangle(alpha,(300,40),(520,250),255,-1)
        labels=cv2.connectedComponents((alpha>127).astype(np.uint8),8)[1]
        pieces=_merged_piece_alphas(alpha,256)
        self.assertEqual(len(pieces),2)
        for crop,x0,y0 in pieces:
            ys,xs=np.where(crop>127)
            full=alpha.copy();full[labels!=labels[y0+int(ys[0]),x0+int(xs[0])]]=0
            got=_offset_paths(mask_paths(crop,1.),x0,y0)
            expect=mask_paths(full,1.)
            self.assertEqual(len(got),len(expect))
            for path,ref in zip(got,expect):
                np.testing.assert_allclose(path,ref,atol=1e-6)

    def test_preview_unmatte_matches_psd_tools(self):
        from PIL import Image
        from psd_tools.api.pil_io import _remove_white_background
        from psd_tools.constants import ColorMode
        rgb=np.array([[[200,180,160],[255,255,255]],[[40,40,40],[10,20,30]]],np.uint8)
        alpha=np.array([[128,0],[255,10]],np.uint8)
        got=np.dstack([_unmatte_white(rgb,alpha),alpha])
        ref=np.array(_remove_white_background(Image.fromarray(np.dstack([rgb,alpha]),'RGBA'),ColorMode.RGB))
        np.testing.assert_allclose(got,ref,atol=1)


if __name__=='__main__':unittest.main()
