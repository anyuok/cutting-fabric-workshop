import base64,io,unittest
from unittest.mock import patch
import numpy as np
from PIL import Image
import server

class ForegroundTests(unittest.TestCase):
    def test_repeated_image_uses_cached_alpha_without_recomputing(self):
        from app import background
        class Session:
            calls=0
            def run(self,*args,**kwargs):
                self.calls+=1;return [np.zeros((1,1,4,4),np.float32)]
        session=Session();image=np.full((16,16,3),100,np.uint8)
        with patch.object(background,'_session',session),patch.object(background,'_key',None),patch.object(background,'_alpha',None):
            a=background.remove_background(image);a[:]=0
            b=background.remove_background(image)
            self.assertEqual(session.calls,1)
            self.assertTrue(np.all(b>0))
            image[0,0]=101;background.remove_background(image)
            self.assertEqual(session.calls,2)
    def test_upload_background_removal_does_not_run_sam(self):
        b=io.BytesIO();Image.new('RGB',(16,16),'white').save(b,format='PNG')
        with patch.object(server,'predict',side_effect=AssertionError('unnecessary SAM call')),patch.object(server,'remove_background',return_value=np.full((16,16),255,np.uint8)):
            r=server.app.test_client().post('/api/foreground',json={'image':'data:image/png;base64,'+base64.b64encode(b.getvalue()).decode()})
        self.assertEqual(r.status_code,200,r.json)
        self.assertIn('mask',r.json)
    def test_foreground_degrades_without_model(self):
        b=io.BytesIO();Image.new('RGB',(16,16),'white').save(b,format='PNG')
        with patch.object(server,'foreground_model_ready',return_value=False),patch.object(server,'remove_background',side_effect=AssertionError('must not call the model')):
            r=server.app.test_client().post('/api/foreground',json={'image':'data:image/png;base64,'+base64.b64encode(b.getvalue()).decode()})
        self.assertEqual(r.status_code,200,r.json)
        self.assertEqual(r.json.get('mode'),'degraded')
        self.assertFalse(r.json.get('source_alpha'))
        from PIL import Image as _I
        mask=_I.open(io.BytesIO(base64.b64decode(r.json['mask'].split(',',1)[1])))
        self.assertEqual(np.asarray(mask).min(),255)
    def test_bundle_export_removed(self):
        self.assertNotIn('/api/export',{r.rule for r in server.app.url_map.iter_rules()})
