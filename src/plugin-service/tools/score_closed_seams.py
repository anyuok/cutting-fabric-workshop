"""Score closedRegion gap-closing outputs without a per-target parameter oracle.

Compares each fixed (gap, threshold) combination to the existing frontend-browser
default-click baseline. Ground-truth masks are used only to score already-written
PNGs. Do not treat the per-case best combination as a production default.
"""
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.evaluation import mask_metrics

output = ROOT / 'reference/model-comparison/frontend-short-gaps'
rows = json.loads((output / 'raw.json').read_text(encoding='utf-8'))
baseline_report = json.loads((ROOT / 'reference/model-comparison/frontend-browser/report.json').read_text(encoding='utf-8'))
baseline = {case['id']: case for case in baseline_report['cases']}

for row in rows:
    prediction = ROOT / row['prediction']
    pred = np.array(Image.open(prediction).convert('L'))
    target = np.array(Image.open(row['target']).convert('L'))
    row.update(mask_metrics(pred, target))
    base = baseline[row['id']]
    row['baseline_iou'] = base['iou']
    row['baseline_boundary_f1_2px'] = base['boundary_f1_2px']
    row['delta_iou'] = row['iou'] - base['iou']
    row['empty'] = int(np.count_nonzero(pred > 127) == 0)

combos = {}
for gap, threshold in sorted({(r['gap'], r['threshold']) for r in rows}):
    subset = [r for r in rows if r['gap'] == gap and r['threshold'] == threshold]
    by_style = {}
    for style in sorted({r['style'] for r in subset}):
        style_rows = [r for r in subset if r['style'] == style]
        by_style[style] = {
            'cases': len(style_rows),
            'mean_iou': float(np.mean([r['iou'] for r in style_rows])),
            'mean_boundary_f1_2px': float(np.mean([r['boundary_f1_2px'] for r in style_rows])),
            'median_seconds': float(np.median([r['seconds'] for r in style_rows])),
            'iou_at_least_0_9': int(sum(r['iou'] >= .9 for r in style_rows)),
            'empty': int(sum(r['empty'] for r in style_rows)),
            'beats_baseline': int(sum(r['delta_iou'] > 0.02 for r in style_rows)),
            'worse_than_baseline': int(sum(r['delta_iou'] < -0.02 for r in style_rows)),
            'mean_delta_iou': float(np.mean([r['delta_iou'] for r in style_rows])),
        }
    combos[f'gap={gap},threshold={threshold}'] = {
        'gap': gap,
        'threshold': threshold,
        'cases': len(subset),
        'mean_iou': float(np.mean([r['iou'] for r in subset])),
        'mean_boundary_f1_2px': float(np.mean([r['boundary_f1_2px'] for r in subset])),
        'median_seconds': float(np.median([r['seconds'] for r in subset])),
        'iou_at_least_0_9': int(sum(r['iou'] >= .9 for r in subset)),
        'empty': int(sum(r['empty'] for r in subset)),
        'beats_baseline': int(sum(r['delta_iou'] > 0.02 for r in subset)),
        'worse_than_baseline': int(sum(r['delta_iou'] < -0.02 for r in subset)),
        'mean_delta_iou': float(np.mean([r['delta_iou'] for r in subset])),
        'styles': by_style,
    }

# Oracle is research-only: best combination chosen with ground truth per case.
oracle_rows = []
by_id = defaultdict(list)
for row in rows:
    by_id[row['id']].append(row)
for case_id, options in by_id.items():
    best = max(options, key=lambda r: r['iou'])
    oracle_rows.append({
        'id': case_id,
        'style': best['style'],
        'part': best['part'],
        'gap': best['gap'],
        'threshold': best['threshold'],
        'iou': best['iou'],
        'baseline_iou': best['baseline_iou'],
        'delta_iou': best['iou'] - best['baseline_iou'],
        'empty': best['empty'],
    })
oracle = {
    'note': 'Research-only. Uses ground truth to pick the best (gap, threshold) per case. Not a production default.',
    'mean_iou': float(np.mean([r['iou'] for r in oracle_rows])),
    'mean_delta_iou': float(np.mean([r['delta_iou'] for r in oracle_rows])),
    'beats_baseline': int(sum(r['delta_iou'] > 0.02 for r in oracle_rows)),
    'same_as_empty_or_worse': int(sum(r['delta_iou'] <= 0.02 for r in oracle_rows)),
    'styles': {
        style: {
            'cases': len(style_rows),
            'mean_iou': float(np.mean([r['iou'] for r in style_rows])),
            'mean_delta_iou': float(np.mean([r['delta_iou'] for r in style_rows])),
        }
        for style, style_rows in ((s, [r for r in oracle_rows if r['style'] == s]) for s in sorted({r['style'] for r in oracle_rows}))
    },
}

baseline_summary = baseline_report['summary']
ranked = sorted(combos.values(), key=lambda c: (c['mean_iou'], c['mean_delta_iou']), reverse=True)
best_fixed = ranked[0]
baseline_overall = float(np.mean([baseline[i]['iou'] for i in baseline]))
# Require a global improvement: same parameters on all 35 clicks, not a per-case oracle.
if (
    best_fixed['mean_iou'] >= baseline_overall + 0.02
    and best_fixed['mean_delta_iou'] >= 0.02
    and best_fixed['beats_baseline'] > best_fixed['worse_than_baseline']
):
    verdict = 'consider_fixed_combo'
else:
    verdict = 'do_not_change_default'

report = {
    'note': (
        'Fixed UI parameters only. Each (gap, threshold) is scored as one global setting across all 35 interior clicks. '
        'Reference PSD labels generate clicks and score outputs only. No per-target candidate or parameter oracle in the default recommendation. '
        'Oracle block is labeled and must not be used as advertised auto-click accuracy.'
    ),
    'baseline_overall_mean_iou': baseline_overall,
    'baseline_styles': baseline_summary,
    'combos': combos,
    'ranked_fixed_combos': [
        {'key': f"gap={c['gap']},threshold={c['threshold']}", 'mean_iou': c['mean_iou'], 'mean_delta_iou': c['mean_delta_iou'], 'empty': c['empty'], 'beats_baseline': c['beats_baseline'], 'worse_than_baseline': c['worse_than_baseline']}
        for c in ranked
    ],
    'best_fixed': {'gap': best_fixed['gap'], 'threshold': best_fixed['threshold'], **{k: best_fixed[k] for k in ('mean_iou', 'mean_delta_iou', 'empty', 'beats_baseline', 'worse_than_baseline')}},
    'oracle_not_for_default': oracle,
    'verdict': verdict,
    'cases': rows,
}

(output / 'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps({
    'baseline_overall_mean_iou': baseline_overall,
    'best_fixed': report['best_fixed'],
    'ranked_fixed_combos': report['ranked_fixed_combos'],
    'oracle_not_for_default': {k: oracle[k] for k in ('mean_iou', 'mean_delta_iou', 'beats_baseline', 'note')},
    'verdict': verdict,
}, ensure_ascii=True, indent=2))
for row in oracle_rows:
    if row['part'] in ('右门襟', '左门襟', '领右', '领左') or row['delta_iou'] > 0.15:
        print(json.dumps({k: row[k] for k in ('id', 'style', 'part', 'gap', 'threshold', 'iou', 'baseline_iou', 'delta_iou')}, ensure_ascii=True))
