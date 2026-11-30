import base64
import io
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image

import server
from app.selection_pipeline import canonical_rgb, candidate_region, restore_candidates, bounded_refinement


def data(array):
    out=io.BytesIO();Image.fromarray(array).save(out,format='PNG')
    return 'data:image/png;base64,'+base64.b64encode(out.getvalue()).decode()


class SelectionPipelineTests(unittest.TestCase):
    def test_hidden_rgb_does_not_change_model_input_or_rgb_images(self):
        a=np.full((12,12,4),255,np.uint8);a[:6,:,3]=0
        b=a.copy();b[:6,:,:3]=0
        np.testing.assert_array_equal(canonical_rgb(a),canonical_rgb(b))
        rgb=np.arange(12*12*3,dtype=np.uint8).reshape(12,12,3)
        np.testing.assert_array_equal(canonical_rgb(rgb),rgb)
        self.assertTrue(np.all(canonical_rgb(b)[:6]==255))

    def test_polygon_scope_crop_remaps_point_and_never_changes_other_pixels(self):
        image=np.zeros((40,60,3),np.uint8);scope=np.zeros((40,60),np.uint8)
        scope[10:30,20:40]=255;scope[10:18,32:40]=0
        crop,point,bounds,allowed=candidate_region(image,[25.5,20.5],scope=scope)
        self.assertEqual(bounds,(20,10,40,30));self.assertEqual(point,[5.5,10.5])
        masks=np.full((2,20,20),255,np.uint8)
        result=restore_candidates(masks,bounds,allowed)
        self.assertEqual(result.shape,(2,40,60))
        self.assertTrue(np.all(result[:,scope==0]==0))
        self.assertEqual(result[0,20,25],255)

    def test_bad_scope_and_outside_click_rejected_before_model(self):
        with self.assertRaises(ValueError):candidate_region(np.zeros((40,60,3),np.uint8),[3,3],scope=np.zeros((4,6),np.uint8))
        with self.assertRaises(ValueError):candidate_region(np.zeros((40,60,3),np.uint8),[3,3],scope=np.zeros((40,60),np.uint8))

    def test_refine_preserves_interiors_other_pieces_and_outside_scope(self):
        seed=np.zeros((100,100),np.uint8);seed[10:35,10:35]=255;seed[60:85,60:85]=255
        raw=np.full_like(seed,255);scope=np.zeros_like(seed);scope[:50,:50]=255
        result,meta=bounded_refinement(seed,raw,positive=[[20,20]],negative=[[3,3]],scope=scope)
        self.assertEqual(result[20,20],255);self.assertEqual(result[3,3],0)
        np.testing.assert_array_equal(result[50:,:],seed[50:,:])
        self.assertEqual(result[95,95],0);self.assertEqual(result[70,70],255)
        self.assertEqual(meta['changes_outside_band'],0)

    def test_refine_rejects_prompt_conflict_and_size_error(self):
        seed=np.zeros((40,40),np.uint8);seed[10:30,10:30]=255
        with self.assertRaises(ValueError):bounded_refinement(seed,seed,negative=[[20,20]])
        with self.assertRaises(ValueError):bounded_refinement(seed,seed[:3])

    def test_refine_preserves_exact_alpha_outside_band_and_at_prompt(self):
        seed=np.zeros((100,100),np.uint8);seed[20:40,20:40]=255;seed[70,70]=128;seed[75,75]=64
        scope=np.zeros_like(seed);scope[:50,:50]=255
        result,audit=bounded_refinement(seed,seed,positive=[[70,70]],negative=[[75,75]],scope=scope)
        np.testing.assert_array_equal(result,seed)
        self.assertEqual(audit['changed_pixels'],0);self.assertEqual(audit['changes_outside_band'],0)

    def test_semantic_endpoint_canonicalizes_and_applies_scope_and_negative(self):
        rgba=np.full((40,40,4),255,np.uint8);rgba[:4,:,3]=0;rgba[:4,:,:3]=0
        scope=np.zeros((40,40),np.uint8);scope[10:30,10:30]=255
        def predict(image,point,model,**kwargs):
            self.assertEqual(image.shape,(20,20,3));self.assertEqual(point,[5,5])
            masks=np.full((6,20,20),255,np.uint8);masks[0,8:12,8:12]=0
            return masks,[.9]*6
        with patch('server.semantic_candidates',side_effect=predict):
            response=server.app.test_client().post('/api/semantic/candidates',json=dict(image=data(rgba),point=[15,15],scope=data(scope),negative=[[20,20]]))
        self.assertEqual(response.status_code,200,response.json)
        self.assertEqual(response.json['audit']['raw_count'],6)
        self.assertEqual(len(response.json['candidates']),1)
        mask=server.decode(response.json['candidates'][0]['mask'],'L')
        self.assertEqual(mask[15,15],255);self.assertEqual(mask[5,5],0)

    def test_transparent_foreground_reuses_existing_alpha_without_model(self):
        rgba=np.full((20,20,4),255,np.uint8);rgba[:5,:,3]=0
        with patch('server.remove_background',side_effect=AssertionError('should not infer alpha PNG')):
            response=server.app.test_client().post('/api/foreground',json={'image':data(rgba)})
        self.assertEqual(response.status_code,200,response.json)
        np.testing.assert_array_equal(server.decode(response.json['mask'],'L'),rgba[:,:,3])
        self.assertTrue(response.json['source_alpha'])

    def test_refine_endpoint_forwards_hints_and_cannot_replace_whole_image(self):
        seed=np.zeros((80,80),np.uint8);seed[20:60,20:60]=255
        def predict(image,positive,negative,box,previous,correction,manual_region):
            self.assertEqual(positive,[[35,35]]);self.assertEqual(negative,[[5,5]])
            self.assertTrue(manual_region)
            return [np.full_like(seed,255)],[.99],0
        with patch('server.predict',side_effect=predict):
            response=server.app.test_client().post('/api/refine',json=dict(image=data(np.zeros((80,80,3),np.uint8)),mask=data(seed),bounded=True,positive=[[35,35]],negative=[[5,5]]))
        self.assertEqual(response.status_code,200,response.json)
        result=server.decode(response.json['mask'],'L')
        self.assertEqual(result[5,5],0);self.assertEqual(result[35,35],255)
        self.assertEqual(response.json['refinement']['changes_outside_band'],0)

    def test_default_refine_remains_legacy_until_promotion(self):
        seed=np.zeros((40,40),np.uint8);seed[10:30,10:30]=255
        with patch('server.predict',return_value=([np.full_like(seed,255)],[.9],0)):
            response=server.app.test_client().post('/api/refine',json=dict(image=data(np.zeros((40,40,3),np.uint8)),mask=data(seed)))
        self.assertEqual(response.status_code,200,response.json)
        self.assertNotIn('refinement',response.json)
        self.assertEqual(server.decode(response.json['mask'],'L')[0,0],255)


if __name__=='__main__':unittest.main()
