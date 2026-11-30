import io,json,tempfile,unittest
from pathlib import Path
from PIL import Image,ImageDraw
import server

def sheet():
    im=Image.new('RGB',(500,400),'white');ImageDraw.Draw(im).rectangle((40,40,400,340),outline='black',width=4);out=io.BytesIO();im.save(out,format='PNG');out.seek(0);return out

class UploadTests(unittest.TestCase):
    def test_multiple_sheets_and_append(self):
        old=server.ROOT
        try:
            with tempfile.TemporaryDirectory() as tmp:
                server.ROOT=Path(tmp);c=server.app.test_client()
                r=c.post('/api/patterns/upload',data={'files':[(sheet(),'A.png'),(sheet(),'B.png')]},content_type='multipart/form-data')
                self.assertEqual(r.status_code,200);d=r.json
                self.assertEqual(len(d['sheets']),2);self.assertEqual(len(d['patterns']),2)
                r=c.post('/api/patterns/upload',data={'collection':d['id'],'files':[(sheet(),'C.png')]},content_type='multipart/form-data')
                self.assertEqual(r.status_code,200);self.assertEqual(len(r.json['sheets']),3)
                self.assertEqual(len({p['id'] for p in r.json['patterns']}),3)
        finally:server.ROOT=old
