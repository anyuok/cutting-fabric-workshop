"""Offline TEED edge/watershed experiment; manual PSD masks are scoring only."""
import hashlib
import json
import sys
import time
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'training_runtime/teed'))
import cv2
import numpy as np
import torch
from PIL import Image
from app.evaluation import mask_metrics

# Upstream imports its training/visualization utility for an unused counter.
# Avoid adding kornia/sklearn to the application for this research-only import.
counter = types.ModuleType('utils.img_processing')
counter.count_parameters = lambda model: sum(p.numel() for p in model.parameters())
sys.modules['utils.img_processing'] = counter
from ted import TED


def segment(parent, edge, point):
    """Fixed automatic seeds; no target-derived crop or boundary inputs."""
    distance = cv2.GaussianBlur(cv2.distanceTransform(parent, cv2.DIST_L2, 5), (0, 0), 2)
    maxima = (distance >= cv2.dilate(distance, np.ones((51, 51), np.uint8)) - .01) & (distance > 6)
    count, labels = cv2.connectedComponents(maxima.astype(np.uint8))
    peaks = []
    for label in range(1, count):
        ys, xs = np.where(labels == label)
        best = np.argmax(distance[ys, xs])
        peaks.append((float(distance[ys[best], xs[best]]), int(xs[best]), int(ys[best])))
    markers = np.zeros(parent.shape, np.int32)
    markers[parent == 0] = 1
    x, y = point
    for index, (_, px, py) in enumerate(sorted(peaks, reverse=True)[:12]):
        if (px-x)**2 + (py-y)**2 > 60**2:
            cv2.circle(markers, (px, py), 3, index+3, -1)
    cv2.circle(markers, (x, y), 3, 2, -1)
    cv2.watershed(edge, markers)
    mask = ((markers == 2) & (parent > 0)).astype(np.uint8) * 255
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    cv2.drawContours(mask, contours, -1, 255, -1)
    return cv2.bitwise_and(mask, parent * 255)


def main():
    torch.set_num_threads(4)
    source = ROOT / 'reference/independent-psd-check'
    output = ROOT / 'reference/model-comparison/teed-regions'
    output.mkdir(parents=True, exist_ok=True)
    image = np.array(Image.open(source/'image.png').convert('RGB'))
    parent = (np.array(Image.open(ROOT/'reference/model-comparison/fashion-parts/proposal-000.png').convert('L')) > 127).astype(np.uint8)
    clicks = json.loads((ROOT/'reference/sdk-blind-test/clicks.json').read_text(encoding='utf-8'))['cases']
    targets = {row['part']: row['mask'] for row in json.loads((source/'manifest.json').read_text(encoding='utf-8'))['validation']}
    checkpoint = ROOT/'training_runtime/teed/checkpoints/BIPED/7/7_model.pth'
    model = TED().eval()
    model.load_state_dict(torch.load(checkpoint, map_location='cpu', weights_only=True))
    tensor = torch.from_numpy((image[:, :, ::-1].copy().astype(np.float32) - [104.007, 116.669, 122.679]).astype(np.float32).transpose(2, 0, 1)).unsqueeze(0)
    started = time.perf_counter()
    with torch.inference_mode():
        outputs = model(tensor)
    encoder_seconds = time.perf_counter() - started
    rows = []
    # Every head is diagnostic. Fused output (head3) is the predetermined default.
    for head, logits in enumerate(outputs):
        edge = (torch.sigmoid(logits)[0, 0].numpy() * 255).astype(np.uint8)
        Image.fromarray(edge).save(output/f'edge-{head}.png')
        topology = cv2.cvtColor(edge, cv2.COLOR_GRAY2BGR)
        for click in clicks:
            started = time.perf_counter()
            mask = segment(parent, topology, click['positive_point'])
            filename = f'mask-{head}-{click["id"]}.png'
            Image.fromarray(mask).save(output/filename)
            target = np.array(Image.open(targets[click['part']]).convert('L'))
            rows.append({'part': click['part'], 'head': head, 'point': click['positive_point'], 'mask': filename, 'seconds': time.perf_counter()-started, **mask_metrics(mask, target)})
            print(json.dumps(rows[-1], ensure_ascii=True), flush=True)
    report = {'source': 'https://github.com/xavysp/TEED', 'checkpoint_sha256': hashlib.sha256(checkpoint.read_bytes()).hexdigest(), 'encoder_seconds': encoder_seconds, 'default_head': 3, 'note': 'Single-photo diagnostic, fixed seeds51/exclusion60. No ground-truth boundary inputs. Model original BGR mean subtraction; unused training utility import isolated.', 'cases': rows}
    (output/'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')


if __name__ == '__main__':
    main()
