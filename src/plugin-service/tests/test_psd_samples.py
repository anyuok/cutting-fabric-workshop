import io,tempfile,unittest
from pathlib import Path
import numpy as np
from app.learning import SampleStore
from app.psd_export import build_psd
from app.psd_samples import import_psd_samples
import server

class PSDSampleTests(unittest.TestCase):
    def test_pending_named_samples_and_repeat_upload_dedup(self):
        image=np.full((40,50,3),180,np.uint8);mask=np.zeros((40,50),np.uint8);mask[10:30,10:30]=255
        psd=build_psd(image,np.full_like(mask,255),[{'name':'左袖','mask_array':mask}])
        with tempfile.TemporaryDirectory() as t:
            store=SampleStore(Path(t));r=import_psd_samples(io.BytesIO(psd),store)
            self.assertEqual(r,{'added':1,'skipped':0})
            row=store.list()[0];self.assertEqual(row['status'],'pending');self.assertEqual(row['part'],'左袖')
            self.assertEqual(import_psd_samples(io.BytesIO(psd),store),{'added':0,'skipped':1})
            self.assertEqual(len(store.confirmed()),0)
    def test_bad_file_does_not_write_samples(self):
        with tempfile.TemporaryDirectory() as t:
            store=SampleStore(Path(t))
            with self.assertRaises(Exception):import_psd_samples(io.BytesIO(b'invalid'),store)
            self.assertEqual(store.list(),[])

    def test_batch_api_reports_partial_errors_and_does_not_confirm(self):
        image=np.full((40,50,3),180,np.uint8);mask=np.zeros((40,50),np.uint8);mask[10:30,10:30]=255
        psd=build_psd(image,np.full_like(mask,255),[{'name':'左袖','mask_array':mask}])
        old=server.samples
        try:
            with tempfile.TemporaryDirectory() as t:
                server.samples=SampleStore(Path(t))
                response=server.app.test_client().post('/api/samples/import-psd',data={'files':[(io.BytesIO(psd),'valid.psd'),(io.BytesIO(b'invalid'),'bad.psd')]},content_type='multipart/form-data')
                self.assertEqual(response.status_code,200)
                self.assertEqual(response.json['results'][0]['added'],1)
                self.assertIn('error',response.json['results'][1])
                self.assertEqual(server.samples.list()[0]['status'],'pending')
        finally:server.samples=old
