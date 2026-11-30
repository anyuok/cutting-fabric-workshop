import base64
import io
import unittest
from unittest.mock import patch

import cv2
import numpy as np
from PIL import Image

from app.flat_pattern import detect_flat_pattern


def sheet():
    im=np.full((500,600,3),255,np.uint8)
    for x,y in [(20,20),(320,20),(20,270),(320,270)]:
        cv2.rectangle(im,(x,y),(x+240,y+190),(240,240,240),1)
        cv2.line(im,(x+120,y+10),(x+120,y+180),(220,220,220),1)
        cv2.putText(im,'FRONT',(x+30,y+100),0,.4,(200,200,200),1)
    cv2.circle(im,(130,130),20,(255,80,80),1)
    return im


class FlatPatternTests(unittest.TestCase):
    def test_closed_outer_edges_keep_white_interiors_and_internal_circle(self):
        result=detect_flat_pattern(Image.fromarray(sheet()))
        self.assertIsNotNone(result)
        mask,count=result
        self.assertEqual(count,4)
        a=np.array(mask)
        self.assertEqual(a[130,130],255)
        self.assertEqual(a[80,80],255)
        self.assertEqual(a[250,300],0)
        self.assertEqual(a[0,0],0)

    def test_blank_photos_and_open_lines_do_not_trigger(self):
        for im in [np.full((500,600,3),255,np.uint8),np.full((500,600,3),100,np.uint8),np.random.default_rng(2).integers(0,256,(500,600,3),dtype=np.uint8)]:
            self.assertIsNone(detect_flat_pattern(Image.fromarray(im)))
        im=np.full((500,600,3),255,np.uint8)
        for y in range(50,450,50):cv2.line(im,(20,y),(550,y),(220,220,220),1)
        self.assertIsNone(detect_flat_pattern(Image.fromarray(im)))

    def test_api_uses_outline_and_skips_generic_matting(self):
        import server
        out=io.BytesIO();Image.fromarray(sheet()).save(out,format='PNG')
        with patch.object(server,'remove_background',side_effect=AssertionError('generic model must not run')):
            r=server.app.test_client().post('/api/foreground',json={'image':'data:image/png;base64,'+base64.b64encode(out.getvalue()).decode()})
        self.assertEqual(r.status_code,200,r.json)
        self.assertEqual(r.json['mode'],'flat-pattern')
        self.assertEqual(r.json['region_count'],4)
        mask=Image.open(io.BytesIO(base64.b64decode(r.json['mask'].split(',')[1])))
        self.assertEqual(mask.size,(600,500))

    def test_opaque_rgba_is_equivalent_to_rgb_and_partial_alpha_is_authoritative(self):
        import server
        im=Image.fromarray(sheet()).convert('RGBA')
        for transparent in [False,True]:
            if transparent:im.putpixel((50,50),(255,255,255,64))
            out=io.BytesIO();im.save(out,format='PNG')
            with patch.object(server,'remove_background',side_effect=AssertionError('generic model must not run')):
                r=server.app.test_client().post('/api/foreground',json={'image':'data:image/png;base64,'+base64.b64encode(out.getvalue()).decode()})
            self.assertEqual(r.status_code,200,r.json)
            if transparent:
                self.assertTrue(r.json['source_alpha'])
                mask=Image.open(io.BytesIO(base64.b64decode(r.json['mask'].split(',')[1])))
                self.assertEqual(mask.getpixel((50,50)),64)
            else:self.assertEqual(r.json['mode'],'flat-pattern')


if __name__=='__main__':unittest.main()
