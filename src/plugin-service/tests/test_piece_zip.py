import base64,io,unittest,zipfile
import numpy as np
from PIL import Image
import server

def data(array):
    b=io.BytesIO();Image.fromarray(array).save(b,format='PNG')
    return 'data:image/png;base64,'+base64.b64encode(b.getvalue()).decode()

class PieceZipTests(unittest.TestCase):
    def test_zip_contains_only_named_transparent_piece_images_at_original_position(self):
        image=np.full((8,10,3),[40,80,120],np.uint8);mask=np.zeros((8,10),np.uint8);mask[2:5,3:7]=255
        r=server.app.test_client().post('/api/pieces/export',json={'image':data(image),'pieces':[{'name':'../前片','mask':data(mask)},{'name':'../前片','mask':data(mask)}]})
        self.assertEqual(r.status_code,200,r.json)
        with zipfile.ZipFile(io.BytesIO(r.data)) as z:
            self.assertEqual(len(z.namelist()),2);self.assertEqual(len(set(z.namelist())),2)
            for name in z.namelist():
                self.assertTrue(name.endswith('.png'));self.assertNotIn('/',name);self.assertNotIn('\\',name)
                out=np.array(Image.open(io.BytesIO(z.read(name))).convert('RGBA'))
                np.testing.assert_array_equal(out[:,:,:3],image);np.testing.assert_array_equal(out[:,:,3],mask)
    def test_empty_or_mismatched_pieces_rejected(self):
        client=server.app.test_client();image=data(np.zeros((8,10,3),np.uint8))
        self.assertEqual(client.post('/api/pieces/export',json={'image':image,'pieces':[]}).status_code,400)
        self.assertEqual(client.post('/api/pieces/export',json={'image':image,'pieces':[{'name':'错尺寸','mask':data(np.zeros((2,2),np.uint8))}]}).status_code,400)
