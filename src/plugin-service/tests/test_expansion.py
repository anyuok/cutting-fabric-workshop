import unittest,tracemalloc
from unittest.mock import patch
import cv2,numpy as np
from app.expansion import stroke_focus,rank_regions,fill_region,stroke_regions

class ExpansionTests(unittest.TestCase):
    def test_original_model_choice_remains_available_as_fallback(self):
        image=np.zeros((100,100,3),np.uint8);original=np.zeros((100,100),np.uint8);original[10:30,10:30]=255
        regional=np.zeros_like(original);regional[10:90,45:80]=255;calls=[]
        def predictor(*args,**kwargs):
            calls.append(1);return [original.copy() if len(calls)==1 else regional.copy()],[.9],0
        with patch('app.expansion.seam_regions',return_value=[]):
            masks,*_=stroke_regions(image,[[60,20],[60,50],[60,80]],[],predictor=predictor)
        self.assertTrue(any(np.array_equal(m,original) for m in masks))
    def test_seam_region_is_preferred_over_larger_front_panel(self):
        image=np.zeros((100,100,3),np.uint8);front=np.zeros((100,100),np.uint8);front[5:95,30:95]=255
        lapel=np.zeros_like(front);cv2.fillPoly(lapel,[np.array([[55,10],[78,25],[55,85]],np.int32)],255)
        def predictor(*args,**kwargs):return [front.copy()],[.95],0
        with patch('app.expansion.seam_regions',return_value=[dict(mask=lapel,score=.75,name='接缝分区',rank=.4)]):
            masks,_,index,names,_=stroke_regions(image,[[60,20],[60,40],[58,65]],[],predictor=predictor)
        np.testing.assert_array_equal(masks[index],lapel);self.assertEqual(names[index],'接缝分区')
    def test_click_does_not_invent_directional_scope(self):
        self.assertIsNone(stroke_focus([[20,20]],100,100))
    def test_directional_focus_contains_the_whole_stroke(self):
        geometry=stroke_focus([[65,20],[60,40],[55,65]],100,100)
        self.assertIsNotNone(geometry)
        for x,y in [[65,20],[60,40],[55,65]]:self.assertGreater(geometry['mask'][y,x],0)
    def test_prefers_full_local_panel_over_whole_garment_and_short_strip(self):
        points=[[65,20],[62,40],[60,65]];g=stroke_focus(points,100,100)
        whole=np.full((100,100),255,np.uint8);panel=np.zeros_like(whole);panel[10:90,50:80]=255
        strip=np.zeros_like(whole);cv2.polylines(strip,[np.array(points,np.int32)],False,255,3)
        rows=rank_regions([(whole,.95,'whole'),(panel,.8,'panel'),(strip,.85,'strip')],points,g)
        self.assertEqual(rows[0]['name'],'panel')
    def test_filling_region_preserves_transparent_holes_in_scope(self):
        m=np.zeros((40,40),np.uint8);m[5:35,5:35]=255;m[15:25,15:25]=0
        scope=np.full_like(m,255);scope[18:22,18:22]=0
        out=fill_region(m,scope)
        self.assertEqual(out[16,16],255);self.assertEqual(out[20,20],0)
    def test_expansion_does_not_fill_back_explicit_negative_prompt(self):
        image=np.zeros((100,100,3),np.uint8);mask=np.zeros((100,100),np.uint8);mask[5:95,40:85]=255;mask[10:18,70:80]=0
        def predictor(*args,**kwargs):return [mask.copy()],[.9],0
        masks,*_=stroke_regions(image,[[60,20],[60,50],[60,80]],[[75,14]],scope=np.full_like(mask,255),predictor=predictor)
        self.assertTrue(all(m[14,75]==0 for m in masks))
    def test_region_ranking_uses_bounded_working_memory(self):
        mask=np.full((1500,4000),255,np.uint8);points=[[1900,400],[2000,750],[2100,1100]];geometry=stroke_focus(points,4000,1500)
        tracemalloc.start()
        try:
            rank_regions([(mask,.9,'test')],points,geometry);_,peak=tracemalloc.get_traced_memory()
        finally:tracemalloc.stop()
        self.assertLess(peak,64*1024*1024)
