import base64,io,json,tempfile,unittest,zipfile
from pathlib import Path
from PIL import Image
import server
from app.learning import SampleStore

def data(image):
    out=io.BytesIO();image.save(out,format='PNG')
    return 'data:image/png;base64,'+base64.b64encode(out.getvalue()).decode()

class SampleAPITests(unittest.TestCase):
    def test_pending_review_confirm_export(self):
        old=server.samples
        try:
            with tempfile.TemporaryDirectory() as folder:
                server.samples=SampleStore(Path(folder));client=server.app.test_client()
                payload={'image':data(Image.new('RGB',(24,24),'white')),'mask':data(Image.new('L',(24,24),255)),'confirmed':False,'meta':{'name':'测试','part':'后背'}}
                result=client.post('/api/samples',json=payload);self.assertEqual(result.status_code,200)
                ident=result.json['sample']['id']
                self.assertEqual(client.get('/api/samples').json['samples'][0]['status'],'pending')
                package=zipfile.ZipFile(io.BytesIO(client.get('/api/samples/export').data))
                self.assertEqual(json.loads(package.read('manifest.json')),[])
                response=client.get(f'/api/samples/{ident}/mask');self.assertEqual(response.status_code,200);response.close()
                self.assertEqual(client.post('/api/samples/review',json={'id':ident,'confirmed':True}).status_code,200)
                package=zipfile.ZipFile(io.BytesIO(client.get('/api/samples/export').data))
                self.assertEqual(len(json.loads(package.read('manifest.json'))),1)
                self.assertTrue(any(n.endswith('/mask.png') for n in package.namelist()))
        finally:server.samples=old
