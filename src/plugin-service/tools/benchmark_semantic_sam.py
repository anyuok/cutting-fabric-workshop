"""Isolated RGB + fixed click Semantic-SAM trial; no PSD masks enter inference."""
import hashlib
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'training_runtime/semantic_sam'
sys.path[:0] = [str(ROOT), str(SOURCE), str(ROOT/'training_runtime/detectron2_semantic')]
import cv2
import numpy as np
import torch
import torch.nn.functional as F
from PIL import Image, ImageDraw
from app.evaluation import mask_metrics
from utils.arguments import load_opt_from_config_file
from semantic_sam import build_model


def main():
    torch.set_num_threads(4)
    output = ROOT/'reference/model-comparison/semantic-sam'
    output.mkdir(parents=True, exist_ok=True)
    checkpoint = ROOT/'models/semantic-sam/swint_only_sam_many2many.pth'
    assert checkpoint.stat().st_size == 212401739, 'Incomplete official checkpoint'
    config = load_opt_from_config_file(SOURCE/'configs/semantic_sam_only_sa-1b_swinT.yaml')
    config['MODEL']['BACKBONE']['LOAD_PRETRAINED'] = False
    model = build_model(config).eval().to('cpu')
    weights = torch.load(checkpoint, map_location='cpu', weights_only=True)['model']
    weights = {key.removeprefix('model.'): value for key, value in weights.items()}
    # Checkpoint's old training-only criterion buffer is absent in the published architecture.
    weights.pop('criterion.empty_weight', None)
    # Fail on missing/mismatched parameters instead of evaluating random weights.
    model.load_state_dict(weights, strict=True)
    print('Official SwinT checkpoint loaded strictly on CPU', flush=True)
    rows = json.loads((ROOT/'reference/panel-materials/dataset/review.json').read_text(encoding='utf-8'))
    cases = [('back','款式2',[500,470]), ('front','款式1',[485,210]), ('lapel','款式3',[438,249]),
             ('hood-left','款式2',[380,200]), ('hood-right','款式2',[540,200]),
             ('cuff-left','款式2',[220,680]), ('cuff-right','款式2',[780,755]),
             ('sleeve-left','款式2',[100,500])]
    records = []
    sheet = Image.new('RGB', (7*300, len(cases)*330), 'white')
    draw = ImageDraw.Draw(sheet)
    for case_index, (name, style, point) in enumerate(cases):
        # Annotation lookup defines the scoring target only; inference gets RGB and click.
        matches = [r for r in rows if r['style'] == style and not r['excluded_reason']
                   and np.array(Image.open(r['mask']).convert('L'))[point[1],point[0]] > 127]
        assert len(matches) == 1
        row = matches[0]
        rgb = np.array(Image.open(row['image']).convert('RGB'))
        h, w = rgb.shape[:2]
        scaled = Image.fromarray(rgb).resize((round(w*640/min(h,w)),round(h*640/min(h,w))), Image.Resampling.BICUBIC)
        tensor = torch.from_numpy(np.array(scaled).copy()).permute(2,0,1)
        data = {'image': tensor, 'height': tensor.shape[1], 'width': tensor.shape[2],
                'targets': [{'points': torch.tensor([[point[0]/w,point[1]/h,.005,.005]]),
                             'pb': torch.tensor([0.])}]}
        started = time.perf_counter()
        with torch.inference_mode():
            logits, qualities = model.evaluate_demo([data])
            logits = F.interpolate(logits[None], size=(h,w), mode='bilinear', align_corners=False)[0]
        elapsed = time.perf_counter()-started
        predictions = (logits > 0).numpy()
        quality = qualities.flatten().tolist()
        assert len(predictions) == len(quality) == 6
        target = np.array(Image.open(row['mask']).convert('L'))
        edge = cv2.morphologyEx((target>127).astype(np.uint8), cv2.MORPH_GRADIENT, np.ones((3,3),np.uint8))>0
        for candidate, mask in enumerate(predictions):
            path = output/f'{name}-{candidate}.png'
            Image.fromarray(mask.astype(np.uint8)*255).save(path)
            record = {'case': name, 'style': style, 'part': row['part'], 'point': point,
                      'candidate': candidate, 'quality': quality[candidate],
                      'selected_by_quality': candidate == int(np.argmax(quality)),
                      'seconds_all_candidates': elapsed, 'mask': str(path),
                      **mask_metrics(mask.astype(np.uint8)*255, target)}
            records.append(record)
            print(json.dumps(record,ensure_ascii=True), flush=True)
        for column, mask in enumerate([target>127, *predictions]):
            view = rgb.copy()
            view[mask] = (view[mask]*.55 + np.array([120,100,250])*.45).astype(np.uint8)
            view[edge] = [0,190,70]
            thumb = Image.fromarray(view).resize((300,300))
            px, py = point[0]*300/w, point[1]*300/h
            ImageDraw.Draw(thumb).ellipse((px-3,py-3,px+3,py+3),fill='red',outline='white')
            x,y = column*300,case_index*330
            sheet.paste(thumb,(x,y))
            label = 'Target' if column == 0 else f"Token {column-1} IoU={records[-6+column-1]['iou']:.3f}"
            draw.text((x+4,y+305),name+' '+label,fill='black')
    sheet.save(output/'comparison.jpg')
    sheet.crop((0,0,2100,990)).save(output/'main-comparison.jpg')
    chosen = [r for r in records if r['selected_by_quality']]
    upper = [max((r for r in records if r['case']==name), key=lambda r:r['iou']) for name,_,_ in cases]
    report = {'model':'Semantic-SAM SwinT official SA-1B checkpoint', 'device':'cpu',
              'checkpoint_sha256':hashlib.sha256(checkpoint.read_bytes()).hexdigest(),
              'strict_checkpoint_load':True, 'cases':records,
              'quality_selected_mean_iou':float(np.mean([r['iou'] for r in chosen])),
              'oracle_mean_iou_upper_bound':float(np.mean([r['iou'] for r in upper])),
              'note':'Eight fixed clicks on three familiar RGB images; 640 short edge, six original tokens. No answer box/mask/path/history enters inference. Green target used only for scoring/display. Oracle uses ground truth after inference and is not automatic selection accuracy. Not a new external blind test. All inference parameters loaded strictly, excluding old training-only criterion.empty_weight. CPU device substitutions and upstream PyTorch deformable-attention fallback; no new training or production activation.'}
    (output/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')

if __name__ == '__main__':
    main()
