import unittest
from app.panel_quality import panel_quality_gate

class PanelQualityTests(unittest.TestCase):
    def row(self,i,iou,boundary):return {'sample':i,'prompt':'point','iou':iou,'boundary_f1_2px':boundary}
    def test_improvement_below_absolute_target_stays_experimental(self):
        gate=panel_quality_gate([self.row(0,.3,.3)],[self.row(0,.6,.6)])
        self.assertFalse(gate['eligible'])
    def test_severe_single_part_error_cannot_hide_in_high_average(self):
        baseline=[self.row(i,.6,.6) for i in range(10)]
        candidate=[self.row(i,.99,.95) for i in range(10)];candidate[0]=self.row(0,.75,.95)
        self.assertFalse(panel_quality_gate(baseline,candidate)['eligible'])
    def test_high_quality_uniform_improvement_passes(self):
        self.assertTrue(panel_quality_gate([self.row(0,.8,.8)],[self.row(0,.95,.93)])['eligible'])
    def test_missing_boundary_metric_cannot_pass(self):
        candidate=self.row(0,.95,.93);del candidate['boundary_f1_2px']
        self.assertFalse(panel_quality_gate([self.row(0,.8,.8)],[candidate])['eligible'])
