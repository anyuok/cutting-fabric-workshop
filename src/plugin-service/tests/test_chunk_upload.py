import io,tempfile,unittest
from pathlib import Path
from flask import Flask
from PIL import Image
from app.uploads import register_uploads,uploaded_path

class UploadTests(unittest.TestCase):
    def test_chunked_original_reassembles_exactly_and_blocks_wrong_offset(self):
        with tempfile.TemporaryDirectory() as root:
            app=Flask(__name__);register_uploads(app,root)
            @app.errorhandler(ValueError)
            def error(e):return {'error':str(e)},400
            c=app.test_client();out=io.BytesIO();Image.new('RGB',(30,20),'red').save(out,format='PNG');data=out.getvalue()
            ident=c.post('/api/uploads',json={'size':len(data)}).json['id'];url=f'/api/uploads/{ident}'
            self.assertEqual(c.post(url+'/chunk?offset=3',data=data[:10]).status_code,400)
            self.assertEqual(c.post(url+'/finish').status_code,400)
            for offset in range(0,len(data),10):self.assertEqual(c.post(url+f'/chunk?offset={offset}',data=data[offset:offset+10]).status_code,200)
            result=c.post(url+'/finish');self.assertEqual(result.status_code,200)
            with c.get(result.json['image']) as response:self.assertEqual(response.data,data)
            self.assertEqual(uploaded_path(result.json['image'],root).read_bytes(),data)
            self.assertIsNone(uploaded_path('/api/uploads/../../image',root))
            self.assertEqual(c.post(url+'/chunk?offset='+str(len(data)),data=b'x').status_code,400)
