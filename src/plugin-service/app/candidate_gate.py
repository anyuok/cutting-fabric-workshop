"""Prevent average gains from hiding severe regressions on reviewed parts."""
import math

def assess_candidate(baseline,candidate):
    key=lambda r:(r['sample'],r['prompt'])
    a={key(r):r for r in baseline};b={key(r):r for r in candidate}
    failure=lambda reason:{'eligible':False,'reasons':[reason],'regressions':[]}
    if not a or a.keys()!=b.keys() or len(a)!=len(baseline) or len(b)!=len(candidate):return failure('缺少或重复验证案例，无法比较')
    if any(not isinstance(r.get('iou'),(int,float)) or not math.isfinite(r['iou']) or not 0<=r['iou']<=1 for r in baseline+candidate):return failure('验证指标无效')
    boundary_key='boundary_f1_2px'
    has_boundary=any(boundary_key in r for r in baseline+candidate)
    if has_boundary and any(not isinstance(r.get(boundary_key),(int,float)) or not math.isfinite(r[boundary_key]) or not 0<=r[boundary_key]<=1 for r in baseline+candidate):return failure('边界验证指标缺失或无效')
    mean=lambda rows:sum(r['iou'] for r in rows)/len(rows)
    regressions=[];reasons=[]
    if mean(candidate)<=mean(baseline)+.001:reasons.append('平均 IoU 未提升超过 0.001')
    for mode in {r['prompt'] for r in baseline}:
        if mean([r for r in candidate if r['prompt']==mode])<mean([r for r in baseline if r['prompt']==mode])-.01:reasons.append(f'{mode} 提示平均 IoU 退步超过 0.01')
    for k,previous in a.items():
        delta=b[k]['iou']-previous['iou']
        if delta<-.01:
            row={'part':b[k].get('part',str(k[0])),'prompt':k[1],'baseline':previous['iou'],'candidate':b[k]['iou'],'delta':delta}
            regressions.append(row)
            if delta<-.05:reasons.append(f"{row['part']} / {row['prompt']} IoU 退步超过 0.05")
    if has_boundary:
        boundary_mean=lambda rows:sum(r[boundary_key] for r in rows)/len(rows)
        if boundary_mean(candidate)<boundary_mean(baseline)-.01:reasons.append('平均边界 F1 退步超过 0.01')
        for k,previous in a.items():
            if b[k][boundary_key]<previous[boundary_key]-.05:reasons.append(f"{b[k].get('part',str(k[0]))} / {k[1]} 边界 F1 退步超过 0.05")
    return {'eligible':not reasons,'reasons':reasons,'regressions':regressions,'cases':len(candidate),'baseline_mean':mean(baseline),'candidate_mean':mean(candidate)}
