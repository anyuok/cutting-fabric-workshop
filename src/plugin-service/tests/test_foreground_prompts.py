import base64,io,hashlib,threading,unittest
from unittest.mock import Mock,patch
import numpy as np
from PIL import Image
import server
from app.smart import SmartSegmenter

class ForegroundPromptTests(unittest.TestCase):
    def model(self):
        im=np.zeros((40,40,3),np.uint8);model=SmartSegmenter.__new__(SmartSegmenter)
        model.lock=threading.Lock();model.key=hashlib.sha256(im.tobytes()).digest()
        model.allowed=np.zeros((40,40),np.uint8);model.allowed[:,20:]=1
        model.features=[None,None,None];masks=np.full((1,3,40,40),-1,np.float32);masks[:,:,5:35,5:20]=1
        model.decoder=Mock();model.decoder.run.return_value=(masks,np.array([[.9,.85,.8]],np.float32))
        return im,model
    def test_visible_left_part_is_selectable_even_when_clothing_parser_misses_it(self):
        im,model=self.model();scope=np.zeros((40,40),np.uint8);scope[5:35,5:35]=255
        masks,_,index=model.predict(im,[[10,10]],[],scope=scope)
        self.assertEqual(masks[index][10,10],255)
        self.assertEqual(masks[index][0,0],0)
        self.assertEqual(model.allowed[10,10],0) # cached semantic prior remains unchanged
    def test_transparent_point_and_wrong_dimensions_are_rejected(self):
        im,model=self.model();scope=np.zeros((40,40),np.uint8);scope[5:35,5:35]=255
        with self.assertRaisesRegex(ValueError,'背景'):model.predict(im,[[0,0]],[],scope=scope)
        with self.assertRaises(ValueError):model.predict(im,[[10,10]],[],scope=np.ones((3,3),np.uint8))
    def test_remove_from_empty_selection_uses_same_foreground_scope(self):
        def data(array):
            out=io.BytesIO();Image.fromarray(array).save(out,format='PNG')
            return 'data:image/png;base64,'+base64.b64encode(out.getvalue()).decode()
        scope=np.full((40,40),255,np.uint8);target=np.zeros_like(scope);target[10:20,10:20]=255
        def predict(image,positive,negative,box=None,**kw):return ([target if positive else scope],[1.],0)
        with patch.object(server,'predict',side_effect=predict) as model:
            response=server.app.test_client().post('/api/stroke',json={'image':data(np.zeros((40,40,3),np.uint8)),'mask':data(np.zeros_like(scope)),'foreground':data(scope),'mode':'remove','points':[[15,15]]})
            self.assertEqual(response.status_code,200,response.json)
            for call in model.call_args_list:np.testing.assert_array_equal(call.kwargs.get('scope'),scope)
