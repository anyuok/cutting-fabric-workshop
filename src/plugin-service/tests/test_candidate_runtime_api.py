import base64
import io
import unittest
from unittest.mock import patch
import numpy as np
from PIL import Image
from server import app


class CandidateRuntimeApiTests(unittest.TestCase):
    def test_invalid_request_id_does_not_invoke_model(self):
        buf=io.BytesIO();Image.new('RGB',(8,8)).save(buf,format='PNG')
        with patch('server.semantic_candidates',return_value=(np.zeros((6,8,8),np.uint8),[.1]*6)) as model:
            response=app.test_client().post('/api/semantic/candidates',json=dict(image='data:image/png;base64,'+base64.b64encode(buf.getvalue()).decode(),point=[2,2],request_id='bad'))
        self.assertEqual(response.status_code,400);model.assert_not_called()

    def test_status_and_cancel_are_scoped_to_request_id(self):
        with patch('app.semantic_selection._resident') as worker:
            worker.status.return_value=dict(active=True,stage='encoding_image')
            worker.cancel.return_value=True
            response=app.test_client().get('/api/semantic/status/'+'a'*32)
            self.assertEqual(response.status_code,200,response.json)
            self.assertEqual(response.json['stage'],'encoding_image')
            worker.status.assert_called_once_with('a'*32)
            response=app.test_client().post('/api/semantic/cancel',json={'request_id':'a'*32})
            self.assertEqual(response.status_code,200,response.json)
            worker.cancel.assert_called_once_with('a'*32)


if __name__=='__main__':unittest.main()
