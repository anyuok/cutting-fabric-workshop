"""Score browser outputs without feeding reference masks into browser inference."""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.evaluation import mask_metrics

output = ROOT/'reference/model-comparison'/('frontend-browser-linear' if '--linearize' in sys.argv else 'frontend-browser')
report = json.loads((output/'raw.json').read_text(encoding='utf-8'))
for row in report['cases']:
    row.update(mask_metrics(np.array(Image.open(ROOT/row['prediction']).convert('L')), np.array(Image.open(row['target']).convert('L'))))
summary = {}
for style in sorted({r['style'] for r in report['cases']}):
    rows = [r for r in report['cases'] if r['style'] == style]
    summary[style] = {'cases': len(rows), 'mean_iou': float(np.mean([r['iou'] for r in rows])), 'mean_boundary_f1_2px': float(np.mean([r['boundary_f1_2px'] for r in rows])), 'median_seconds': float(np.median([r['seconds'] for r in rows])), 'iou_at_least_0_9': sum(r['iou'] >= .9 for r in rows)}
report.update(summary=summary, note='Fixed UI default, one interior click per PSD region. Reference labels generate clicks and score outputs only. Style3 was used for development; styles4/5 are un-tuned additional checks. Unreviewed generic PSD group labels are not guaranteed semantic annotations. No per-target candidate or parameter oracle.'+(' Optional straight edge correction applied after each click; not the default click alone.' if '--linearize' in sys.argv else ''))
(output/'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps(summary, ensure_ascii=True, indent=2))
for row in report['cases']:
    if row['part'] in ('右门襟', '左门襟', '领右', '领左'):
        print(json.dumps({k: row[k] for k in ('part', 'iou', 'boundary_f1_2px', 'seconds')}, ensure_ascii=True))
