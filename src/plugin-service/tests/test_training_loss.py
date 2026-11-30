import unittest
import torch
from app.training_loss import decoder_loss

class TrainingLossTests(unittest.TestCase):
    def test_same_pixel_error_near_part_boundary_costs_more_than_interior(self):
        target=torch.zeros((1,1,16,16));target[:,:,3:13,3:13]=1
        correct=torch.where(target>.5,4.,-4.)
        boundary=correct.clone();boundary[:,:,3,5:9]=-4.
        interior=correct.clone();interior[:,:,7,5:9]=-4.
        quality=torch.tensor([[.7]])
        boundary_loss,_=decoder_loss(boundary,target,quality)
        interior_loss,_=decoder_loss(interior,target,quality)
        self.assertGreater(boundary_loss.item(),interior_loss.item()+.01)

    def test_quality_head_receives_gradient_toward_actual_iou(self):
        logits=torch.full((1,1,4,4),4.,requires_grad=True)
        target=torch.ones_like(logits);quality=torch.tensor([[0.1]],requires_grad=True)
        loss,score_loss=decoder_loss(logits,target,quality)
        loss.backward()
        self.assertLess(quality.grad.item(),0)
        self.assertGreater(score_loss.item(),0)
        self.assertTrue(torch.isfinite(logits.grad).all())
    def test_empty_overlap_quality_target_zero(self):
        logits=torch.full((1,1,4,4),-4.,requires_grad=True)
        quality=torch.tensor([[.8]],requires_grad=True)
        loss,_=decoder_loss(logits,torch.ones_like(logits),quality);loss.backward()
        self.assertGreater(quality.grad.item(),0)

    def test_empty_full_and_single_pixel_targets_have_finite_gradients(self):
        for shape in [(1,1,1,1),(1,1,8,8)]:
            for fill in (0.,1.):
                target=torch.full(shape,fill);logits=torch.zeros(shape,requires_grad=True)
                loss,_=decoder_loss(logits,target,torch.tensor([[.5]]));loss.backward()
                self.assertTrue(torch.isfinite(loss))
                self.assertTrue(torch.isfinite(logits.grad).all())
        target=torch.zeros((1,1,8,8));target[:,:,4,4]=1
        logits=torch.zeros_like(target,requires_grad=True)
        loss,_=decoder_loss(logits,target,torch.tensor([[.5]]));loss.backward()
        self.assertTrue(torch.isfinite(logits.grad).all())
