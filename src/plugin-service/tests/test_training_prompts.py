import unittest
import numpy as np
from app.training_prompts import make_prompt

class PromptTests(unittest.TestCase):
    def test_prompts_respect_target_and_are_repeatable(self):
        mask=np.zeros((80,100),np.uint8);mask[10:70,25:60]=1
        for mode in ('point','stroke','box'):
            points,labels=make_prompt(mask,mode,seed=3)
            self.assertTrue(np.array_equal(points,make_prompt(mask,mode,seed=3)[0]))
            for (x,y),label in zip(points,labels):
                if label in (0,1):self.assertEqual(bool(mask[int(y),int(x)]),label==1)
            if mode=='stroke':self.assertGreater(sum(labels==1),2)
            if mode=='box':self.assertEqual(list(labels[-2:]),[2,3])
    def test_empty_rejected_full_image_has_no_fake_negative(self):
        with self.assertRaises(ValueError):make_prompt(np.zeros((5,5)),'point')
        _,labels=make_prompt(np.ones((5,5)),'stroke')
        self.assertNotIn(0,labels)

    def test_real_click_default_has_no_negative_but_correction_can_include_it(self):
        mask=np.zeros((80,100),np.uint8);mask[10:70,25:60]=1
        for mode in ('point','stroke','box'):
            _,labels=make_prompt(mask,mode)
            self.assertNotIn(0,labels)
            _,corrected=make_prompt(mask,mode,with_negative=True)
            self.assertIn(0,corrected)
