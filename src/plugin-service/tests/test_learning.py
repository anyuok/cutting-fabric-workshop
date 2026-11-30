import tempfile,unittest
from pathlib import Path
import numpy as np
from app.learning import apply_corrections, mask_prompt, SampleStore

class LearningTests(unittest.TestCase):
    def test_manual_add_and_remove_override_prediction(self):
        m=np.zeros((20,20),np.uint8);m[10,10]=255
        lock=np.zeros((20,20,4),np.uint8);lock[10,10]=[0,0,0,255];lock[5,5]=[255,255,255,255]
        r=apply_corrections(m,lock)
        self.assertEqual(r[10,10],0);self.assertEqual(r[5,5],255)
    def test_mask_prompt_has_foreground_and_background_logits(self):
        m=np.zeros((40,40),np.uint8);m[10:30,10:30]=255
        prompt,flag=mask_prompt(m)
        self.assertEqual(prompt.shape,(1,1,256,256));self.assertEqual(flag[0],1)
        self.assertGreater(prompt[0,0,128,128],0);self.assertLess(prompt[0,0,0,0],0)
    def test_only_confirmed_samples_export_and_same_source_stays_same_split(self):
        with tempfile.TemporaryDirectory() as t:
            s=SampleStore(Path(t));im=np.zeros((20,20,3),np.uint8);m=np.full((20,20),255,np.uint8)
            a=s.save(im,m,{'part':'后背'},False);b=s.save(im,m,{'part':'左袖'},True)
            rows=s.list();self.assertEqual(len(rows),2)
            self.assertEqual(rows[0]['split'],rows[1]['split'])
            self.assertEqual(len(s.confirmed()),1)
            s.review(a['id'],True);self.assertEqual(len(s.confirmed()),2)
            s.delete(a['id']);self.assertEqual(len(s.list()),1);self.assertEqual(len(s.confirmed()),1)
            s.delete(a['id'],restore=True);self.assertEqual(len(s.confirmed()),2)
            s.edit(a['id'],'门襟','右门襟','validation')
            self.assertTrue(all(r['split']=='validation' for r in s.list()))
            self.assertEqual(next(r for r in s.list() if r['id']==a['id'])['part'],'右门襟')
            c=s.save(im,m,{'part':'领口'},True)
            self.assertEqual(c['split'],'validation')
