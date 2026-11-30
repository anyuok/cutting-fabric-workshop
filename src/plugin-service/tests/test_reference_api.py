import json,tempfile,unittest
from pathlib import Path
import server

class ReferenceAPITests(unittest.TestCase):
    def test_bindings_validate_ids_and_survive_reload(self):
        original=server.ROOT
        try:
            with tempfile.TemporaryDirectory() as tmp:
                server.ROOT=Path(tmp);folder=server.ROOT/'local_data/styles/test';folder.mkdir(parents=True)
                (folder/'manifest.json').write_text(json.dumps({'patterns':[{'id':'p1'}],'regions':[{'id':'r1'}]}))
                client=server.app.test_client()
                self.assertEqual(client.post('/api/styles/test/bindings',json={'pattern':'p1','regions':['r1']}).status_code,200)
                self.assertEqual(client.get('/api/styles/test').json['bindings'],{'p1':['r1']})
                self.assertEqual(client.post('/api/styles/test/bindings',json={'pattern':'p1','regions':['nonexistent']}).status_code,400)
                self.assertEqual(client.post('/api/styles/test/bindings',json={'pattern':'p1','regions':[]}).status_code,200)
                self.assertEqual(client.get('/api/styles/test').json['bindings'],{'p1':[]})
        finally:server.ROOT=original
