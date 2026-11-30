"""Train mask pixels and the quality score used by candidate filtering."""
import torch

def decoder_loss(logits,target,quality):
    prob=logits.sigmoid()
    pixel=torch.nn.functional.binary_cross_entropy_with_logits(logits,target)
    dice=1-(2*(prob*target).sum()+1)/(prob.sum()+target.sum()+1)
    # Reviewed panel outlines supervise seams; unlabelled folds are not boundaries.
    dilated=torch.nn.functional.max_pool2d(target,3,stride=1,padding=1)
    eroded=-torch.nn.functional.max_pool2d(-target,3,stride=1,padding=1)
    band=(dilated-eroded).clamp(0,1)
    per_pixel=torch.nn.functional.binary_cross_entropy_with_logits(logits,target,reduction='none')
    boundary=(per_pixel*band).sum()/band.sum().clamp(min=1)
    with torch.no_grad():
        a=logits>0;b=target>.5
        dimensions=tuple(range(2,logits.ndim))
        actual=(a&b).sum(dimensions)/(a|b).sum(dimensions).clamp(min=1)
    score=torch.nn.functional.mse_loss(quality,actual)
    return pixel+dice+.5*boundary+.1*score,score
