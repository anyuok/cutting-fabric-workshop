"""Absolute panel-quality targets complement the existing regression gate."""
import math
from app.candidate_gate import assess_candidate

def panel_quality_gate(baseline,candidate):
    result=assess_candidate(baseline,candidate)
    valid=bool(candidate) and all(isinstance(r.get(k),(int,float)) and math.isfinite(r[k]) and 0<=r[k]<=1 for r in candidate for k in ('iou','boundary_f1_2px'))
    if not valid:return {**result,'eligible':False,'reasons':result['reasons']+['缺少有效部位边界验证']}
    iou=sum(r['iou'] for r in candidate)/len(candidate);boundary=sum(r['boundary_f1_2px'] for r in candidate)/len(candidate);minimum=min(r['iou'] for r in candidate)
    reasons=list(result['reasons'])
    if iou<.9:reasons.append('单击平均 IoU 未达到0.90')
    if boundary<.85:reasons.append('单击平均边界 F1 未达到0.85')
    if minimum<.8:reasons.append('仍有部位单击 IoU 低于0.80')
    return {**result,'eligible':not reasons,'reasons':reasons,'mean_iou':iou,'mean_boundary_f1_2px':boundary,'minimum_iou':minimum}
