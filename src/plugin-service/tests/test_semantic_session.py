import unittest
import numpy as np
import torch
from PIL import Image
from tools.semantic_resident import SemanticSession


class FakeModel:
    def __init__(self):self.encodes=0;self.points=[]
    def evaluate_demo(self,batch,return_features,**kwargs):
        self.points.append(batch[0]['targets'][0]['points'].clone())
        batch[0]['targets'][0]['points']*=.5  # Upstream normalizes targets in place.
        if not kwargs:self.encodes+=1
        return torch.ones((6,8,8)),torch.ones((1,1,6)),torch.ones((1,)),[torch.ones((1,))]


class SemanticSessionTests(unittest.TestCase):
    def test_only_same_input_reuses_features_and_targets_are_fresh(self):
        session=SemanticSession.__new__(SemanticSession);session.model=FakeModel();session.features=None;session.key=None
        image=Image.fromarray(np.full((32,40,3),100,np.uint8))
        a,_,first=session.predict(image,[10,10]);b,_,second=session.predict(image,[20,20])
        self.assertFalse(first['feature_cache_hit']);self.assertTrue(second['feature_cache_hit'])
        self.assertEqual(session.model.encodes,1);np.testing.assert_array_equal(a,b)
        self.assertAlmostEqual(float(session.model.points[0][0,0]),.25)
        self.assertAlmostEqual(float(session.model.points[1][0,0]),.5)
        changed=np.full((32,40,3),100,np.uint8);changed[0,0]=101
        session.predict(Image.fromarray(changed),[20,20]);self.assertEqual(session.model.encodes,2)
        session.predict(image,[10,10],use_cache=False);self.assertEqual(session.model.encodes,3)


if __name__=='__main__':unittest.main()
