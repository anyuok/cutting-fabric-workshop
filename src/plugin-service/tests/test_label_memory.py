import unittest,cv2,numpy as np
from app.smart import resized_labels
class LabelMemoryTests(unittest.TestCase):
    def test_streaming_labels_equal_original_argmax_including_ties(self):
        logits=np.random.default_rng(42).normal(size=(18,16,16)).astype(np.float32)
        expected=np.argmax(np.array([cv2.resize(a,(39,35)) for a in logits]),axis=0)
        np.testing.assert_array_equal(resized_labels(logits,39,35),expected)
        np.testing.assert_array_equal(resized_labels(np.zeros((18,4,4),np.float32),10,10),np.zeros((10,10)))
