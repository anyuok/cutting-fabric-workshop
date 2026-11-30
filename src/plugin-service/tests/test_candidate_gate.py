import unittest
from app.candidate_gate import assess_candidate

class GateTests(unittest.TestCase):
    def test_iou_gain_cannot_hide_boundary_regression(self):
        baseline=self.rows([.6,.5]);candidate=self.rows([.7,.8])
        for row in baseline:row['boundary_f1_2px']=.9
        for row in candidate:row['boundary_f1_2px']=.7
        result=assess_candidate(baseline,candidate)
        self.assertFalse(result['eligible'])
        self.assertTrue(any('边界' in reason for reason in result['reasons']))

    def test_partial_or_invalid_boundary_metrics_cannot_pass(self):
        for value in (None,float('nan'),2.):
            baseline=self.rows([.6]);candidate=self.rows([.7])
            baseline[0]['boundary_f1_2px']=.8
            if value is not None:candidate[0]['boundary_f1_2px']=value
            self.assertFalse(assess_candidate(baseline,candidate)['eligible'])

    def test_iou_and_boundary_gain_pass(self):
        baseline=self.rows([.6]);candidate=self.rows([.7])
        baseline[0]['boundary_f1_2px']=.7;candidate[0]['boundary_f1_2px']=.8
        self.assertTrue(assess_candidate(baseline,candidate)['eligible'])

    def test_one_part_boundary_regression_blocks_even_with_mean_gain(self):
        baseline=self.rows([.5,.5]);candidate=self.rows([.6,.6])
        for row,score in zip(baseline,[.9,.5]):row['boundary_f1_2px']=score
        for row,score in zip(candidate,[.8,.8]):row['boundary_f1_2px']=score
        result=assess_candidate(baseline,candidate)
        self.assertFalse(result['eligible'])
        self.assertTrue(any('边界 F1 退步超过 0.05' in reason for reason in result['reasons']))
        self.assertFalse(any('平均边界' in reason for reason in result['reasons']))

    def test_small_boundary_regressions_block_when_mean_regresses(self):
        baseline=self.rows([.5,.5]);candidate=self.rows([.6,.6])
        for row in baseline:row['boundary_f1_2px']=.9
        for row in candidate:row['boundary_f1_2px']=.88
        result=assess_candidate(baseline,candidate)
        self.assertFalse(result['eligible'])
        self.assertTrue(any('平均边界' in reason for reason in result['reasons']))
        self.assertFalse(any('退步超过 0.05' in reason for reason in result['reasons']))

    def rows(self,values):return [{'sample':i,'part':str(i),'prompt':'point','iou':v} for i,v in enumerate(values)]
    def test_average_gain_does_not_hide_severe_part_regression(self):
        r=assess_candidate(self.rows([.6,.5]),self.rows([.5,.9]))
        self.assertFalse(r['eligible']);self.assertEqual(len(r['regressions']),1)
    def test_uniform_gain_and_mismatched_cases(self):
        self.assertTrue(assess_candidate(self.rows([.6,.5]),self.rows([.7,.6]))['eligible'])
        self.assertFalse(assess_candidate(self.rows([.6]),self.rows([.7,.8]))['eligible'])
    def test_nan_and_empty_are_ineligible(self):
        self.assertFalse(assess_candidate([],[])['eligible'])
        self.assertFalse(assess_candidate(self.rows([.5]),self.rows([float('nan')]))['eligible'])

    def test_one_prompt_average_regression_blocks_other_prompt_gain(self):
        baseline=self.rows([.5,.5]);candidate=self.rows([.48,.9])
        baseline[1]['prompt']=candidate[1]['prompt']='box'
        self.assertFalse(assess_candidate(baseline,candidate)['eligible'])
